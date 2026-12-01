import sqlite3

import pytest

import staff


def login(client, username="doctor", password="password123"):
    response = client.post(
        "/api/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return {
        "Authorization": f"Bearer {response.json()['access_token']}",
        "response": response.json(),
    }


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/admin/staff"),
        ("post", "/api/admin/staff"),
        ("get", "/api/admin/wards"),
        ("post", "/api/admin/wards"),
    ],
)
def test_admin_routes_require_authentication(client, method, path):
    if method == "get":
        response = getattr(client, method)(path)
    else:
        response = getattr(client, method)(path, json={})
    assert response.status_code == 401


@pytest.mark.parametrize("username", ["nurse"])
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/admin/staff"),
        ("post", "/api/admin/staff"),
        ("get", "/api/admin/wards"),
        ("post", "/api/admin/wards"),
    ],
)
def test_admin_routes_reject_clinical_roles(client, username, method, path):
    headers = {"Authorization": login(client, username)["Authorization"]}
    if method == "get":
        response = getattr(client, method)(path, headers=headers)
    else:
        response = getattr(client, method)(path, headers=headers, json={})
    assert response.status_code == 403


def test_admin_creates_lists_and_persists_wards(client):
    headers = {"Authorization": login(client)["Authorization"]}
    response = client.post(
        "/api/admin/wards",
        headers=headers,
        json={"name": "Ward A"},
    )
    assert response.status_code == 201
    assert response.json() == {"name": "Ward A"}
    assert client.get("/api/admin/wards", headers=headers).json() == ["Ward A"]
    duplicate = client.post(
        "/api/admin/wards",
        headers=headers,
        json={"name": "ward a"},
    )
    assert duplicate.status_code == 409


@pytest.mark.parametrize("name", ["", "   ", None])
def test_invalid_ward_names_return_422(client, name):
    headers = {"Authorization": login(client)["Authorization"]}
    response = client.post(
        "/api/admin/wards",
        headers=headers,
        json={"name": name},
    )
    assert response.status_code == 422


def test_admin_creates_staff_staff_can_login_and_logout(client):
    headers = {"Authorization": login(client)["Authorization"]}
    client.post(
        "/api/admin/wards",
        headers=headers,
        json={"name": "Ward A"},
    )
    response = client.post(
        "/api/admin/staff",
        headers=headers,
        json={
            "username": "Nurse.Two",
            "name": "Taylor Smith",
            "password": "ExamplePass123!",
            "role": "Nurse",
            "ward": "ward a",
        },
    )
    assert response.status_code == 201
    assert response.json() == {
        "username": "nurse.two",
        "name": "Taylor Smith",
        "role": "Nurse",
        "ward": "Ward A",
        "reset_requested": False,
    }
    assert "password" not in response.text

    nurse = login(client, "NURSE.TWO", "ExamplePass123!")
    assert nurse["response"]["ward"] == "Ward A"
    nurse_headers = {"Authorization": nurse["Authorization"]}
    assert client.get("/api/admin/staff", headers=nurse_headers).status_code == 403
    assert client.post("/api/logout", headers=nurse_headers).status_code == 204
    assert client.get("/api/admin/staff", headers=nurse_headers).status_code == 401


@pytest.mark.parametrize(
    ("role", "ward"),
    [
        ("Patient", "Ward A"),
        ("Nurse", None),
        ("Nurse", "Unknown Ward"),
        ("Clinician", "Ward A"),
        ("Admin", None),
    ],
)
def test_invalid_staff_fields_return_422(client, role, ward):
    headers = {"Authorization": login(client)["Authorization"]}
    response = client.post(
        "/api/admin/staff",
        headers=headers,
        json={
            "username": "new.staff",
            "name": "New Staff",
            "password": "ExamplePass123!",
            "role": role,
            "ward": ward,
        },
    )
    assert response.status_code == 422


@pytest.mark.parametrize("username", ["DOCTOR", "Nurse.Two"])
def test_duplicate_usernames_include_case_variations(client, username):
    headers = {"Authorization": login(client)["Authorization"]}
    if username == "Nurse.Two":
        client.post(
            "/api/admin/wards",
            headers=headers,
            json={"name": "Ward A"},
        )
        client.post(
            "/api/admin/staff",
            headers=headers,
            json={
                "username": "nurse.two",
                "name": "First Staff",
                "password": "ExamplePass123!",
                "role": "Doctor",
            },
        )
    response = client.post(
        "/api/admin/staff",
        headers=headers,
        json={
            "username": username,
            "name": "Duplicate",
            "password": "ExamplePass123!",
            "role": "Doctor",
        },
    )
    assert response.status_code == 409


