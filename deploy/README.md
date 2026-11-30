# Deploying the backend

```bash
cp .env.example .env      # then edit every value
docker compose up -d --build
curl http://127.0.0.1:8000/health
```

Put nginx or Caddy in front for TLS (`nginx-opentally.conf` is a starting
point). The API binds to `127.0.0.1` on purpose — do not expose uvicorn directly.

Bare metal: `opentally-backend.service` + the steps in `../docs/DEPLOYMENT.md`.

Back up before every upgrade:

```bash
docker compose exec db pg_dump -U opentally opentally > backup-$(date +%F).dump
```
