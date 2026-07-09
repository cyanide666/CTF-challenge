# Intern Notes Hard

**Category:** Web  
**Difficulty:** Medium  
**Flag format:** `CRCTF{...}`

## Story

The intern note portal was patched after an obvious SQL injection bug. The admin password is random now, SQL errors are hidden, and the flag is no longer directly searchable.

However, the old report builder still has one dangerous feature: flexible sorting.

The HR promotion console accepts signed promotion tokens. Interns get valid intern tokens, but only admin-role tokens reveal the flag.

## Player-facing description

> Intern Notes got a security update. The search page no longer shows SQL errors, and admin login is impossible.
>
> But the old report builder was designed for “flexible sorting.” Can you turn an intern token into an admin promotion?
>
> Demo login: `guest` / `guest`

## Run locally

```bash
docker compose up --build
```

Open:

```text
http://127.0.0.1:5001
```

## Change the flag

Edit `docker-compose.yml`:

```yaml
environment:
  - FLAG=CRCTF{your_custom_flag_here}
```

Then rebuild:

```bash
docker compose down
docker compose up --build
```

## Deployment notes

Do not give players the source code if you want it to stay medium difficulty. The intended path is black-box testing.
