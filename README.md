# Tantangan Bebras

Platform latihan & kompetisi **Computational Thinking** (Siaga/Penggalang/Penegak): satu service Flask + SPA Vue 3, satu database, satu container di belakang Caddy.
Status: **open alpha** — skema dan kontrak API masih bisa berubah.

## Peran

| Peran | Akses |
|---|---|
| **Admin** | Soal, event, siswa, sekolah, brand, backup, akses insights |
| **Guru** | Siswa di sekolahnya; insights sekolahnya bila diberi role `Insights` |
| **Siswa** | Latihan, event, dan hasil |

## Fitur

- Bank soal PG/esai, topik, autosave, hapus lunak.
- Latihan acak 10 soal + timer 30 menit; penilaian otomatis.
- Event terjadwal dengan salinan soal per attempt dan rekap peserta.
- Onboarding permanen: siswa menunggu aktifasi, guru langsung `Teacher`.
- Impor siswa XLSX; kota mengikuti sekolah; pencarian & filter.
- Dasbor dan insights (beban kognitif, distraktor, kedalaman gulir).
- White-label + SEO, EN/ID, wizard setup, backup, audit log, API key.

## Arsitektur

`api → dto → services → repositories → models → presenters`.
Commit hanya di service; camelCase; error `{"message": "<snake_case_key>"}`.
Detail: [AGENTS.md](AGENTS.md) · [framework/README.md](framework/README.md).

## Mulai cepat

```bash
uv sync
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # SECRET_KEY
FORCE_HTTPS=false uv run python -m app.run                # :8000
```

Setup: buka `/setup` dari loopback (`ssh -L 8000:localhost:8000 server`); wizard mengisi `DATABASE_URL`, migrasi, admin, brand, dan bahasa.

## Deploy

`cd frontend && yarn install && yarn build` → `app/static/frontend/`.
`docker compose -f deploy/docker-compose.yml up --build` (dari root repo).
Caddy: `deploy/Caddyfile` · cPanel: [`docs/deploy-cpanel.md`](docs/deploy-cpanel.md).
Test: `uv run pytest` · `uv run ruff check .` · `cd frontend && yarn typecheck`.

## Lisensi

MIT © 2026 Apriliansyah Idris.
