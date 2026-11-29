# 🎄 Secret Santa
A lightweight, self-hosted Christmas gift draw. Flask, SQLite and Docker Compose; no external accounts or database required.

## Quick start
```sh
cp .env.example .env
```
Edit `.env` and set a unique admin password (12+ characters) and random secret (`openssl rand -hex 32`). Then:
```sh
docker compose up -d --build
```
Use an HTTPS reverse proxy pointing to port 8088. For local testing only, set `SECURE_COOKIE=0` in `.env` and visit http://localhost:8088. The default binding is loopback; for a proxy on another host/container, configure a private reachable binding or network and firewall the backend. Use HTTPS for real use and proxy login rate limiting.

Log in as `admin` using the configured password. The roster starts empty. When adding each participant, enter their name and password (8–128 characters). The field starts with `christmas` for convenience; replace it with a unique password for each person before sharing the site. Passwords are hashed in the database and cannot be retrieved through the admin interface. Use Set password to replace a forgotten password without resetting the draw. Shared passwords allow impersonation.

## Features
- Christmas spinner with all names visible throughout the draw.
- One private recipient per participant, no self-draws or duplicate recipients.
- Assignments saved in SQLite; returning participants immediately see only their own recipient, with no spin or reset controls. Repeat draw requests are rejected by the server. A participant who has not drawn yet can still spin.
- Admin can add/remove participants, set passwords and reset with password confirmation.
- Roster locked after the first draw to preserve assignments; resetting unlocks it.
- Admin interface shows aggregate progress, not pairings. Server operators can access the database.

## Data and maintenance
The named `santa_data` volume survives restarts and rebuilds. Back it up privately. `docker compose down -v` deletes it. Upgrading an existing installation preserves its roster; a new volume starts empty. Never commit `.env` or database files. Admin credentials are configured through environment variables; restart after changing them. This app is intended for small trusted groups.
