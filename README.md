# Betting Assistant

A Windows desktop record-keeping application built with Python's Tkinter GUI and SQLite.

## Run

Install the Windows setup package, or run the development source after activation:

```powershell
.\.venv\Scripts\python.exe app.py
```

Installed builds store the database under `%LOCALAPPDATA%\Bet-Assist`. When a packaged build finds an older database beside the executable, it copies it to the new location without deleting the original.

## Windows installer and EXE

Install the Python dependencies and Inno Setup 6, then build:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\build_windows.ps1
```

Give users only `installer-output\Bet-Assist-Setup.exe`. It contains the app and a temporary activation helper; users do not need to run the separate build outputs in `dist`. The installer asks for the Admin password and either the Demo or License password. Activation starts when installation completes. The app shows the remaining days and blocks use after expiry without deleting application data.

Demo activation lasts 72 hours; License activation lasts 365 days. Activation is one-time per PC: reinstalling with the same plan preserves the original timer, and changing plans during an active activation is blocked. After a Demo expires, the app offers a one-time upgrade using the License password; the 365-day License period starts when the upgrade is accepted. An expired License cannot be renewed. The fixed passwords are shared across installations. Their salted PBKDF2 verifiers, rather than plaintext passwords, are stored in the program, but an offline EXE can still be modified or bypassed; this is not suitable for strong access control. Offline activation also cannot fully prevent Windows clock rollback.

## Main screens

- **Matches** — create matches and enter two or more comma-separated team names (up to 12); view history, delete multiple matches, and inspect change logs.
- **Users & references** — search a full-width user table; add or edit contact information, commission references, limits, patti rates, and permission flags in the user form, and inspect change logs. **Entry → State/Ref** manages reusable State/Ref choices; values typed on a user record are added to that list, while deleting or clearing choices leaves saved user records unchanged.
- **Entry panel** — save and edit match, session, or meter entries; view one book at a time; save Mundi, Mundi Rate, Cutting/Dibba Book, and per-book F8 settings; add/select named sessions; prepare Runs, Fancy, and Meter entries; toggle K/L or Back/Lay with `+/-`; and view/print transactions and logs.
- **Results** — open Declaration with F5, double-click a match to choose its winner, or select a declared match and choose Undeclare. F6 opens Connect Report; Shift+F6 opens Connect Report Cup with a user filter.
- **Settling** — Settling Transaction and Settling Report open without a second password. Settlement records support NAAM/JAMA entries, manual balances, opening balances, CH, codes, third-party names, Monday Final tagging, last-week filtering, and tallied status.
- **Settings** — Commission Report shows configured rates only; License Status and Dashboard remain available here.
- **Reports** — Individual Report filters a user's Match entries by match and date. Session Individual Report filters session entries by user, match, and named session, with a 1–25 run breakdown and selectable entry details. User Account filters users by match and State/Ref, shows manually recorded CH, and leaves A/B uncalculated. Each report supports printing and CSV export. Connect Report remains available from the Result menu and F6.
- **Tools** — Refresh (F1), Add (F12), Blank Data, and Import Old Data require a separate Tools password, created and confirmed the first time one of these actions is used; its salted PBKDF2 verifier remains when application data is blanked. Blank Data first saves a SQLite backup. Import Old Data merges a compatible Betting Assistant SQLite database and prevents importing the same source twice. Import Match reads a match CSV exported by Bet-Assist, requires its users to exist already, and refuses duplicate match codes. Unregister explains that this build has no separate registration record and makes no changes.

The reference screenshots do not define settlement, commission, or team-liability formulas. The entry panel shows recorded Match amounts summed by the first two teams and user, with manually entered CH kept separate; session and meter amounts remain included in the gross amount and CH totals but not in team totals. These are stake totals, not profit/loss calculations. Avg K/L, X/Z, commission, patti settlement, and final combined totals remain uncalculated. Settlement balances are manually entered, and reports show NAAM/JAMA totals separately without combining them. Session run summaries include exact run values from 1 through 25.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest
```
