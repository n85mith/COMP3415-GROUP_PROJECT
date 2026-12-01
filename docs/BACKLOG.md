# Final Product Backlog (P5)

Status at the end of the project (P5). All planned stories are done; deferred work is listed below.

| ID | User story | Priority | Points | P1 status | **Current status** | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| US-01 | Login and Role-Based Access | Blocker | 5 | To Do | **Done** | Expiring bearer sessions, shared role dependency, logout revocation, patient self-registration removed. P4: sessions stored in the database (survive a restart), account lockout, sign-in rate limiting, security headers and CSP. P5: two roles, Nurse and Doctor (Clinician merged into Nurse, Admin renamed Doctor); forgot-password request on the sign-in page and a doctor-led password reset (Clara). |
| US-02 | Manage Patient Records | Blocker | 3 | To Do | **Done** | Create, view, list and edit patients (ID, name, ward, bed); duplicate IDs and occupied beds rejected on create and edit; missing or over-long fields named; ward list with latest score, risk, next-due time and open escalation count, filterable by ward. Ward assignment of staff is done in US-12. |
| US-04 | NEWS2 Sub-Scores | Blocker | 5 | To Do | **Done** | All seven scorers and boundary tests. |
| US-03 | Record Observations | Blocker | 5 | To Do | **Done** | Entry, validation, timestamp and recorder via UI, API and CLI. P4: stored in SQLite; old JSON data imported once; form has inline errors, keyboard use and a narrow-screen layout. |
| US-05 | Aggregate Score, Risk Level and Observation Frequency | Critical | 5 | To Do | **Done** | Risk level, frequency, next-due time and escalation flag. |
| US-06 | Score Breakdown | Critical | 2 | To Do | **Done** | Breakdown table in UI and API; parameters scoring 3 highlighted. |
| US-07 | Escalation Alerts | Critical | 5 | To Do | **Done** | A total of 5+ or any single 3 creates an Open escalation, routed by risk level (critical care outreach / ward doctor or acute care team / ward doctor) and tagged with the ward. Inbox coloured by risk level, sorted by risk then oldest first, filterable by status and ward. Best-effort email to a project Gmail account (disabled by default). |
| US-08 | Acknowledge and Respond to Escalation | Critical | 3 | To Do | **Done** | A nurse or doctor responds from the inbox with a required note; who and when are recorded; an escalation can only be acknowledged once, even by two people at the same moment. |
| US-09 | Overdue Observation Flags | Major | 3 | To Do | **Done** | Ward list shows the next-due time and flags overdue patients. |
| US-12 | Manage Staff, Roles and Wards | Major | 3 | To Do | **Done** | Doctor creates wards and staff accounts (with ward assignment) and the password rules are enforced. P5: a nurse's ward assignment now limits what they see and change, checked on the server. |
| US-10 | Score Trend View | Major | 5 | To Do | **Done** | Per-patient chart of NEWS2 totals coloured by risk, with a text alternative. |
| US-11 | Audit Log | Major | 5 | To Do | **Done** | Sign-ins (including failures and lockouts) and every change to patients, observations, escalations, staff and wards; Doctor-only screen and API. P5: failed sign-ins grouped per username, paged log with filters, unlock, 90-day retention. |
| US-13 | Export Escalation Summary | Minor | 3 | To Do | **Done** | P5: CSV download of the escalation list (current status filter, ward-scoped for nurses), safe against spreadsheet formula injection, audited. |

## Progress summary

- **Done:** US-01 to US-13 = 52 of 52 points (100%).
- **Incomplete:** none.
- **P5 plan:** Nischal - role merge, ward scoping, US-13 export, audit log clean-up, final testing, documentation and report; Clara - forgot-password request, doctor-led password reset and sign-in page improvements (pull request #8, merged into the P5 branch); Nate - final presentation; Krish - unavailable this iteration (UI and Playwright work from P4 remains).
- **P4 plan:** Nate - web security, US-12, US-07 email, stretch US-11; Nischal - US-02 backend and database, US-07 core, US-08 backend, QA, CI and this report; Krish - sign-in, navigation, patient and observation UI with Playwright tests; Clara - escalation inbox, acknowledge screen, US-09, stretch US-10.

## Deferred (not in the agreed scope)

| Item | Why deferred |
| :--- | :--- |
| Self-service password reset by e-mail | Staff accounts have no e-mail address and the demo has no verified mail domain. P5 delivers a doctor-led reset instead: staff request it from the sign-in page and a doctor sets a temporary password. |
| Resolved status after Acknowledged | Not in the P1 acceptance criteria; acknowledging with a note meets US-08. |
| Retrying failed e-mail notifications | E-mail is best-effort and off by default; the inbox is the primary alert. |
| Measuring NFR-03 (scoring under 500 ms) in CI | Scoring is pure Python and runs in well under a millisecond locally, but there is no automated timing test. |
| PostgreSQL | SQLite meets the scale of a ward demo; storage is isolated in `db.py` and the storage modules. |
| Sign-in counters shared between server processes | Counters are in memory (one process on Render). |

## Significant changes in P5

1. **Two roles instead of three.** Nurse and Clinician did almost the same work and the team found the split confusing in the demo, so Clinician was merged into Nurse. Admin was renamed Doctor and also gets every clinical screen, so a senior clinician can review all wards and the audit log. Existing staff records are converted automatically.
2. **Ward scoping (the P4 known gap).** A nurse's ward assignment is now enforced by the server.
3. **US-13 delivered.** CSV export completes the backlog.
4. **Audit log made usable at scale.** Grouping failed sign-ins per username, paging, filters, unlock and 90-day retention stop a flood of failed sign-ins from burying the useful entries.
5. **Password reset.** Staff who forget their password request a reset from the sign-in page; a doctor sets a temporary password, which also ends the account's sessions and clears any lockout. Reset requests have their own limit so they can never lock other people out of signing in.

## Significant changes from P3

1. **Database.** All data (patients, observations, escalations, staff, wards, sessions, audit log) moved from JSON files to SQLite. Existing JSON data is imported once. PostgreSQL was considered; SQLite needs no server, so every member can run the project, and the move to PostgreSQL later only affects `db.py` and the SQL in the storage modules.
2. **Both stretch goals delivered.** US-10 and US-11 were stretch goals and are done.
3. **Security work counted inside US-01.** Lockout, rate limiting, password rules, security headers, CSP, CSRF and XSS checks are hardening tasks, not a new story, so they add no points.
4. **Browser testing added.** Playwright tests now cover the main flows of every role and run in CI.
5. **Velocity.** 19 points were delivered this iteration against a plan of 13-15.
