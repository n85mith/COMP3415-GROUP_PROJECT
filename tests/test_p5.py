"""P5 changes: merged Nurse role, Doctor role, ward scoping, US-13 export and the tidy sign-in log."""
import csv
import io
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

import pytest

import audit
import auth
import db
import escalations
import security
import staff


def login(client, username="nurse", password="password123"):
    response = client.post("/api/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def fail(client, times, username="nurse"):
    for _ in range(times):
        client.post("/api/login", json={"username": username, "password": "wrong-password"})


@pytest.fixture
def two_wards(client):
    """Ward A has P-001 (high risk), Ward B has P-002 (high risk); both raise an escalation."""
    doctor = login(client, "doctor")
    high = {"respiratory_rate": 25, "spo2": 98, "supplemental_oxygen": False, "systolic_bp": 120,
            "pulse": 135, "consciousness": "V", "temperature": 37.0}
    for pid, ward in (("P-001", "Ward A"), ("P-002", "Ward B")):
        patient = {"patient_id": pid, "name": f"Patient {pid}", "ward": ward, "bed": "1"}
        assert client.post("/api/patients", headers=doctor, json=patient).status_code == 201
        assert client.post("/api/observations", headers=doctor, json={"patient_id": pid, **high}).status_code == 200
    return doctor


def assign_nurse(monkeypatch, ward):
    monkeypatch.setitem(auth.USERS["nurse"], "ward", ward)


# --- roles -------------------------------------------------------------------

def test_only_two_roles_remain():
    assert auth.ROLES == {"Nurse", "Doctor"}
    assert {user["role"] for user in auth.USERS.values()} == {"Nurse", "Doctor"}


def test_old_demo_accounts_are_gone(client):
    for old in ("clinician", "admin"):
        assert client.post("/api/login", json={"username": old, "password": "password123"}).status_code == 401


def test_login_reports_the_new_role(client):
    body = client.post("/api/login", json={"username": "doctor", "password": "password123"}).json()
    assert body["role"] == "Doctor"


def test_nurse_has_clinical_access_but_not_administration(client, two_wards):
    nurse = login(client)
    assert client.get("/api/escalations", headers=nurse).status_code == 200
    assert client.get("/api/ward-list", headers=nurse).status_code == 200
    for path in ("/api/admin/staff", "/api/admin/audit", "/api/admin/audit/failed-sign-ins"):
        assert client.get(path, headers=nurse).status_code == 403


def test_existing_database_roles_are_migrated(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("""
            CREATE TABLE wards (name TEXT PRIMARY KEY COLLATE NOCASE);
            INSERT INTO wards VALUES ('Ward A');
            CREATE TABLE staff (
                username TEXT PRIMARY KEY, name TEXT NOT NULL, password TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('Nurse', 'Clinician', 'Admin')),
                ward TEXT REFERENCES wards (name));
            INSERT INTO staff VALUES ('n.one', 'N One', 'x', 'Nurse', 'Ward A');
            INSERT INTO staff VALUES ('c.one', 'C One', 'x', 'Clinician', 'Ward A');
            INSERT INTO staff VALUES ('a.one', 'A One', 'x', 'Admin', NULL);
        """)
        conn.commit()
    monkeypatch.setattr(db, "DB_FILE", str(path))

    roles = {row["username"]: row["role"] for row in staff.list_staff()}

    assert roles["n.one"] == "Nurse"
    assert roles["c.one"] == "Nurse"
    assert roles["a.one"] == "Doctor"
    with pytest.raises(staff.StaffValidationError):
        staff.create_staff("c.two", "C Two", "violet otter canoe", "Clinician", "Ward A")


def test_legacy_role_names_map_to_the_new_roles():
    assert db.current_role("Clinician") == "Nurse"
    assert db.current_role("Admin") == "Doctor"
    assert db.current_role("Nurse") == "Nurse"


# --- ward scoping --------------------------------------------------------------

def test_assigned_nurse_only_sees_their_ward(client, two_wards, monkeypatch):
    nurse = login(client)
    assign_nurse(monkeypatch, "Ward B")

    assert [p["patient_id"] for p in client.get("/api/ward-list", headers=nurse).json()] == ["P-002"]
    assert [p["patient_id"] for p in client.get("/api/patients", headers=nurse).json()] == ["P-002"]
    assert client.get("/api/wards", headers=nurse).json() == ["Ward B"]
    assert [e["patient_id"] for e in client.get("/api/escalations", headers=nurse).json()] == ["P-002"]


def test_assigned_nurse_cannot_ask_for_another_ward(client, two_wards, monkeypatch):
    nurse = login(client)
    assign_nurse(monkeypatch, "Ward B")

    assert client.get("/api/ward-list?ward=Ward A", headers=nurse).status_code == 403
    assert client.get("/api/escalations?ward=Ward A", headers=nurse).status_code == 403
    assert client.get("/api/ward-list?ward=ward b", headers=nurse).status_code == 200


def test_assigned_nurse_cannot_touch_other_ward_patients(client, two_wards, monkeypatch, normal_values):
    nurse = login(client)
    assign_nurse(monkeypatch, "Ward B")
    [other] = escalations.list_escalations(ward="Ward A")

    assert client.get("/api/patients/P-001", headers=nurse).status_code == 403
    assert client.get("/api/patients/P-001/observations", headers=nurse).status_code == 403
    assert client.post("/api/observations", headers=nurse,
                       json={"patient_id": "P-001", **normal_values}).status_code == 403
    assert client.patch("/api/patients/P-002", headers=nurse, json={"ward": "Ward A"}).status_code == 403
    assert client.post(f"/api/escalations/{other['id']}/acknowledge", headers=nurse,
                       json={"response_note": "seen"}).status_code == 403
    assert escalations.get_escalation(other["id"])["status"] == "Open"


def test_doctor_and_unassigned_nurse_see_every_ward(client, two_wards):
    for username in ("doctor", "nurse"):
        rows = client.get("/api/ward-list", headers=login(client, username)).json()
        assert [p["patient_id"] for p in rows] == ["P-001", "P-002"]


# --- US-13 export --------------------------------------------------------------

def read_csv(response):
    return list(csv.DictReader(io.StringIO(response.text)))


def test_export_downloads_a_csv_summary(client, two_wards):
    response = client.get("/api/escalations/export", headers=two_wards)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    rows = read_csv(response)
    assert [r["Patient ID"] for r in rows] == ["P-001", "P-002"]
    assert rows[0]["Risk level"] == "High"
    assert rows[0]["Routed to"] == "Critical care outreach team"
    assert rows[0]["Status"] == "Open"


def test_export_respects_filters_and_ward_scope(client, two_wards, monkeypatch):
    assert [r["Ward"] for r in read_csv(client.get("/api/escalations/export?ward=Ward A", headers=two_wards))] == [
        "Ward A"]
    assert read_csv(client.get("/api/escalations/export?status=Acknowledged", headers=two_wards)) == []
    assert client.get("/api/escalations/export?status=Closed", headers=two_wards).status_code == 422

    nurse = login(client)
    assign_nurse(monkeypatch, "Ward B")
    assert [r["Ward"] for r in read_csv(client.get("/api/escalations/export", headers=nurse))] == ["Ward B"]


def test_export_is_audited_and_needs_a_session(client, two_wards):
    assert client.get("/api/escalations/export").status_code == 401
    client.get("/api/escalations/export", headers=two_wards)
    [entry] = audit.list_entries(action="escalations_exported")["entries"]
    assert entry["username"] == "doctor"
    assert entry["details"]["rows"] == 2


@pytest.mark.parametrize("value", ["=HYPERLINK(\"x\")", "+1", "-1", "@SUM(A1)"])
def test_export_neutralises_spreadsheet_formulas(value):
    text = escalations.to_csv([{"id": "e1", "patient_name": value}])
    [row] = list(csv.DictReader(io.StringIO(text)))
    assert row["Patient name"] == "'" + value


# --- audit log: paging, filters, summary, unlock, retention ---------------------

def test_audit_log_is_paged(client):
    fail(client, 4, "ghost.user")
    doctor = login(client, "doctor")

    first = client.get("/api/admin/audit", params={"limit": 2}, headers=doctor).json()
    second = client.get("/api/admin/audit", params={"limit": 2, "offset": 2}, headers=doctor).json()

    assert first["total"] == second["total"] == 5
    assert len(first["entries"]) == 2 and len(second["entries"]) == 2
    assert {e["id"] for e in first["entries"]}.isdisjoint({e["id"] for e in second["entries"]})
    assert first["entries"][0]["action"] == "login"


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"since": "not-a-date"},
                                    {"since": "2026-05-02", "until": "2026-05-01"}])
