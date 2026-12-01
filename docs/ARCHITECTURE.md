# Architectural Design (final, P5)

## Components

```mermaid
flowchart TD
    UI["index.html<br/>Browser UI<br/>login, ward list, add patient,<br/>observation form, score breakdown,<br/>escalation inbox + CSV export,<br/>administration (doctor)"]
    API["main.py<br/>FastAPI routes + ward scoping<br/>/api/login, /api/logout, /api/patients,<br/>/api/ward-list, /api/observations,<br/>/api/escalations, /api/admin/*"]
    AUTH["auth.py<br/>sessions, require_role"]
    PAT["patients.py<br/>patient records, wards"]
    OBS["observations.py<br/>Observation fields, validation, storage<br/>(also a command-line entry tool)"]
    ESC["escalations.py<br/>create, route, list,<br/>acknowledge escalations"]
    EMAIL["notifications.py<br/>verified STARTTLS email<br/>best-effort background delivery"]
    subgraph SCORING["scoring/ package (pure functions, no I/O)"]
        NEWS["news2.py<br/>score_observation()"]
        SCORERS["scorers.py<br/>7 parameter scorers<br/>(common interface)"]
        BANDS["bands.py<br/>NEWS2 thresholds"]
        RISK["risk.py<br/>risk level, frequency,<br/>escalation decision"]
    end
    DB["db.py<br/>connections, schema,<br/>one-time JSON import"]
    SEC["security.py<br/>lockout, password rules,<br/>headers, CSP"]
    AUD["audit.py<br/>audit log"]
    STAFF["staff.py<br/>staff accounts, wards"]
    STORE[("caresight.db (SQLite)<br/>patients, observations, escalations,<br/>staff, wards, sessions, audit log")]

    UI -- "HTTP / JSON + bearer token" --> API
    API --> AUTH
    API --> PAT
    API --> OBS
    API --> NEWS
    API --> ESC
    API -. "new escalation only" .-> EMAIL
    PAT --> DB
    OBS --> DB
    ESC --> DB
    API --> SEC
    API --> AUD
    API --> STAFF
    AUTH --> DB
    AUD --> DB
    STAFF --> DB
    DB --> STORE
    OBS -.->|CLI only| NEWS
    NEWS --> SCORERS
    NEWS --> RISK
    SCORERS --> BANDS
    RISK --> BANDS
```

## Responsibilities

| Component | Responsibility | User stories |
| :--- | :--- | :--- |
| `index.html` | Presents sign-in, the ward list and add-patient form, the observation form and score breakdown, an escalation alert on save, the escalation inbox with acknowledge and CSV download, the trend chart, and (for doctors) staff, wards, failed sign-ins and the paged audit log | US-01 to US-13 |
| `auth.py` | Sessions (random tokens stored as hashes, 8-hour expiry), password hashing and the shared `require_role` dependency | US-01 |
| `db.py` | Opens SQLite connections, creates the schema, wraps work in transactions, imports old JSON data once | US-02, US-03, US-07, US-08 |
| `patients.py` | Patient records (ID, name, ward, bed), validation, duplicate ID and occupied-bed checks on create and update, ward list | US-02 |
| `escalations.py` | Turns a scoring result that requires escalation into an Open escalation, routed by risk level and tagged with the ward; lists by risk level then oldest first; acknowledges with a response note; builds the CSV summary | US-07, US-08, US-13 |
| `security.py` | Sign-in lockout and rate limiting, password rules, security headers and the page's Content-Security-Policy (script allowed by hash) | US-01, US-12 |
| `audit.py` | Writes audit entries; lists them a page at a time with filters; groups failed sign-ins per username; deletes entries older than 90 days | US-11 |
| `staff.py` | Staff accounts (Nurse or Doctor) and wards created by a Doctor, stored in the database with hashed passwords; password reset requests and doctor resets | US-12, US-01 |
| `notifications.py` | Reads email environment settings at runtime and sends an escalation summary through Gmail STARTTLS; never sends inline with the observation response | US-07 |
| `main.py` | HTTP routes protected by the shared `auth.py` session and role dependencies; limits a ward-assigned nurse to their ward; turns validation errors into `422` responses that name the bad fields | US-01 to US-13 |
| `observations.py` | Defines the seven fields and their valid ranges, validates a whole observation, saves and loads observations safely (atomic write, corrupt-file backup) | US-03 |
| `scoring/scorers.py` | One scorer class per parameter, all implementing `ParameterScorer.score(value)` | US-04 |
| `scoring/bands.py` | The only place NEWS2 thresholds are written | US-04, US-05 |
| `scoring/risk.py` | Maps total score and "any single 3" to risk level, observation frequency, escalation decision and recommended response | US-05, US-07 (input) |
| `scoring/news2.py` | Runs every scorer, adds the sub-scores, calls the risk rules and calculates the next-observation-due time | US-04, US-05, US-06 |

## Request flow: recording an observation

