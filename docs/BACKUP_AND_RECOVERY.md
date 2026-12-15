# Backup and Recovery — LeadFlow AI

**Last updated:** 2026-12-15

This document defines what backups exist, what they do **not** cover, how to export and restore the
PostgreSQL database, and the limits of rollback on the ₹0 free-tier stack.

---

## 1. What is and is not backed up

| Component | Backup on free tier | Notes |
|---|---|---|
| Neon Free PostgreSQL | **Manual only / limited** | Instant restore / PITR up to 6 hours, limited to 1 GB change history per project; **1 manual snapshot**; scheduled backups are **not** available on Free. No automated backup job is configured by this project. |
| Render Free web service | None | Ephemeral filesystem; no local files to back up. Code is recoverable from Git history; config from `render.yaml` and provider dashboard. |
| Cloudflare Pages | None needed | Static build is reproducible from the repository (`frontend/dist`). |
| Local development SQLite (`backend/data/leadflow.db`) | Not automatic | Disposable development state; never upload it to production automatically. |

**Do not claim an automated backup exists.** The application does not schedule database backups.
Only the provider's limited Neon Free PITR/manual snapshot and owner-run `pg_dump` exports exist.

---

## 2. Recovery objectives (honest)

| Metric | Achievable on ₹0 plan |
|---|---|
| RPO (max data loss) | Up to ~6 hours with Neon PITR within the 1 GB change-history window; potentially more if change history overflows or no snapshot/export was taken. **Not guaranteed** for a busy database. |
| RTO (time to restore) | Minutes to ~1 hour depending on database size and whether a dump is local; Neon branch/restore is fastest when PITR is available. |
| Retention | Neon Free PITR up to 6 hours; 1 manual snapshot held until replaced/deleted; plus whatever regular exports the owner stores privately. |

For stronger guarantees (longer PITR, scheduled backups, multiple snapshots) a paid plan is needed.
That is out of scope for the ₹0 constraint and requires explicit owner approval.

---

## 3. Backup procedure (`pg_dump`)

Use the **direct** Neon connection string (not the pooled one) when possible. Keep the URL in an
untracked env var or password prompt; do not put it in shell history on shared machines, logs, chat
or the repository.

### With local `pg_dump` (version matching or newer than the server)

```powershell
# Example env var for this shell only; never commit or paste the real URL anywhere.
$env:PGDUMP_URL = "postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require"
New-Item -ItemType Directory -Force -Path "$HOME\leadflow-backups" | Out-Null
pg_dump --format=custom --no-owner --no-privileges --file "$HOME\leadflow-backups\leadflow-$(Get-Date -Format yyyyMMdd-HHmm).dump" $env:PGDUMP_URL
```

### With Docker (no local PostgreSQL client required)

```powershell
docker run --rm -v "${HOME}/leadflow-backups:/backups" -e "PGPASSWORD=..." postgres:17-alpine `
  pg_dump -h HOST -U USER -d DBNAME --no-owner --no-privileges -Fc -f /backups/leadflow.dump