def test_bad_audit_paging_is_rejected(client, params):
    assert client.get("/api/admin/audit", params=params, headers=login(client, "doctor")).status_code == 422


def test_audit_log_filters_by_failed_only_user_and_date(client):
    fail(client, 2, "nurse")
    fail(client, 1, "ghost.user")
    doctor = login(client, "doctor")

    failed = client.get("/api/admin/audit", params={"failed_only": "true"}, headers=doctor).json()
    assert failed["total"] == 3
    ghost = client.get("/api/admin/audit", params={"username": "GHOST.user"}, headers=doctor).json()
    assert ghost["total"] == 1
    today = datetime.now().date().isoformat()
    assert client.get("/api/admin/audit", params={"since": today, "until": today},
                      headers=doctor).json()["total"] == 4
    tomorrow = (datetime.now() + timedelta(days=1)).date().isoformat()
    assert client.get("/api/admin/audit", params={"since": tomorrow}, headers=doctor).json()["total"] == 0


def test_hundred_failed_sign_ins_are_one_summary_row(client, monkeypatch):
    monkeypatch.setattr(security, "LOGIN_IP_MAX_FAILURES", 1000)
    monkeypatch.setattr(security, "LOGIN_MAX_FAILURES", 1000)
    fail(client, 100, "nurse")
    fail(client, 3, "ghost.user")

    summary = client.get("/api/admin/audit/failed-sign-ins", headers=login(client, "doctor")).json()

    assert summary["total_attempts"] == 103
    assert summary["total_accounts"] == 2
    assert [(a["username"], a["attempts"]) for a in summary["accounts"]] == [("nurse", 100), ("ghost.user", 3)]
    nurse, ghost = summary["accounts"]
    assert nurse["known_account"] is True and ghost["known_account"] is False
    assert nurse["addresses"] == 1


