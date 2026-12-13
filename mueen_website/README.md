# Mu'een Study & Group Project Platform

Mu'een is a Flask application for organizing courses and group projects. It uses SQLite, so the database is created locally on first run; no separate database server or credentials are required.

## Features
- Account registration with hashed passwords and login
- Session-protected dashboard and workspace access
- Course and group-project workspaces
- Task assignment, status tracking, and in-app notifications
- Study resource links and exam schedules
- Administrator dashboard and account summaries

## Run on Windows
1. Install Python 3.10 or newer.
2. Open PowerShell in the `mueen_website` folder.
3. Create and activate a virtual environment:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
4. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
5. Start the website:
   ```powershell
   python app.py
   ```
6. Open <http://127.0.0.1:5000> and create an account.

The database is stored at `instance/mueen.sqlite3`. Its tables and indexes are initialized from `schema.sql` automatically. Set `DB_PATH` to use a different database file and set `SECRET_KEY` to a long random value when deploying.

## Administrator account
Register normally, then promote that account from PowerShell in the project folder:

```powershell
python -c "import sqlite3; c=sqlite3.connect('instance/mueen.sqlite3'); c.execute('UPDATE users SET role=? WHERE email=?', ('Administrator', 'your-email@example.com')); c.commit(); c.close()"
```

Resources currently support external links, not file uploads. Production deployment still requires HTTPS, a managed secret key, and a production WSGI server.
