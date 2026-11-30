# Deployment

## Docker (recommended)

```bash
cd deploy
cp .env.example .env
# edit JWT_SECRET, SETUP_KEY, ADMIN_PASSWORD, POSTGRES_PASSWORD
docker compose up -d
docker compose logs -f backend
```

`docker-compose.yml` runs Postgres 16 plus the API on port 8000. Put nginx or
Caddy in front for TLS:

```
server {
    listen 443 ssl http2;
    server_name tally.example.com;
    ssl_certificate     /etc/letsencrypt/live/tally.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/tally.example.com/privkey.pem;

    client_max_body_size 25m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
}
```

## Bare metal (systemd)

```bash
sudo useradd -r -s /bin/false opentally
sudo mkdir -p /opt/opentally && sudo chown opentally: /opt/opentally
# copy the repo to /opt/opentally, then:
sudo -u opentally python3 -m venv /opt/opentally/.venv
sudo -u opentally /opt/opentally/.venv/bin/pip install -r /opt/opentally/backend/requirements.txt
sudo cp /opt/opentally/deploy/opentally-backend.service /etc/systemd/system/
sudo systemctl enable --now opentally-backend
```

## Database

SQLite is fine for one company and a handful of users. Move to Postgres before
you add a sales team:

```
OPENTALLY_DATABASE_URL=postgresql+psycopg2://opentally:secret@localhost:5432/opentally
```

Install `psycopg2-binary` in the backend virtualenv. Tables are created on first
start; there is no migration history yet, so take a dump before upgrading.

## Backups

```bash
# Postgres
pg_dump -Fc opentally > opentally-$(date +%F).dump
# SQLite
sqlite3 opentally.db ".backup 'opentally-$(date +%F).db'"
```

Encrypt before it leaves the machine. Restore into a staging database and run
`GET /api/v1/dashboard` against it — that exercises every table.

## Upgrading

1. Back up the database.
2. Pull the new code, `pip install -r backend/requirements.txt`.
3. Restart the service.
4. Restart the connector on the Windows PC and run `sync --full` if the release
   notes mention new fields or entities.

## Monitoring

* `GET /health` — liveness.
* `GET /connector/cursors` (with a company token) — last sync per entity.
* `GET /api/v1/admin/stats` — row counts and pending outbox; a growing
  `outbox_pending` means the connector is not running.
* Connector log: `%APPDATA%\OpenTally\connector.log` (rotated, 3 files × 2 MB).