```

### Plain SQL export (smaller tooling compatibility, includes data as SQL text)

```powershell
pg_dump --format=plain --no-owner --no-privileges --file "$HOME\leadflow-backups\leadflow.sql" $env:PGDUMP_URL
```

A plain SQL dump contains all data (including password hashes and lead PII) in readable text; protect
it accordingly. Custom format (`-Fc`) is recommended for routine backups.

### Storage rules

- Store dumps **outside the repository**, in a private location with access control and encryption
  at rest (for example an encrypted local drive or a private encrypted cloud folder owned by you).
- **Never commit dumps, `.sql`, `.dump` or backup env files.** `.gitignore` excludes common database
  artifacts, but verify before every push.
- Keep more than one dated copy if the data matters; rotate old exports according to your retention
  policy.
- Encrypt or delete exported files securely when no longer needed.
- Before any schema change or data migration, take a fresh dump and verify it restores.

---

## 4. Restore procedure

### Restore to a **new** Neon branch or temporary database (recommended first)

Do not restore over the live database until the dump has been validated in a separate target.

```powershell
# Neon: create a branch from the dashboard or CLI, or create a temporary database on any PostgreSQL.
$env:TARGET_URL = "postgresql://USER:PASSWORD@HOST:5432/leadflow_restore?sslmode=require"
pg_restore --dbname $env:TARGET_URL --no-owner --no-privileges --exit-on-error "$HOME\leadflow-backups\leadflow.dump"
```

For a plain SQL dump use `psql --dbname $env:TARGET_URL --set ON_ERROR_STOP=1 --file leadflow.sql`.

Verify after restore:

```sql
SELECT version_num FROM alembic_version;
SELECT 'organizations', count(*) FROM organizations
UNION ALL SELECT 'users', count(*) FROM users
UNION ALL SELECT 'leads', count(*) FROM leads
UNION ALL SELECT 'lead_notes', count(*) FROM lead_notes
UNION ALL SELECT 'automation_runs', count(*) FROM automation_runs
UNION ALL SELECT 'notifications', count(*) FROM notifications;
```

Then run the application against the restored target with `alembic check` (expects
`No new upgrade operations detected`) and a read-only smoke test (`/health/ready`, login, list leads).

### Restore in place (disaster recovery)

1. Stop inbound traffic / put the API into maintenance (set Render service to suspended or scale to
   zero if available, or disable the scheduler trigger workflow).
2. Take a final dump if the source database is still reachable.
3. Restore into a fresh database and repoint `DATABASE_URL` to it, **or** drop/recreate the schema
   and restore. Prefer repointing to avoid destructive changes on the original database.
4. Run `alembic upgrade head` if the dump predates a migration, then verify counts and smoke tests.
5. Re-enable traffic and the scheduler trigger.

### Neon instant restore / manual snapshot

- Neon Free provides instant restore/PITR up to 6 hours within the 1 GB change-history limit and one
  manual snapshot. Use the Neon console to restore a branch to a timestamp/snapshot; inspect the
  restored branch before switching `DATABASE_URL` to it.
- Manual snapshots are replaced when you create a new one (only one on Free). Take a `pg_dump`
  export before relying on a snapshot.

---

## 5. Local verification drill (performed 2026-12-15)

The backup and restore commands were exercised against the local Docker PostgreSQL 17 container
using the data created by `tests/phase10_postgresql.py` in a throwaway database
`leadflow_phase10`:

1. `pg_dump -U leadflow -d leadflow_phase10 --no-owner --no-privileges -Fc` produced a 54.5 KB
   custom-format dump inside the container's `/tmp` (not in the repository).
2. Created a fresh database `leadflow_phase10_restore`.
3. `pg_restore -U leadflow -d leadflow_phase10_restore --no-owner --no-privileges --exit-on-error`
   completed without errors.
4. Row counts matched exactly:

| Table | Source | Restored |
|---|---|---|
| `organizations` | 2 | 2 |
| `users` | 2 | 2 |
| `leads` | 2 | 2 |
| `lead_notes` | 1 | 1 |
| `automation_runs` | 4 | 4 |
| `notifications` | 4 | 4 |
| `alembic_version` | `0003_phase8_ai_kinds` | `0003_phase8_ai_kinds` |

This verifies the tooling and procedure for PostgreSQL 17. **A restore drill against the actual Neon
project has not been performed** (no Neon account in this phase); repeat the export/restore check on
a Neon branch before storing real data.

---

## 6. Rollback limits

| Rollback type | Limit / risk |
|---|---|
| Frontend code | Redeploy a previous commit/build in Cloudflare Pages; static assets only, no data impact. |
| Backend code | Redeploy a previous commit in Render. If the old code expects an older schema, a database downgrade may be required — and downgrades can lose data. |
| Alembic downgrade | Three migrations include `downgrade()` implementations (drop Phase 8 enum values/constraints, partial index, tables). Running downgrade **destroys data** in affected columns/tables. Never downgrade production without a fresh verified backup and explicit approval. Prefer forward-fix or restore into a new database. |
| Database restore | Restoring a dump loses writes after the dump timestamp (RPO). Neon PITR can recover to a point within the retention window if change history has not exceeded 1 GB. |
| Provider settings | Render Blueprint ignores new `sync: false` env values on later Blueprint updates; set new secrets manually in the dashboard. |
| Data migration | No SQLite→PostgreSQL migration is implemented or executed. If requested later: take a SQLite backup and a Neon dump first, document the mapping, get explicit approval, run into a staging/temporary PostgreSQL database, verify counts before cutover. |

---

## 7. What the owner must do after provisioning

1. Confirm Neon Free plan (no payment method, no auto-upgrade) and note the Neon project/branch and
   retention limits.
2. Create a manual snapshot or run a `pg_dump` export once the production database has real data.
3. Schedule a personal reminder to run exports (for example before each release and on a regular
   cadence) because the app does **not** schedule backups on the free tier.
4. Run a restore drill into a Neon branch and record the date/result.
5. Store exports privately, encrypted at rest, outside the repository.