def test_summary_shows_lockout_and_doctor_can_unlock(client):
    fail(client, security.LOGIN_MAX_FAILURES, "nurse")
    doctor = login(client, "doctor")

    [row] = client.get("/api/admin/audit/failed-sign-ins", headers=doctor).json()["accounts"]
    assert row["lockouts"] == 1
    assert row["locked_for_seconds"] > 0
    assert client.post("/api/login", json={"username": "nurse", "password": "password123"}).status_code == 429

    unlocked = client.post("/api/admin/accounts/NURSE/unlock", headers=doctor)
    assert unlocked.json() == {"username": "nurse", "was_locked": True}
    assert client.post("/api/login", json={"username": "nurse", "password": "password123"}).status_code == 200
    [entry] = audit.list_entries(action="account_unlocked")["entries"]
    assert (entry["username"], entry["target"]) == ("doctor", "nurse")


def test_only_doctors_can_unlock(client):
    assert client.post("/api/admin/accounts/nurse/unlock").status_code == 401
    assert client.post("/api/admin/accounts/nurse/unlock", headers=login(client)).status_code == 403


def test_summary_window_ignores_old_attempts(client, monkeypatch):
    fail(client, 2, "nurse")
    later = datetime.now() + timedelta(hours=25)
    monkeypatch.setattr(audit, "_now", lambda: later)
    assert audit.failed_sign_in_summary(hours=24)["total_attempts"] == 0
    assert audit.failed_sign_in_summary(hours=48)["total_attempts"] == 2


