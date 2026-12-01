import json
from datetime import datetime, timedelta

import db

ACTIONS = (
    "login", "login_failed", "login_locked", "logout",
    "patient_created", "patient_updated", "observation_recorded",
    "escalation_created", "escalation_acknowledged", "escalations_exported",
    "staff_created", "ward_created", "account_unlocked",
    "password_reset_requested", "password_reset_completed",
)
FAILED_SIGN_IN_ACTIONS = ("login_failed", "login_locked")

RETENTION_DAYS = 90
PAGE_SIZE = 25
MAX_PAGE_SIZE = 200
SUMMARY_LIMIT = 20


def _now():
    return datetime.now()


def record(action, username=None, target=None, conn=None, **details):
    if action not in ACTIONS:
        raise ValueError(f"Unknown audit action {action!r}")
    row = (
        _now().isoformat(timespec="seconds"),
        username,
        action,
        None if target is None else str(target),
        json.dumps(details, sort_keys=True) if details else None,
    )
    sql = "INSERT INTO audit_log (at, username, action, target, details) VALUES (?, ?, ?, ?, ?)"
    if conn is not None:
        conn.execute(sql, row)
        return
    with db.transaction(write=True) as own:
        own.execute(sql, row)


def purge_older_than(days=RETENTION_DAYS):
    """Delete audit entries older than the retention period. Returns how many were removed."""
    cutoff = (_now() - timedelta(days=days)).isoformat(timespec="seconds")
    with db.transaction(write=True) as conn:
        return conn.execute("DELETE FROM audit_log WHERE at < ?", (cutoff,)).rowcount


def _filters(action=None, username=None, since=None, until=None, failed_only=False):
    clauses, params = [], []
    if failed_only:
        clauses.append(f"action IN ({', '.join('?' for _ in FAILED_SIGN_IN_ACTIONS)})")
        params.extend(FAILED_SIGN_IN_ACTIONS)
    if action:
        clauses.append("action = ?")
        params.append(action)
    if username and username.strip():
        clauses.append("username = ?")
        params.append(username.strip().lower())
    if since:
        clauses.append("at >= ?")
        params.append(since)
    if until:
        clauses.append("at < ?")
        params.append(until)
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def _entry(row):
    entry = dict(row)
    entry["details"] = json.loads(entry["details"]) if entry["details"] else {}
    return entry


def list_entries(limit=PAGE_SIZE, offset=0, action=None, username=None, since=None, until=None,
                 failed_only=False):
    """Return one page of the audit log, newest first, with the total number of matching entries."""
    limit = max(1, min(int(limit), MAX_PAGE_SIZE))
    offset = max(0, int(offset))
    where, params = _filters(action, username, since, until, failed_only)
    with db.transaction() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM audit_log{where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM audit_log{where} ORDER BY id DESC LIMIT ? OFFSET ?", [*params, limit, offset]
        ).fetchall()
    return {"entries": [_entry(row) for row in rows], "total": total, "limit": limit, "offset": offset}


def failed_sign_in_summary(hours=24, limit=SUMMARY_LIMIT):
    """Group recent failed sign-ins by username so a flood of attempts stays one row per account."""
    hours = max(1, min(int(hours), 24 * RETENTION_DAYS))
    since = (_now() - timedelta(hours=hours)).isoformat(timespec="seconds")
    placeholders = ", ".join("?" for _ in FAILED_SIGN_IN_ACTIONS)
    with db.transaction() as conn:
        totals = conn.execute(
            f"SELECT COUNT(*) AS attempts, COUNT(DISTINCT COALESCE(username, '')) AS accounts"
            f" FROM audit_log WHERE action IN ({placeholders}) AND at >= ?",
            [*FAILED_SIGN_IN_ACTIONS, since],
        ).fetchone()
        rows = conn.execute(
            f"SELECT username, COUNT(*) AS attempts, MIN(at) AS first_at, MAX(at) AS last_at,"
            f" SUM(action = 'login_locked') AS lockouts,"
            f" COUNT(DISTINCT json_extract(details, '$.ip')) AS addresses"
            f" FROM audit_log WHERE action IN ({placeholders}) AND at >= ?"
            f" GROUP BY username ORDER BY attempts DESC, last_at DESC LIMIT ?",
            [*FAILED_SIGN_IN_ACTIONS, since, max(1, min(int(limit), 100))],
        ).fetchall()
    accounts = [
        {
            "username": row["username"],
            "attempts": row["attempts"],
            "first_at": row["first_at"],
            "last_at": row["last_at"],
            "lockouts": row["lockouts"] or 0,
            "addresses": row["addresses"],
        }
        for row in rows
    ]
    return {
        "hours": hours,
        "total_attempts": totals["attempts"],
        "total_accounts": totals["accounts"],
        "accounts": accounts,
    }