def test_doctor_created_doctor_can_use_clinical_and_admin_routes(client):
    headers = {"Authorization": login(client)["Authorization"]}
    response = client.post(
        "/api/admin/staff",
        headers=headers,
        json={
            "username": "doctor.two",
            "name": "Second Doctor",
            "password": "ExamplePass123!",
            "role": "Doctor",
        },
    )
    assert response.status_code == 201
    doctor = login(client, "doctor.two", "ExamplePass123!")
    doctor_headers = {"Authorization": doctor["Authorization"]}
    assert client.get("/api/patients", headers=doctor_headers).status_code == 200
    assert client.get("/api/escalations", headers=doctor_headers).status_code == 200
    assert client.get("/api/admin/staff", headers=doctor_headers).status_code == 200


def test_unavailable_staff_storage_returns_503(client, monkeypatch):
    headers = {"Authorization": login(client)["Authorization"]}

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    for name in ("list_staff", "create_staff", "list_wards", "create_ward"):
        monkeypatch.setattr(staff, name, broken)

    assert client.get("/api/admin/staff", headers=headers).status_code == 503
    assert client.get("/api/admin/wards", headers=headers).status_code == 503
    assert client.post("/api/admin/wards", json={"name": "Ward Z"}, headers=headers).status_code == 503
    assert client.post("/api/admin/staff", headers=headers, json={
        "username": "sam.lee", "name": "Sam", "password": "violet otter canoe", "role": "Doctor",
    }).status_code == 503


def test_forgot_password_and_admin_reset_flow(client):
    admin_headers = {"Authorization": login(client)["Authorization"]}
    assert client.post("/api/admin/wards", headers=admin_headers, json={"name": "Ward A"}).status_code == 201
    create_res = client.post(
        "/api/admin/staff",
        headers=admin_headers,
        json={
            "username": "nurse.reset",
            "name": "Reset Nurse",
            "password": "InitialPassword123!",
            "role": "Nurse",
            "ward": "Ward A",
        },
    )
    assert create_res.status_code == 201

    old_session = login(client, "nurse.reset", "InitialPassword123!")
    old_headers = {"Authorization": old_session["Authorization"]}

    req_known = client.post("/api/forgot-password", json={"username": "nurse.reset"})
    req_unknown = client.post("/api/forgot-password", json={"username": "does.not.exist"})
    assert req_known.status_code == 200
    assert req_unknown.status_code == 200
    assert req_known.json() == req_unknown.json()

    staff_rows = {row["username"]: row for row in client.get("/api/admin/staff", headers=admin_headers).json()}
    assert staff_rows["nurse.reset"]["reset_requested"] is True

    nurse_headers = {"Authorization": login(client, "nurse")["Authorization"]}
    forbidden = client.post(
        "/api/admin/staff/nurse.reset/reset-password",
        headers=nurse_headers,
        json={"password": "NewSecurePassword123!"},
    )
    assert forbidden.status_code == 403

    weak = client.post(
        "/api/admin/staff/nurse.reset/reset-password",
        headers=admin_headers,
        json={"password": "short"},
    )
    assert weak.status_code == 422

    reset_ok = client.post(
        "/api/admin/staff/nurse.reset/reset-password",
        headers=admin_headers,
        json={"password": "NewSecurePassword123!"},
    )
    assert reset_ok.status_code == 200
    assert reset_ok.json() == {"username": "nurse.reset", "reset_requested": False}

    assert client.get("/api/patients", headers=old_headers).status_code == 401
    assert client.post(
        "/api/login", json={"username": "nurse.reset", "password": "InitialPassword123!"}
        ).status_code == 401
    new_session = login(client, "nurse.reset", "NewSecurePassword123!")
    assert new_session["response"]["role"] == "Nurse"

    audit_entries = client.get("/api/admin/audit", headers=admin_headers).json()["entries"]
    actions = [entry["action"] for entry in audit_entries]
    assert "password_reset_requested" in actions
    assert "password_reset_completed" in actions


def test_forgot_password_is_rate_limited(client):
    for _ in range(5):
        res = client.post("/api/forgot-password", json={"username": "spam.user"})
        assert res.status_code == 200

    blocked = client.post("/api/forgot-password", json={"username": "spam.user"})
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