def test_entries_older_than_the_retention_period_are_removed(client, monkeypatch):
    fail(client, 2, "nurse")
    later = datetime.now() + timedelta(days=audit.RETENTION_DAYS + 1)
    monkeypatch.setattr(audit, "_now", lambda: later)

    client.get("/api/admin/audit", headers=login(client, "doctor"))

    remaining = audit.list_entries()["entries"]
    assert [e["action"] for e in remaining] == ["login"]


# --- password reset (merged with Clara's reset workflow) ---------------------

def make_nurse(client, doctor, username="nurse.reset", password="InitialPassword123!"):
    client.post("/api/admin/wards", headers=doctor, json={"name": "Ward A"})
    response = client.post("/api/admin/staff", headers=doctor, json={
        "username": username, "name": "Reset Nurse", "password": password, "role": "Nurse", "ward": "Ward A"})
    assert response.status_code == 201, response.text


def test_reset_requests_do_not_count_as_failed_sign_ins(client):
    for i in range(25):
        client.post("/api/forgot-password", json={"username": f"user{i % 5}"})
    assert client.post("/api/login", json={"username": "doctor", "password": "password123"}).status_code == 200
    summary = client.get("/api/admin/audit/failed-sign-ins", headers=login(client, "doctor")).json()
    assert summary["total_attempts"] == 0


def test_reset_requests_have_their_own_address_limit(client):
    statuses = [client.post("/api/forgot-password", json={"username": f"user{i}"}).status_code for i in range(21)]
    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429


def test_doctor_reset_clears_a_lockout(client):
    doctor = login(client, "doctor")
    make_nurse(client, doctor)
    fail(client, 5, "nurse.reset")
    assert security.login_throttle.locked_for("nurse.reset") > 0

    response = client.post("/api/admin/staff/nurse.reset/reset-password", headers=doctor,
                           json={"password": "NewSecurePassword123!"})

    assert response.status_code == 200
    assert security.login_throttle.locked_for("nurse.reset") == 0
    login(client, "nurse.reset", "NewSecurePassword123!")


def test_nurse_cannot_reset_passwords(client):
    doctor = login(client, "doctor")
    make_nurse(client, doctor)
    response = client.post("/api/admin/staff/nurse.reset/reset-password", headers=login(client),
                           json={"password": "NewSecurePassword123!"})
    assert response.status_code == 403


def test_reset_of_unknown_or_demo_account_is_refused(client):
    doctor = login(client, "doctor")
    body = {"password": "NewSecurePassword123!"}
    assert client.post("/api/admin/staff/nobody/reset-password", headers=doctor, json=body).status_code == 404
    assert client.post("/api/admin/staff/nurse/reset-password", headers=doctor, json=body).status_code == 422


def test_migration_keeps_a_pending_reset_request(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("""
            CREATE TABLE wards (name TEXT PRIMARY KEY COLLATE NOCASE);
            INSERT INTO wards VALUES ('Ward A');
            CREATE TABLE staff (
                username TEXT PRIMARY KEY, name TEXT NOT NULL, password TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('Nurse', 'Clinician', 'Admin')),
                ward TEXT REFERENCES wards (name),
                reset_requested INTEGER NOT NULL DEFAULT 0);
            INSERT INTO staff VALUES ('c.one', 'C One', 'x', 'Clinician', 'Ward A', 1);
        """)
        conn.commit()
    monkeypatch.setattr(db, "DB_FILE", str(path))

    row = {r["username"]: r for r in staff.list_staff()}["c.one"]

    assert row["role"] == "Nurse"
    assert row["reset_requested"] is True