1. The nurse submits the form; the browser sends `POST /api/observations`.
2. `auth.require_role` verifies the bearer session and Nurse/Doctor role, and `main.py` checks that a ward-assigned nurse is working on their own ward. `main.py` derives the recorder from that session and checks that the patient exists, then calls `validate_observation_values()`. If any field is missing or out of range the response is `422` with a per-field message and **nothing is saved**.
3. Otherwise the observation is stamped with the time and saved by `observations.save_observation()`.
4. `scoring.score_observation()` returns sub-scores, total, risk level, frequency, next-due time and escalation flag.
5. `escalations.create_escalation_if_required()` reads the escalation decision from the score. If it is required, an Open escalation is saved with patient, score, risk level and required response.
6. Only after an escalation is saved, FastAPI schedules `notifications.send_escalation_notification()` as an in-process background task. The sender reads environment configuration at delivery time and uses verified STARTTLS; invalid configuration or delivery failure does not undo the saved records.
7. The response returns the saved observation, the score and the escalation (or `null`); the UI renders the breakdown table and an alert if an escalation was raised.
8. Nurses and doctors see open escalations through `GET /api/escalations`, sorted by risk level, then oldest first, optionally for one ward (a ward-assigned nurse only ever sees their ward). Listing, export and history requests never schedule email.
9. A nurse or doctor acknowledges one with `POST /api/escalations/{id}/acknowledge` and a response note. The status changes from Open to Acknowledged in a single write transaction, so a second acknowledgement gets `409`.

## Main design decisions

| Decision | Reason |
| :--- | :--- |
| **Scoring package has no I/O and no dependency on FastAPI or storage** | Scoring is the safety-critical part (NFR-01). Pure functions are easy to test exhaustively and can be reused by the API, the CLI and future escalation code. |
| **Thresholds in `bands.py` only** | NFR-04 and the P1 change-risk mitigation: a threshold change (for example SpO2 Scale 2) touches one file. |
| **One scorer class per parameter behind a common interface** | Adding or changing a parameter does not affect the others; each can be boundary-tested on its own. |
| **Scoring is separate from escalation routing** | `risk.py` only *decides* whether escalation is required. Creating and listing escalations is done by the separate `escalations.py` module, which only reads the scoring result, so escalation code never needs to change when scoring changes (NFR-04). |
| **Scores are calculated on read, not stored with the observation** | The stored data stays the raw measurements; if a band is corrected, history is re-scored correctly. |
| **FastAPI with a single static page** | Meets the Chrome/Firefox requirement (NFR-05) with the least tooling. Easy for all four members to run locally. |
| **SQLite through the standard library** | Gives transactions, unique constraints (one patient per bed) and safe concurrent writes with no server to install, so every member can run it. The modules kept their public functions, so routes and the scoring code did not change. Moving to PostgreSQL later only changes `db.py` and the SQL in the three storage modules. |
| **Routing is a table keyed by the risk level from `risk.py`** | Scoring still only decides *whether* to escalate; `escalations.ROUTES` decides *who*. Changing a team never touches scoring. |
| **Bearer token in memory, never cookies** | Removes CSRF as a class of attack without CSRF tokens; refreshing the page needs a new sign-in, which is acceptable on shared ward computers. |
| **Content-Security-Policy with a script hash** | The page is a single file with one inline script, so the server hashes it at start-up. Any injected script is refused by the browser even if escaping were missed somewhere. |
| **Acknowledge is a conditional update (`WHERE status = 'Open'`)** | Two staff cannot both acknowledge the same escalation, and the first response note is never overwritten. |
| **One escalation per qualifying observation** | Matches the US-07 criterion ("when it is saved, an Open escalation is created") and lets each escalation be acknowledged on its own in US-08. |
| **Salted PBKDF2 password hashes** | NFR-06 forbids storing passwords in plain text. |
| **Two roles: Nurse and Doctor (P5)** | Clinician and Nurse needed the same screens, so they were merged. Doctor combines clinical work with administration, so one senior account can review all wards and the audit log. `require_role` and the schema `CHECK` constraint make the two roles the only valid values; old records are converted on start-up. |
| **Ward scoping in the route layer** | The storage modules already filter by ward, so the routes only decide *which* ward a nurse may use. Doing it on the server means hiding a button can never be the only protection. |
| **Failed sign-ins summarised with SQL `GROUP BY`** | A flood of 100 failed attempts on one username becomes one row with a count. The full log is paged with `LIMIT`/`OFFSET` and an index on `(action, at)`, so the page stays fast as the log grows. |
| **Audit retention of 90 days** | Keeps the log useful and the database small on free hosting, while covering a typical review period. |
| **Doctor-led password reset** | Staff have no e-mail address in the system, so a reset link could not be delivered safely. A request flag plus a doctor reset needs no mail server, and the same reply for any username avoids revealing accounts. |
| **CSV for the export (US-13)** | Opens in any spreadsheet with no extra library; cells that start like a formula are prefixed with `'`. |

## Known limitations

- Sign-in lockout counters are in memory, so they apply per server process and reset on restart. Sessions themselves are in the database.
- Acknowledged is the final status; there is no separate Resolved step yet.
- Email delivery is disabled by default and best-effort only: in-process background tasks are not durable and are not automatically retried. See the US-07 instructions in `README.md`.
- Overdue flags (US-09) and the trend chart (US-10) are calculated in the browser from data the API already returns.
- The free Render host has a temporary disk, so the online demo database resets on each restart or deploy.
- There is no self-service reset e-mail; a forgotten password is reset by a doctor, who gives the temporary password to the member of staff in person.
