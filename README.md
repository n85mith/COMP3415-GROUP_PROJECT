# CareSight: Explainable Early Warning Score and Escalation Platform

## Project Overview
**CareSight** is a ward-based web application for a clinical simulation. Nurses and clinicians record seven observations, and CareSight calculates the **NEWS2** (National Early Warning Score 2, SpO2 Scale 1) sub-scores, total, risk level, recommended response and next observation time. Staff can see the breakdown behind each score. Use synthetic patient data only. CareSight is an educational simulation and is not for clinical use.

The full requirements, user stories and plan are in the P1 report. See the [architecture](docs/ARCHITECTURE.md), [testing notes](docs/TESTING.md) and [final backlog](docs/BACKLOG.md) for the implementation, and the [P2 iteration review](docs/ITERATION_REVIEW.md) for earlier context. **New users should start with the [User Guide](docs/USER_GUIDE.md).**

Online demo: https://caresight-0bvp.onrender.com (free hosting: the first visit after a quiet period takes about a minute to wake up).

---

##  Team Information — **Edge Case Devs**

| Full Name | Lakehead Email Address | GitHub Profile |
| :--- | :--- | :--- |
| **Krish Bista** | `kbista@lakeheadu.ca` | [@krish-bista](https://github.com/krish-bista) |
| **Nate Smith** | `Lnsmith1@lakeheadu.ca` | [@n85mith](https://github.com/n85mith) |
| **Clara Kress** | `cjkress@lakeheadu.ca` | _Profile Link_ |
| **Nischal Shrestha** | `nshrest2@lakeheadu.ca` | _Profile Link_ |

Repository: https://github.com/n85mith/COMP3415-GROUP_PROJECT

---

## What the final system does (P5)

| User story | Feature | Where |
| :--- | :--- | :--- |
| US-01 | Login with expiring bearer tokens, server-side Nurse / Doctor role checks, account lockout and sign-in rate limiting. Sessions survive server restarts when the database is preserved. A user who forgot their password can ask for a reset, and a Doctor sets a new one | `auth.py`, `security.py`, `staff.py`, `main.py`, `index.html` |
| US-02 | Create, view, list and edit patients (ID, name, ward, bed); duplicate IDs and occupied beds get rejected; a ward list shows each patient's latest score, risk level and open escalation count, filterable by ward | `patients.py`, `main.py`, `index.html` |
| US-03 | Record the seven observations with validation, timestamp and recorder; invalid or incomplete sets are rejected and nothing is saved | `observations.py`, `main.py` |
| US-04 | One NEWS2 scorer per parameter behind a common interface, with thresholds in one file | `scoring/scorers.py`, `scoring/bands.py` |
| US-05 | Total score, risk level (Low / Low-medium / Medium / High), observation frequency and next-due time | `scoring/risk.py`, `scoring/news2.py` |
| US-06 | Score breakdown with raw values, sub-scores and total; parameters scoring 3 are highlighted | `index.html`, `scoring/news2.py` |
| US-07 | A total of 5 or more, or a sub-score of 3, creates an open escalation tagged with the patient's ward and a response team based on risk (High: critical care outreach, Medium: ward doctor or acute care team, Low-medium: ward doctor). The inbox sorts by risk, then oldest first, and filters by status; the API also filters by ward. Optional email goes to configured recipients on a best-effort basis | `escalations.py`, `notifications.py`, `main.py`, `index.html` |
| US-07 (UI) | Escalation inbox coloured by risk level, filterable by status | `index.html` |
| US-08 | Nurses and doctors acknowledge an open escalation with a required response note from the inbox; the record keeps who acknowledged it and when; an escalation can only be acknowledged once | `escalations.py`, `main.py`, `index.html` |
| US-09 | Ward list shows when each patient's next observation is due and flags overdue patients | `index.html` |
| US-10 | Per-patient NEWS2 score trend chart, with a text alternative for screen readers | `index.html` |
| US-11 | Audit log of sign-ins, patient, observation, escalation, staff and ward actions; Doctor only. Failed sign-ins are grouped one row per username (so 100 attempts is one row), the full log is paged 25 at a time with filters, a locked account can be unlocked, and entries older than 90 days are removed | `audit.py`, `main.py`, `index.html` |
| US-12 | Doctor-managed wards and staff accounts with server-side role enforcement; a nurse assigned to a ward only sees and changes that ward's patients and escalations | `staff.py`, `auth.py`, `main.py`, `index.html` |
| US-13 | Download the escalation summary (current status filter) as a CSV file; spreadsheet formulas in the data are neutralised and every export is audited | `escalations.py`, `main.py`, `index.html` |

All 13 planned user stories are done. See [`docs/BACKLOG.md`](docs/BACKLOG.md).

---

## Running the system

Requires Python 3.10 or newer. CI and Render use Python 3.12.

```bash
# 1. Create a virtual environment and install dependencies
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt

# 2. Start the web app
python -m uvicorn main:app --reload
```

On Windows PowerShell, run the virtual environment's Python directly after `python -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Open [the local app](http://127.0.0.1:8000/) and sign in with a demo account. If port 8000 is busy, add `--port 8765` to the server command and open [port 8765](http://127.0.0.1:8765/).

| Role | Username | Password |
| :--- | :--- | :--- |
| Nurse | `nurse` | `password123` |
| Doctor | `doctor` | `password123` |

These are **demo-only** accounts for synthetic data. There are two roles:

- **Nurse** (ward staff): ward list, patients, observations, the escalation inbox, acknowledging escalations and the CSV export. A nurse account created by a doctor is assigned to a ward and only sees that ward. The demo `nurse` has no ward, so it sees every ward.
- **Doctor**: everything a nurse can do on every ward, plus **Administration** (staff accounts, password resets, wards, failed sign-ins and the audit log).

In P5 the old Clinician role was merged into Nurse and Admin was renamed Doctor. Existing databases are converted automatically on start-up. Patient self-registration has been removed.

On a fresh database, sign in as a Doctor and create a ward in **Administration**. In **Ward List**, choose **Add patient** to create a synthetic record and select its ward from the dropdown. Use the row's **Edit** action to update it, or **Observe** to enter the seven observations and choose **Save & Score**. Observations require an existing patient. A qualifying observation (for example consciousness `V`) shows an alert and adds an entry under **Escalations**. Open [the interactive API docs](http://127.0.0.1:8000/docs) on the port used by your local server.

**Command-line entry** (no web server needed): `python observations.py`

Patient records, observations, escalations, staff records, wards, sessions and audit entries are stored in `caresight.db` next to the code. The database is ignored by Git. Set `CARESIGHT_DB` to use a different file. When creating the database, CareSight imports legacy `patients.json`, `observations.json`, `escalations.json` and `staff.json` files found in the database's directory and leaves the originals in place.

### US-12 staff and ward administration

A Doctor can open **Administration** to create wards and staff accounts, reset staff passwords, review failed sign-ins and read the audit log. New staff passwords must contain 12-128 characters. The app rejects passwords that contain the username, appear on its common-password list or repeat a single character. Create a ward in **Administration** before assigning it to a Nurse account. Doctor accounts can omit the ward.

**Forgotten passwords:** on the sign-in page, **Forgot password** sends a reset request. The answer is the same whether or not the username exists, so it cannot be used to discover accounts. The request is flagged in the doctor's staff list; the doctor chooses **Reset password**, sets a temporary password and gives it to the member of staff in person. Resetting a password signs that account out everywhere and clears any sign-in lockout. Reset requests have their own limit (5 per username and 20 per address in 15 minutes), separate from sign-in attempts.

Demo accounts remain available with the usernames and password listed above. Staff accounts are stored (with hashed passwords) in `caresight.db`, which is git-ignored. Do not add real account credentials or the database to Git.

A nurse's ward assignment is enforced on the server: the ward list, patients, observations, escalations and export only include that ward, and requests for another ward return `403`.

### US-07 escalation email notifications

Email is disabled by default. To enable local testing, use a dedicated project Gmail account, turn on 2-Step Verification, and create a Google App Password if App Passwords are supported for that account. Use only the App Password; never use or share the account's normal Google password. Do not commit credentials.

Copy `.env.example` to `.env`, then set `CARESIGHT_EMAIL_ENABLED=true`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, and `ESCALATION_RECIPIENTS`. The recipients value is a comma-separated explicit allowlist; for a manual test, use only a test mailbox you control. This project does not automatically load `.env` files. Export its values in the shell before starting the server:

```bash
set -a
. ./.env
set +a
uvicorn main:app --reload
```

Restart the server after changing the environment. `.env` is git-ignored; `.env.example` contains blank placeholders only.

To manually test, sign in with a clinical account, create a synthetic patient, then save an observation that qualifies for an escalation (for example, consciousness `C` triggers a single-parameter escalation). Confirm that the escalation appears in the Escalations view and that the configured test recipient receives a message with the subject `[CareSight DEMO] Escalation alert`; check spam if it is not in the inbox. This project does not send a test message at startup or through an unauthenticated endpoint.

Delivery uses verified STARTTLS and is best-effort via an in-process background task. Invalid configuration or SMTP/network failures are logged in sanitized form and do not undo a saved observation or escalation. There are no automatic retries or durable queue, and process exit can lose a pending task; repeated qualifying observations create separate escalations and may each generate a notification. Notifications are for an educational simulation only, not a real clinical alert system.

## Online demo (Render)

In Render, choose **New → Blueprint**, connect this repository and apply [`render.yaml`](render.yaml). The Blueprint configures a free web service and triggers a deploy when `main` changes. After the service goes idle, the first request can take about a minute. SQLite data, including demo records and sessions, is lost when the service spins down, restarts or redeploys. Use synthetic data only. The built-in demo accounts, including Doctor, use publicly documented credentials. [Render free web service limits](https://render.com/docs/free#free-web-services)

Keep Gmail notifications disabled on Render Free. CareSight uses SMTP port `587`, which the free plan blocks. The escalation inbox still works. Follow the local email setup above to demo delivery. [Render outbound port limits](https://render.com/docs/free#other-limitations)

The Blueprint enables forwarded headers for client IP detection. Per-IP sign-in limits depend on the hosting proxy supplying a trustworthy client address.

## Running the tests

```bash
pytest -v          # backend tests
flake8 .           # lint (also run in CI)
```

The [test plan](docs/TESTING.md) maps user stories to test coverage. GitHub Actions runs lint, backend tests and browser tests on pushes to `main` and on pull requests. [CI workflow](.github/workflows/ci.yml)

Browser tests run separately with Node.js 20 or newer and the Python dependencies installed.

```bash
npm ci
npx playwright install chromium
npm run test:browser
```

Playwright starts an isolated FastAPI server on port 8767 with temporary storage. It uses the repository's `.venv` when available. Set `CARESIGHT_PYTHON` to select a different Python executable.

## API notes

The patient edit form sends `PATCH /api/patients/{patient_id}` with one or more of `name`, `ward` and `bed` in the JSON body. The API returns the updated record, `404` for an unknown patient, `409` for an occupied bed or `422` for invalid input. Backend tests exercise the real update endpoint. The browser edit test uses stubbed responses to cover both a successful edit and an unavailable route.

### Escalation API

| Method and path | Role | Purpose |
| :--- | :--- | :--- |
| `GET /api/escalations?status=Open&ward=` | Nurse, Doctor | List escalations. `status` defaults to `Open`, accepts `Acknowledged` and can be empty to list all statuses |
| `GET /api/escalations/export?status=&ward=` | Nurse, Doctor | US-13: the same list as a CSV download |
| `GET /api/escalations/{id}` | Nurse, Doctor | One escalation with patient name, ward and bed |
| `POST /api/escalations/{id}/acknowledge` | Nurse, Doctor | Body `{"response_note": "..."}`. Returns the updated escalation; `409` if already acknowledged, `422` if the note is missing or over 1000 characters |

### Password reset API

| Method and path | Role | Purpose |
| :--- | :--- | :--- |
| `POST /api/forgot-password` | Anyone | Body `{"username": "..."}`. Flags a reset request; always returns the same message. `429` when the reset request limit is reached |
| `POST /api/admin/staff/{username}/reset-password` | Doctor | Body `{"password": "..."}`. Sets a new password, clears the request and lockout, and ends that account's sessions |

### Audit API (Doctor only)

| Method and path | Purpose |
| :--- | :--- |
| `GET /api/admin/audit?limit=25&offset=0&action=&username=&since=&until=&failed_only=` | One page of the audit log, newest first, with `total` for paging. `since` and `until` are dates (`YYYY-MM-DD`). |
| `GET /api/admin/audit/failed-sign-ins?hours=24` | Failed sign-ins grouped by username: attempts, first and last attempt, number of addresses, lockouts and whether the account is locked now |
| `POST /api/admin/accounts/{username}/unlock` | Clears a sign-in lockout early; recorded in the audit log |

## Project layout

```
auth.py             Shared session management and require_role dependency
main.py             FastAPI routes for authentication, clinical workflows and administration
db.py               SQLite connection, schema and one-time import of old JSON data
index.html          Sign-in, ward list, patient forms, observation entry, escalation inbox and administration
observations.py     Observation fields, validation and storage (also a CLI)
patients.py         Patient records (ID, name, ward, bed): create, update, list
escalations.py      Creates, routes, lists and acknowledges escalations from the scoring result
security.py         Sign-in lockout and rate limiting, password rules, security headers and CSP
audit.py            Audit log of user actions
staff.py            Staff accounts and wards (US-12)
notifications.py    Best-effort Gmail delivery for new escalations (US-07)
scoring/
  bands.py          NEWS2 thresholds (the one place they are defined)
  scorers.py        One scorer class per parameter
  risk.py           Risk level, frequency, escalation decision
  news2.py          Aggregates sub-scores into the full result
tests/              pytest suites
browser_tests/      Playwright suites and isolated test server
docs/               User guide, architecture, testing plan, final backlog, iteration review
```

---

##  Technology Stack

* **Frontend**: HTML, CSS and vanilla JavaScript (single page)
* **Backend API**: Python 3 with FastAPI
* **Storage**: SQLite (Python standard library `sqlite3`, no extra install)
* **DevOps & QA**: pytest, flake8, Playwright, GitHub Actions (CI runs lint, the backend tests and the browser tests)

## Authentication

Login returns an eight-hour bearer token. The browser holds it in page memory, so refreshing requires signing in again. Signing out revokes the token on the server. The database stores a hash of each token, so unexpired sessions survive a server restart when the database is preserved. See [the shared authentication helper](docs/AUTH.md) for endpoint integration, the access matrix and the security measures.

### Security measures

| Threat | Protection |
| :--- | :--- |
| Password guessing | Five failures for a username within 15 minutes lock it for 15 minutes. Twenty failures from one address within 15 minutes trigger an address limit. Requests blocked by either limit return `429` with `Retry-After`. Unknown usernames receive the same generic error as incorrect passwords. |
| Weak passwords | Staff passwords: 12-128 characters, not containing the username, not a common password. Stored as salted PBKDF2 hashes. |
| Cross-site scripting (XSS) | The UI escapes dynamic text or inserts it as text. A Content Security Policy allows the page's scripts by SHA-256 hash and blocks inline event handlers. |
| Cross-site request forgery (CSRF) | Protected requests require an explicit bearer token in the `Authorization` header. The browser does not attach it as a cookie, and the API does not enable cross-origin access through CORS. |
| Clickjacking, MIME sniffing, leaks | `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on the API. |
| Accountability | Audit log of sign-ins (including failures and lockouts), password reset requests and resets, exports, unlocks and every change to patients, observations, escalations, staff and wards. Failed sign-ins are summarised per username so a flood of attempts stays readable; entries are kept for 90 days. |
| Over-sharing between wards | Nurses assigned to a ward can only read and change that ward's data (checked on the server). |
| Spreadsheet formula injection | CSV export prefixes cells starting with `=`, `+`, `-`, `@`, tab or carriage return with `'`. |

The sign-in limits are kept in memory, so they reset when the server restarts and apply per server process.
