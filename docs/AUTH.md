# Authentication and role checks

Import the shared dependency from `auth.py` for every protected endpoint.

```python
from fastapi import Depends
from auth import require_role

@app.post("/api/example")
def example(user: dict = Depends(require_role("Nurse", "Doctor"))):
    return {"recorded_by": user["username"]}
```

Supported roles are `Nurse` and `Doctor` (`auth.NURSE`, `auth.DOCTOR`; `auth.CLINICAL_ROLES` lists both). List each allowed role explicitly. In P5 the old `Clinician` role was merged into `Nurse` and `Admin` was renamed `Doctor`; `db.py` converts stored staff accounts automatically. The dependency returns the authenticated username, name and current server-side role, without the password hash.

Send the login response's `access_token` in `Authorization: Bearer <token>`. Missing, malformed, expired and revoked tokens return `401` with a Bearer challenge. An authenticated user with a disallowed role receives `403` before the endpoint runs.

Sessions use random opaque tokens, stored as SHA-256 hashes in the `sessions` table of the SQLite database, and expire after eight hours. A server restart does not sign anyone out. Expired sessions are deleted the next time anyone signs in.

## Sign-in protection

`security.login_throttle` runs before the password check:

- 5 failed sign-ins for one username within 15 minutes lock it for 15 minutes.
- 20 failed sign-ins from one IP address within 15 minutes block that address for the rest of the window.
- Blocked attempts return `429` with a `Retry-After` header, even if the password is correct.
- Unknown usernames are counted and locked in the same way, and a dummy password hash is checked, so neither the response nor its timing reveals whether an account exists.
- A successful sign-in clears the failure count for that username.

These counters are held in memory, so they are per process and reset on restart. Every sign-in, failure, lockout and sign-out is written to the audit log.

Doctors see failed sign-ins in **Administration**, grouped one row per username for the last 24 hours (attempts, last attempt, number of addresses, lockouts, locked now). A doctor can unlock a locked username early; the unlock is audited. The full audit log is paged (25 per page, at most 200 per request) and can be filtered by action, user, date range or failed sign-ins only. Entries older than 90 days are deleted when the log is opened.

## Password reset

- `POST /api/forgot-password` (public) flags a reset request for a staff account. The reply is the same whether or not the username exists.
- Requests use `security.reset_throttle`, a separate limiter (5 per username, 20 per address in 15 minutes), so reset requests never count as failed sign-ins.
- A Doctor sees **Reset requested** in the staff list and uses `POST /api/admin/staff/{username}/reset-password`. The new password must pass the same rules; the account's sessions are deleted, its sign-in lockout is cleared and both the request and the reset are audited.
- Demo accounts cannot be reset.


## Endpoint access

| Endpoint | Access |
| --- | --- |
| `GET /` | Public sign-in page |
| `POST /api/login` | Public, valid credentials required |
| `POST /api/forgot-password` | Public (rate limited) |
| `POST /api/logout` | Any authenticated Nurse or Doctor |
| `POST /api/observations` | Nurse or Doctor (ward-scoped for nurses) |
| `GET /api/patients/{patient_id}/observations` | Nurse or Doctor (ward-scoped for nurses) |
| `GET`, `POST /api/patients`; `GET`, `PATCH /api/patients/{patient_id}` | Nurse or Doctor (ward-scoped for nurses) |
| `GET /api/wards`, `GET /api/ward-list` | Nurse or Doctor (ward-scoped for nurses) |
| `GET /api/escalations`, `GET /api/escalations/export`, `GET /api/escalations/{id}`, `POST /api/escalations/{id}/acknowledge` | Nurse or Doctor (ward-scoped for nurses) |
| `GET`, `POST /api/admin/staff`; `GET`, `POST /api/admin/wards`; `GET /api/admin/audit`; `GET /api/admin/audit/failed-sign-ins`; `POST /api/admin/accounts/{username}/unlock`; `POST /api/admin/staff/{username}/reset-password` | Doctor |

**Ward scoping.** A nurse with an assigned ward only sees that ward: list endpoints are filtered to it, asking for another ward returns `403`, and reading or changing a patient or escalation on another ward returns `403`. Doctors, and nurse accounts without a ward (the demo `nurse`), see every ward.

`POST /api/register` has been removed. Demo accounts are defined in `auth.USERS`; Doctors create other staff accounts (US-12). Use the session user's `username` for saved actions. Never trust a client-supplied role or recorder.

The browser keeps its token in memory and sends it with protected requests. Refreshing the page requires another login. Logout revokes the current token. A `401` during observation entry returns the user to sign-in, while `403` shows a permission error.
