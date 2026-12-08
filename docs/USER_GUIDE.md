# CareSight User Guide

CareSight helps ward staff record vital signs, see the NEWS2 early warning score straight away, and make sure a deteriorating patient is escalated and answered. **It is an educational simulation. Use synthetic patients only; it is not for clinical use.**

- Online demo: https://caresight-0bvp.onrender.com (the first visit after a quiet period takes about a minute to wake up; the demo data resets when the server restarts)
- Running it on your own computer: see [Running the system](../README.md#running-the-system) in the README.

## Who can do what

| | Nurse | Doctor |
| :--- | :---: | :---: |
| Ward list, add and edit patients | ✓ (own ward) | ✓ (all wards) |
| Record observations and see the score breakdown | ✓ (own ward) | ✓ (all wards) |
| Score trend chart | ✓ | ✓ |
| Escalation inbox, respond to an escalation | ✓ (own ward) | ✓ (all wards) |
| Download the escalation summary (CSV) | ✓ (own ward) | ✓ (all wards) |
| Ask for a password reset (sign-in page) | ✓ | ✓ |
| Administration: staff accounts, password resets, wards, failed sign-ins, audit log | | ✓ |

A nurse account is assigned to one ward when it is created and only sees that ward. Demo accounts: `nurse` and `doctor`, both with password `password123`. The demo nurse has no ward, so it sees every ward.

## 1. Sign in and out

1. Enter your username and password and choose **Sign In**.
2. Your role (and ward, for a nurse) is shown at the top. The buttons under it switch between screens.
3. Choose **Sign Out** when you leave the computer. Sessions also end after 8 hours, and refreshing the page asks you to sign in again.

After 5 wrong passwords in 15 minutes the username is locked for 15 minutes. Ask a doctor to unlock it sooner (see section 7).

**Forgot your password?** Choose **Forgot password** on the sign-in page, enter your username and choose **Request Password Reset**. A doctor sees the request and gives you a new temporary password in person (see section 6). The message is the same whether or not the username exists.

## 2. Ward list and patients

The **Ward List** shows each patient's bed, latest NEWS2 score and risk level, when the next observation is due, and how many escalations are open. A patient whose observation is overdue is marked **OVERDUE**.

Use **Search patients** to find a patient by name or ID. Search works within the selected ward, or across the wards available to your account when **All wards** is selected.

- **Filter by ward** to see one ward.
- **Add patient**: enter a synthetic patient ID, name and bed, choose a ward from the dropdown, then select **Add Patient**. If the dropdown is empty, a doctor can create a ward in **Administration**. Two patients cannot share an ID, or a bed on the same ward.
- **Edit**: correct a name or bed, or select a different ward. If the patient moves ward, their open escalations move with them.
- **Trend**: shows the patient's NEWS2 scores over time, coloured by risk.

## 3. Record an observation

1. Choose **Observe** on the patient's row (or open **Record Observation** and pick the patient).
2. Enter all seven values: respiratory rate, SpO2, supplemental oxygen, systolic blood pressure, pulse, consciousness (ACVPU) and temperature.
3. Choose **Save & Score**.

If a value is missing or impossible, the field is highlighted with a message and **nothing is saved**. Otherwise you see the score breakdown: each value, its sub-score, the total, the risk level, the recommended response and when the next observation is due. Any parameter scoring 3 is highlighted.

## 4. Escalations

An escalation is raised automatically when the total score is 5 or more, or any single parameter scores 3. It is routed by risk:

| Risk | Routed to | Urgency |
| :--- | :--- | :--- |
| High (7+) | Critical care outreach team | Emergency |
| Medium (5-6) | Ward doctor or acute care team | Urgent |
| Low-medium (a single 3) | Ward doctor | Urgent |

Open **Escalations** to see them, highest risk first and then oldest first. Use **Status** to switch between Open, Acknowledged and All.

**To respond:** choose **Respond**, write what you did (for example "Reviewed at bedside, outreach called") and choose **Confirm & Acknowledge**. The note, your username and the time are saved. An escalation can only be acknowledged once; if someone else got there first you will be told.

## 5. Download the escalation summary (CSV)

On **Escalations**, choose the status you want and then **Download CSV**. The file opens in Excel, Google Sheets or LibreOffice and lists each escalation with the patient, ward and bed, score, risk, routing, who recorded and acknowledged it, and the response note. A nurse's file only contains their ward. Every download is recorded in the audit log.

## 6. Staff accounts and wards (Doctor)

Open **Administration**.

- **Create ward**: type a name and choose **Create Ward**.
- **Create staff account**: enter a username, full name, initial password and role. Nurses must be given a ward. Passwords need 12-128 characters, must not contain the username and must not be a common password. Give the new user their password in person.
- **Reset password**: accounts that asked for a reset are marked **Reset requested** in the staff list. Choose **Reset password** on the row, enter a new temporary password and choose **Set New Password**. The person is signed out everywhere and any sign-in lockout is cleared. Give them the password in person. The demo accounts cannot be reset.

## 7. Failed sign-ins and the audit log (Doctor)

**Failed sign-ins (last 24 hours)** shows one row per username, however many attempts there were: the number of attempts, the last attempt, how many network addresses they came from, and whether the username is locked now.

- **View attempts** fills in the audit log filters to show only that username's failed sign-ins.
- **Unlock** clears a lockout early, for example after you have checked with the member of staff. The unlock is recorded.
- A name marked "(no such account)" is someone guessing usernames.

The **Audit log** lists every sign-in, sign-out, failed sign-in, lockout, password reset request and reset, patient change, observation, escalation, acknowledgement, export, unlock, new staff account and new ward, newest first, 25 per page.

- Filter by **Audit action** (or **Failed sign-ins only**), **Audit user** and a **From** / **To** date, then **Apply filters**. **Clear filters** shows everything again.
- Use **Previous page** and **Next page** to move through the results.
- Entries older than 90 days are removed automatically.

## Troubleshooting

| Message | What to do |
| :--- | :--- |
| "Invalid username or password" | Check the username and caps lock. |
| "Too many sign-in attempts" | Wait for the time shown, or ask a doctor to unlock the username. |
| Forgotten password | Use **Forgot password** on the sign-in page, then see a doctor for a temporary password. |
| "Too many requests" after asking for a reset | The request was already sent; wait about 15 minutes before asking again. |
| "Your session has ended" | Sign in again. Unsaved form entries are lost. |
| "This patient is not on ... your assigned ward" | The patient is on another ward. Ask a doctor, or a nurse on that ward. |
| The online demo is slow to open | The free server was asleep; wait about a minute. |
