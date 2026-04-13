# Fix summary

**Source audit:** Delivery Acceptance & Project Architecture Audit (static), 2026-04-14.  
**This document:** Maps each listed issue to **current** code status after remediation.  
**Verification:** Static review of `repo/` and `docs/`; runtime not executed here.

---

## Summary table

| # | Audit issue | Status | Primary evidence |
|---|-------------|--------|------------------|
| H1 | Unauthenticated `POST /organizations` | **Fixed** | `repo/app/api/v1/organizations.py` — `Depends(get_current_user)`, tenant bootstrap, `OrganizationCreateResult` + JWT |
| H2 | Export domain only `audit_logs` | **Partial** | `repo/app/services/exporter.py` — adds `users`, `workflow_instances`; no first-class appointment/patient/doctor tables |
| H3 | README vs models (ID/contact encryption claims) | **Fixed** | `repo/README.md` — “username and email at rest” |
| M1 | Lockout not “5 consecutive” (was rolling 10‑min count) | **Fixed** | `repo/app/api/v1/auth.py` — `failed_login_attempts` streak, reset on success |
| M2 | Canonical roles without default permissions in seed | **Fixed** | `repo/app/services/org_tenancy.py` + `repo/app/database/seed.py` |
| M3 | Attachment dedup reused blob across tenants | **Fixed** | `repo/app/api/v1/attachments.py` — dedup scoped by `organization_id` + `file_hash` |
| M4 | `docs/api-spec.md` incomplete (e.g. ops, org contract) | **Fixed** | `docs/api-spec.md` — Ops, authenticated org create, export `entity_type` list |
| M5 | `docker-compose` vs `docker compose` in `run_tests.sh` | **Fixed** | `repo/run_tests.sh` — `docker compose` |
| L1 | Password validator dead / misleading branch | **Fixed** | `repo/app/schemas/user.py` — `validate_strong_password` simplified |
| L2 | `passlib` listed but `bcrypt` used directly | **Fixed** | `repo/requirements.txt` — `bcrypt==4.1.2`, no `passlib` |

---

## Issue notes (concise)

### H1 — Organization creation

- **Before:** Open `POST /organizations` without auth.  
- **After:** Authenticated creator; new org gets baseline permissions and canonical roles; caller becomes administrator in new tenant; response includes fresh `access_token`.  
- **Files:** `organizations.py`, `schemas/organization.py` (`OrganizationCreateResult`), `models.py` (`Organization.created_by_id`).

### H2 — Exports

- **Before:** Only `audit_logs` in `EXPORT_ENTITY_POLICIES`.  
- **After:** `audit_logs`, `users`, `workflow_instances` with tenant-scoped queries, CSV writing, redaction/`mask_email` in `_cell_value`.  
- **Gap vs original prompt:** Dedicated exports for appointments/patients/doctors/expenses as tables are still out of scope unless modeled or carried only in `workflow_instances.payload`.

### H3 — Documentation / sensitive fields

- **Before:** README implied encrypted national ID / generic contact beyond what `User` stores.  
- **After:** README aligned to encrypted **username** and **email**.

### M1 — Login lockout

- **Before:** Count of `FailedLoginAttempt` rows in a 10‑minute window (not strictly consecutive).  
- **After:** Consecutive counter on `User`, lock at `MAX_LOGIN_ATTEMPTS`, clear on successful login.  
- **Optional product nuance:** If the business still requires **both** “consecutive” **and** a **rolling 10‑minute** window, that combination is not encoded; only consecutive-with-reset-on-success.

### M2 — Role permission defaults

- **Before:** Seed attached full permission set only to `administrator`.  
- **After:** `ensure_baseline_permissions`, `ensure_canonical_roles_for_org`, `ROLE_PERMISSION_NAMES` for reviewer / general_user / auditor.

### M3 — Attachment deduplication

- **Before:** Global `file_hash` match could reuse another org’s `storage_path`.  
- **After:** Duplicate detection includes `Attachment.organization_id == current_user.organization_id`.

### M4 — API spec

- **Before:** Missing ops and org-create auth contract.  
- **After:** Documented under Organizations, Ops, and Exports supported types.

### M5 — Test script CLI

- **Before:** `docker-compose` in `run_tests.sh`.  
- **After:** `docker compose` aligned with README.

### L1 / L2 — Hygiene

- Password validation cleaned; dependencies match `app/core/security.py` (`bcrypt`).

---

## Follow-ups (not reopened audit items)

1. **Multi-org users:** `create_organization` deletes all `UserRole` rows for the creator; reassess if users can belong to multiple orgs later.  
2. **`FailedLoginAttempt` table:** Still present in models; login lockout path uses `User.failed_login_attempts`. Consider archival migration or reuse if time-window lockout returns.  
3. **Test depth:** Static audit still applies — many API tests use overrides/noop DB; integration coverage is a separate improvement.

---

## Verdict (one line)

**High-severity delivery-audit items are addressed in code** (auth on org create, spec/README alignment, RBAC defaults, tenant-scoped dedup, lockout semantics, tooling); **export breadth remains partial** relative to the full original business prompt, not relative to the pre-fix `audit_logs`-only state.
