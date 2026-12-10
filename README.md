# CivicConnect – Smart Civic Complaint Portal System

A student/demo project for Bengaluru civic complaints. It uses **Flask (Python), SQLite, HTML, CSS and JavaScript**.

> This is an independent prototype. It is **not** an official BBMP, BESCOM, BWSSB, BMTC, BMRCL or police portal and has no government-system integration.

## Features
- Citizen registration/login and complaint submission.
- Department-specific accounts for BBMP, BESCOM, BWSSB, BMTC, BMRCL, Bengaluru Traffic Police and Bengaluru Police.
- Department users see only complaints assigned to their own department.
- Admin can view all complaints; citizens see only their own submissions.
- Complaint tracking ID and public status lookup.
- Department/admin status updates and remarks history.
- Optional photo attachment and browser GPS location helper.
- Server-side respectful-language filter for complaint title/description and staff remarks.
- Responsive layout and light/dark theme toggle.

## Run in VS Code
1. Install Python 3.10 or newer.
2. Extract this ZIP and open the `civicconnect` folder in VS Code.
3. Open Terminal in VS Code and run:

   ```bash
   python -m venv .venv
   ```

4. Activate the environment:
   - Windows PowerShell: `.venv\\Scripts\\Activate.ps1`
   - macOS/Linux: `source .venv/bin/activate`
5. Install packages:

   ```bash
   pip install -r requirements.txt
   ```
6. Start the app:

   ```bash
   python app.py
   ```
7. Open `http://127.0.0.1:5000` in your browser.

The SQLite database and upload folder are created automatically on first run.

## Demo login accounts

All demo accounts use the passwords below. Change them before any deployment.

| Role | Email | Password |
|---|---|---|
| Admin | `admin@civic.local` | `Admin@123` |
| Citizen | `citizen@example.com` | `Citizen@123` |
| BBMP | `bbmp@civic.local` | `Dept@123` |
| BESCOM | `bescom@civic.local` | `Dept@123` |
| BWSSB | `bwssb@civic.local` | `Dept@123` |
| BMTC | `bmtc@civic.local` | `Dept@123` |
| BMRCL | `bmrcl@civic.local` | `Dept@123` |
| Bengaluru Traffic Police | `bengaluru.traffic.police@civic.local` | `Dept@123` |
| Bengaluru Police | `bengaluru.police@civic.local` | `Dept@123` |

Department users are seeded as demo accounts on the first database initialization. To reset demo data, stop the app and delete `suggestions.db`, then restart it. This deletes all locally stored accounts and complaints.

## Language filter note
The current filter is a basic English word-list prototype using whole-word matching. It is not AI moderation, may not understand context, spelling variations or other languages, and may flag or miss content. Extend and test the list for your project requirements. The validation runs on the Flask server, so it is not bypassed by disabling browser JavaScript.

## Before real deployment
- Replace `SECRET_KEY` with a long random secret in an environment variable.
- Remove demo accounts and implement secure account provisioning/password reset.
- Use HTTPS, production hosting, CSRF protection, stronger upload validation and malware scanning.
- Add audit logging, backups, privacy notices and a formal complaint-retention policy.
- Verify department workflows and obtain permission before representing any real public authority.
