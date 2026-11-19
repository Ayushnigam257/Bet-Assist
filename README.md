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

Demo activation lasts 72 hours; License activation lasts 365 days. Activation is one-time per PC: reinstalling with the same plan preserves the original timer, changing plans is blocked, and an expired activation cannot be renewed. The fixed passwords are shared across installations. Their salted PBKDF2 verifiers, rather than plaintext passwords, are stored in the program, but an offline EXE can still be modified or bypassed; this is not suitable for strong access control. Offline activation also cannot fully prevent Windows clock rollback.

## Main screens

- **Matches** — create matches and enter two or more comma-separated team names (up to 12); view history, delete multiple matches, and inspect change logs.
- **Users & references** — search a full-width user table; add or edit contact information, commission references, limits, patti rates, and permission flags in the user form, and inspect change logs. **Entry → State/Ref** manages reusable State/Ref choices; values typed on a user record are added to that list, while deleting or clearing choices leaves saved user records unchanged.
- **Entry panel** — save and edit match, session, or meter entries; view one book at a time; save Mundi, Mundi Rate, Cutting/Dibba Book, and per-book F8 settings; add/select named sessions; prepare Runs, Fancy, and Meter entries; toggle K/L or Back/Lay with `+/-`; and view/print transactions and logs.
- **Results** — open Declaration with F5, double-click a match to choose its winner, or select a declared match and choose Undeclare. F6 opens Connect Report; Shift+F6 opens Connect Report Cup with a user filter.
- **Settling** — Settling Transaction, Settling Report, and Commission Report open without a second password. Settlement records support NAAM/JAMA entries, manual balances, opening balances, CH, codes, third-party names, Monday Final tagging, last-week filtering, and tallied status. Commission Report shows configured rates only.
- **Reports** — Individual Report filters a user's Match entries by match and date. Session Individual Report filters session entries by user, match, and named session, with a 1–25 run breakdown and selectable entry details. User Account filters users by match and State/Ref, shows manually recorded CH, and leaves A/B uncalculated. Each report supports printing and CSV export. Connect Report remains available from the Result menu and F6.
- **Tools** — Refresh (F1) reloads the current screen; Add (F12) opens the Match/User/Entry chooser. Blank Data first saves a SQLite backup, then clears application records while retaining activation. Import Old Data merges a compatible Betting Assistant SQLite database and prevents importing the same source twice. Export Match saves the selected match and its entries as CSV. Unregister explains that this build has no separate registration record and makes no changes.

The reference screenshots do not define settlement, commission, or team-liability formulas. Settlement balances are therefore manually entered; reports show NAAM/JAMA totals separately and leave combined totals uncalculated. Reports and the entry panel show recorded gross amounts and manually entered CH; X/Z, team totals, Avg K/L, commission, patti settlement, and final combined totals are explicitly left uncalculated. Session run summaries include exact run values from 1 through 25.

## Test

```powershell
.\.venv\Scripts\python.exe -m unittest
```
