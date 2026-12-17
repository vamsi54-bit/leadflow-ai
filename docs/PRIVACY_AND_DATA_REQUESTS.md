# Privacy notice and data-subject request runbook

**Status:** Draft for internal review
**Last updated:** 2026-12-16
**Scope:** LeadFlow AI v1 production deployments (Render + Neon + Cloudflare Workers)

This document describes what personal data LeadFlow AI holds, how long it is kept,
and how a data-subject access, export or deletion request is handled in v1. There
is no automated export/deletion endpoint in v1; requests are handled manually by
the workspace owner following the steps below.

---

## 1. What personal data is stored

LeadFlow AI stores personal data for coaching institutes and enquiry-driven
businesses. All data belongs to a workspace (`organization`) and is isolated by
that workspace; one workspace's users and leads cannot see another workspace's
rows.

| Table | Personal data held | Purpose |
|---|---|---|
| `organizations` | name, display name, timezone | Workspace identity |
| `users` | name, email | Staff account credentials and contact |
| `user_sessions` | token hash, IP hash, user agent | Session security and fraud detection |
| `password_reset_tokens` | token hash | Password reset delivery |
| `leads` | name, email, phone, course interest, message, source | Enquiry intake and pipeline |
| `lead_notes` | note body, author | Staff notes about a lead |
| `follow_ups` | notes, assignee, due date | Follow-up scheduling |
| `activities` | summary, metadata, actor label | Audit trail of who changed what |
| `automations` | name, config (template text only) | Workflow configuration |
| `automation_runs` | run state, skip reason | Automation history |
| `notifications` | recipient, subject, body preview, status | Delivery log for emails |
| `ai_suggestions` | input hash, content | AI-generated lead insights (opt-in) |
| `email_suppressions` | email address, reason | Prevents re-sending to opted-out addresses |
| `idempotency_keys` | key, request hash, stored response | Retry-safe writes |
| `rate_limit_events` | bucket key (hashed), timestamp | Abuse prevention |

IP addresses are **never stored in plain text**. Rate-limit buckets use a SHA-256
hash of the IP address, and user sessions store only an IP hash. The public
enquiry form resolves the workspace from an unguessable form key and returns no
internal identifiers in its response.

---

## 2. Retention schedule

The scheduler runs a purge job on every tick. `DATA_RETENTION_ENABLED=false` is
an explicit forensic hold that disables the whole job; individual windows are
configurable through environment variables.

| Data | Default retention | How it is removed |
|---|---|---|
| Soft-deleted leads | 30 days after `deleted_at` | Permanently deleted by `purge_expired_records` |
| Sessions | 30 days after expiry or revocation | Permanently deleted |
| Password reset tokens | 7 days after expiry or use | Permanently deleted |
| Activities | 24 months | Permanently deleted |
| Notifications | 12 months | Permanently deleted |
| Automation runs | 12 months (completed/skipped/failed only) | Permanently deleted |
| AI suggestions | 12 months, or when the lead is purged | Permanently deleted |
| Idempotency records | As soon as `expires_at` passes (default 24 h) | Permanently deleted |
| Rate-limit events | 24 hours | Permanently deleted |
| Email suppressions | Indefinite | Removed only by an owner request (see §4) |

Retention is set-based and idempotent: re-running the purge deletes only rows
past their window and is safe to interrupt.

---

## 3. Data-subject access request (DSAR / export)

A data subject may ask what personal data LeadFlow AI holds about them. In v1
there is no self-service export endpoint; the workspace owner handles the
request manually.

### Steps

1. **Verify the requester.** Confirm the requester's identity through a channel
   outside the application (for example, a call back to the number on file or a
   reply to the email address in the account). Do not disclose data until
   identity is verified.

2. **Identify the workspace.** Determine which workspace the data subject
   belongs to (by email address or lead email/phone). Tenant isolation means
   only that workspace's rows are relevant.

3. **Export the data.** Using a database client or SQL against the production
   Neon database, select the rows belonging to that data subject:

   ```sql
   -- user account
   SELECT id, name, email, created_at, last_login_at
   FROM users WHERE email = 'subject@example.com';

   -- leads owned by or about the subject
   SELECT id, name, email, phone, course_interest, message, source, status, created_at
   FROM leads WHERE email = 'subject@example.com' OR phone = '+1234567890';

   -- related rows
   SELECT * FROM lead_notes WHERE lead_id = <lead id>;
   SELECT * FROM activities WHERE lead_id = <lead id>;
   SELECT * FROM notifications WHERE recipient = 'subject@example.com';
   SELECT * FROM email_suppressions WHERE email = 'subject@example.com';
   ```

   Return the results in a portable format (CSV or JSON). Do not include token
   hashes, password hashes or rate-limit bucket keys; those are security
   material, not personal data.

4. **Record the request.** Log the date, requester, data subject and scope of
   the disclosure in a secure internal record for compliance purposes.

5. **Respond within the applicable legal timeframe** (for example 30 days under
   GDPR or CCPA, depending on jurisdiction).

---

## 4. Deletion request ("right to be forgotten")

A data subject may ask for their personal data to be erased. In v1 deletion is
manual and permanent; there is no soft-delete for user accounts.

### Steps

1. **Verify the requester** as in §3.

2. **Assess legal retention obligations.** Some records (for example invoices,
   tax-related notes or records needed for an active dispute) may need to be
   retained. If retention is required, tell the data subject why and which
   records are kept.

3. **Delete the subject's rows.** From the production database, delete rows
   belonging to the data subject. Deleting a lead cascades to its notes,
   follow-ups, activities, automation runs, notifications and AI suggestions
   through foreign-key cascade rules. User sessions and password-reset tokens
   cascade from the user row.

   Example order (adjust IDs to the actual workspace):

   ```sql
   DELETE FROM lead_notes WHERE lead_id IN (SELECT id FROM leads WHERE email = 'subject@example.com');
   DELETE FROM follows_ups WHERE lead_id IN (SELECT id FROM leads WHERE email = 'subject@example.com');
   DELETE FROM leads WHERE email = 'subject@example.com';
   DELETE FROM users WHERE email = 'subject@example.com';
   DELETE FROM email_suppressions WHERE email = 'subject@example.com';
   DELETE FROM notifications WHERE recipient = 'subject@example.com';
   ```

4. **Confirm completion.** Reply to the data subject listing what was deleted
   and what (if anything) was retained and why.

5. **Record the request.** Keep an internal log of the deletion for compliance.

### Email suppression removal

An address on the suppression list will not receive automated email. To remove
a suppression (for example if an address was added in error), delete the row
from `email_suppressions`. Re-add it only if the recipient asks to stop
receiving email or the address hard-bounces again.

---

## 5. What cannot be deleted in v1

- Aggregate dashboard and analytics values are computed live from rows, so once
  the underlying rows are gone the aggregates disappear too.
- Server logs contain correlation IDs and redacted URLs only; they do not
  contain personal message bodies or tokens. Logs are rotated by the hosting
  platform (Render/Cloudflare) and are not under application control.
- Backup snapshots taken before the deletion retain the data until the backup
  expires (Neon Free: PITR up to 6 hours, 1 manual snapshot; no scheduled
  backups). A deletion performed today could still be recoverable from a recent
  snapshot. If same-day erasure is required, take a fresh snapshot after
  deletion and destroy older snapshots where permitted.

---

## 6. Contact

Data-subject requests should be directed to the workspace owner who controls
the Render/Neon account. The application vendor does not hold production data
and cannot process requests on the workspace's behalf.
