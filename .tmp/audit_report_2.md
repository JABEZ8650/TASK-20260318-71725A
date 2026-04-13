# Delivery Acceptance & Project Architecture Audit (Static)

## 1. Verdict

**Overall conclusion: Partial Pass**

The repository presents a coherent FastAPI + SQLAlchemy + PostgreSQL multi-tenant backend with workflow, RBAC, audit logging, imports/governance hooks, and security-oriented patterns. Static evidence supports substantial alignment with the task prompt. Material gaps remain against explicit prompt breadth (export surface area, first-class sensitive domain fields beyond username/email, analytics fidelity, unauthenticated organization creation, and test/integration depth). Runtime correctness of Docker, migrations, rules application, and full API flows is **not** established by this static review.

---

## 2. Scope and Static Verification Boundary

**Reviewed (static):**

- `repo/README.md`, `repo/.env.example`, `repo/requirements.txt`, `repo/docker-compose.yml`, `repo/Dockerfile`, `repo/entrypoint.sh`, `repo/run_tests.sh`
- `docs/api-spec.md`
- Application entry: `repo/app/main.py`
- Route registry: `repo/app/api/v1/api.py` and representative routers under `repo/app/api/v1/`
- Core config/security/deps: `repo/app/core/config.py`, `repo/app/core/security.py`, `repo/app/api/deps.py`, `repo/app/core/exceptions.py`, `repo/app/core/response.py`, `repo/app/utils/desensitizer.py`
- Domain layer: `repo/app/database/models.py`, `repo/app/database/seed.py`, `repo/app/database/triggers.py`
- Services: `repo/app/services/exporter.py`, `repo/app/services/audit.py` (partial via imports)
- Engine: `repo/app/engine/runner.py`, `repo/app/engine/validator.py`
- Tests: `repo/API_tests/` (including `conftest.py`), `repo/unit_tests/`

**Not reviewed exhaustively:**

- Every line of every router file, every Alembic revision line-by-line, every schema file, full `audit.py` service body, full `imports.py` beyond cited regions.

**Intentionally not executed (per audit rules):**

- Application startup, Docker Compose, pytest, database connectivity, Alembic apply, HTTP requests.

**Requires manual verification:**

- End-to-end behavior with a live PostgreSQL instance (including whether `enforce_audit_immutability` succeeds on every startup and whether tests in `run_tests.sh` pass).
- TLS termination and `ENFORCE_HTTPS` behavior behind real proxies (`X-Forwarded-Proto`).
- Operational scheduling of backups/archiving (code exposes HTTP endpoints; no cron is defined in-repo).

---

## 3. Repository / Requirement Mapping Summary

**Prompt core:** Medical operations / governance **middle platform API**; identity (register/login/logout/recovery; username uniqueness; password ≥8 with letters + numbers); org create/join with **org-level isolation**; **four roles** with resource/operation permissions; **operations analytics** (dashboards, reporting, KPIs including activity, reach, attendance anomalies, work-order SLA, multi-criteria search); **exports** with whitelist + desensitization + traceable export records; **workflows** (resource application–approval–allocation and credit change), branching, joint/parallel signing, SLA (default 48h), reminders, attachments + comments, full-chain audit; **Postgres + SQLAlchemy**, constraints (username/org code unique, **24h idempotency** on approval instances, indexes); **data governance** (quality validation, import error write-back, versioning/snapshots/rollback, lineage, backups, 30-day archive, retry up to 3); **security** (encrypt sensitive fields, RBAC desensitization, HTTPS-only transmission at app boundary option, immutable logs, login lockout 5 in 10 minutes → 30 minutes lock, uploads ≤20MB + format + dedup, attachment access scoped to org + business ownership).

**Mapped implementation areas:**

- Identity & orgs: `app/api/v1/auth.py`, `app/api/v1/organizations.py`, `User` / `Organization` in `app/database/models.py`, seed `app/database/seed.py`
- RBAC: `app/api/v1/rbac.py`, `RequirePermission` in `app/api/deps.py`, `Role` / `Permission` models
- Workflows & SLA/reminders: `app/api/v1/workflows.py`, `app/engine/runner.py`, `WorkflowIdempotencyKey` model
- Analytics: `app/api/v1/analytics.py`
- Exports: `app/api/v1/exports.py`, `app/services/exporter.py`
- Imports / governance: `app/api/v1/imports.py` (templates batch, archive, retry, backup snapshot)
- Attachments: `app/api/v1/attachments.py`
- Audit: `app/api/v1/audits.py`, `AuditLog` model, `app/database/triggers.py`, SQLAlchemy immutability hooks in `models.py`
- Ops sample route: `app/api/v1/ops.py`

---

## 4. Section-by-section Review

### 1. Hard Gates

#### 1.1 Documentation and static verifiability

- **Conclusion:** Partial Pass  
- **Rationale:** README documents Docker startup, default admin credentials, `.env` / `DATA_ENCRYPTION_KEY`, migrations via `entrypoint.sh`, and test invocation via `run_tests.sh`. Structure in README matches `app/`, `alembic/`, `API_tests/`, `unit_tests/`. Drift exists: `README.md` recommends `docker compose` (`README.md:39-42`) while `run_tests.sh` invokes `docker-compose` (`run_tests.sh:5`). `docs/api-spec.md` lists major routes but omits `/ops` (compare `app/api/v1/api.py:8` vs `docs/api-spec.md` which ends at governance without ops).  
- **Evidence:** `README.md:37-112`, `README.md:116-131`, `repo/run_tests.sh:1-12`, `docs/api-spec.md:1-79`, `repo/app/api/v1/api.py:1-14`

#### 1.2 Material deviation from Prompt

- **Conclusion:** Partial Pass  
- **Rationale:** The codebase is centered on the described backend platform (multi-tenant RBAC, workflows with idempotency and SLA defaults, audit/export/import hooks). Some prompt areas are implemented narrowly (e.g., export policies only for `audit_logs` in `EXPORT_ENTITY_POLICIES`; analytics KPIs use proxies like attachment count and pending-task counts). README claims encrypted storage for “ID numbers, contact info” (`README.md:145-146`) but static models reviewed show encrypted username/email on `User`, not separate national-ID/contact columns (`app/database/models.py:86-124`; grep shows no `id_number` / contact columns in models).  
- **Evidence:** `repo/app/services/exporter.py:12-26`, `repo/app/api/v1/analytics.py:24-46`, `repo/README.md:145-146`, `repo/app/database/models.py:80-124`

---

### 2. Delivery Completeness

#### 2.1 Core functional requirements (explicit)

- **Conclusion:** Partial Pass  
- **Rationale:** Identity, org join/invite, RBAC, workflows (including idempotency key scoped 24h), attachments with size/MIME limits, audit logs, import batch + retry cap, backup snapshot JSON, archiving endpoint, and security toggles are present in code. Gaps vs explicit prompt breadth: export whitelist is only wired for `audit_logs` (`EXPORT_ENTITY_POLICIES`); “appointments/patients/doctors/expenses” appear as optional keys inside `WorkflowInstance.payload` search, not as persisted domain tables (`analytics.py:69-85`). “Daily full backups” and “30-day archiving” are exposed as privileged HTTP operations, not shown as scheduled jobs in static files reviewed.  
- **Evidence:** `repo/app/services/exporter.py:12-53`, `repo/app/api/v1/analytics.py:49-115`, `repo/app/api/v1/imports.py:171-205`, `repo/app/api/v1/imports.py:303-394`

#### 2.2 End-to-end 0→1 deliverable vs fragment

- **Conclusion:** Pass (with quality caveats)  
- **Rationale:** Project is a structured service (routers, models, migrations, Docker, tests), not a single-file demo. Several API tests rely on dependency overrides and noop DB stubs rather than full DB integration (`API_tests/test_attachments.py:10-44`), which reduces static assurance of persistence paths.  
- **Evidence:** `repo/app/api/v1/api.py:1-14`, `repo/API_tests/test_attachments.py:10-44`, `repo/README.md:90-112`

---

### 3. Engineering and Architecture Quality

#### 3.1 Structure and module decomposition

- **Conclusion:** Pass  
- **Rationale:** Clear separation: `api/`, `core/`, `database/`, `engine/`, `services/`, `schemas/`, `utils/`. Router registration is centralized.  
- **Evidence:** `repo/README.md:92-103`, `repo/app/api/v1/api.py:1-14`

#### 3.2 Maintainability / extensibility

- **Conclusion:** Partial Pass  
- **Rationale:** RBAC and workflow validation are extensible via permissions and JSON definitions. Export policy is centralized but only one entity type is implemented, which limits extensibility without code changes.  
- **Evidence:** `repo/app/services/exporter.py:12-26`, `repo/app/engine/validator.py:1-51`

---

### 4. Engineering Details and Professionalism

#### 4.1 Error handling, logging, validation, API design

- **Conclusion:** Partial Pass  
- **Rationale:** Global handlers normalize JSON error shape (`app/core/exceptions.py:9-27`). Request logging exists with correlation id (`app/main.py:37-56`). Validation exists for workflow definitions and passwords on registration (`app/engine/validator.py`, `app/schemas/user.py:23-29`). Some validation code is confusing/no-op adjacent (`app/schemas/user.py:19-21`).  
- **Evidence:** `repo/app/core/exceptions.py:9-27`, `repo/app/main.py:37-56`, `repo/app/schemas/user.py:12-21`

#### 4.2 Product-like vs demo

- **Conclusion:** Partial Pass  
- **Rationale:** Dockerized service, migrations, RBAC, and audit concepts resemble a product skeleton. `ops` router contains a illustrative approval stub (`app/api/v1/ops.py:12-30`). Sample “governance” operations depend on operators calling HTTP endpoints rather than embedded schedulers (cannot confirm scheduling).  
- **Evidence:** `repo/app/api/v1/ops.py:12-30`, `repo/app/api/v1/imports.py:171-175`

---

### 5. Prompt Understanding and Requirement Fit

#### 5.1 Business goal and implicit constraints

- **Conclusion:** Partial Pass  
- **Rationale:** Multi-tenant JWT with `org_id` in token and user load filtered by org (`app/core/security.py:30-35`, `app/api/deps.py:53-59`) matches isolation intent. Risk: `POST /organizations` has no authentication dependency (`organizations.py:22-27`), which weakens governance for a hospital operations platform unless compensated externally. Lockout logic counts failures within a trailing window, not strictly “consecutive” failures (`auth.py:97-107`).  
- **Evidence:** `repo/app/api/v1/organizations.py:22-27`, `repo/app/api/v1/auth.py:97-107`, `repo/app/api/deps.py:53-59`

---

### 6. Aesthetics (frontend / full-stack)

- **Conclusion:** Not Applicable  
- **Rationale:** README states backend-only service (`README.md:164-165`). No frontend review performed.

---

## 5. Issues / Suggestions (Severity-Rated)

### Blocker

*None identified with static file:line proof alone (runtime-only failures would be “Cannot Confirm Statistically”).*

---

### High

1. **Unauthenticated organization creation**  
   - **Conclusion:** Any client can create organizations without proving identity, conflicting with typical governance for regulated operations and enabling uncontrolled tenant sprawl.  
   - **Evidence:** `repo/app/api/v1/organizations.py:22-27` (no `Depends(get_current_user)` or similar)  
   - **Impact:** Abuse of org namespace, unbounded data partitions, compliance review failure.  
   - **Minimum fix:** Require authenticated principal, approval workflow, or deployment-level gateway auth; align README/security model with behavior.

2. **Export domain materially narrower than prompt**  
   - **Conclusion:** Whitelist export policy is implemented only for `audit_logs`; other entity exports are rejected at resolver.  
   - **Evidence:** `repo/app/services/exporter.py:12-32`, `repo/app/services/exporter.py:73-124`  
   - **Impact:** Operational reporting across appointments/patients/doctors/expenses is not delivered as first-class export surfaces—only audit log CSV export is supported in code.  
   - **Minimum fix:** Extend `EXPORT_ENTITY_POLICIES`, serializers, and authorization checks per domain tables or approved views; add tests per entity.

3. **Documentation / prompt mismatch on sensitive data**  
   - **Conclusion:** README claims encrypted storage for ID numbers and contact info; models reviewed encrypt username/email as credentials, without dedicated national-ID/contact fields in `User`.  
   - **Evidence:** `repo/README.md:145-146`, `repo/app/database/models.py:86-124`, workspace grep: no `id_number` / contact columns in `models.py`  
   - **Impact:** Compliance narrative may overstate implementation; auditors expecting explicit PII columns may find them absent.  
   - **Minimum fix:** Add modeled fields + encryption, or narrow README language to what is implemented.

---

### Medium

4. **Login lockout not “5 consecutive failures”**  
   - **Conclusion:** Implementation counts failed attempts in a 10-minute window (`>= MAX_LOGIN_ATTEMPTS`), not consecutive failures after successes.  
   - **Evidence:** `repo/app/api/v1/auth.py:97-107`, `repo/app/core/config.py:15-16`  
   - **Impact:** Divergence from prompt semantics; stricter or looser lockout than stakeholders expect.  
   - **Minimum fix:** Track consecutive failure streak reset on success; add tests.

5. **Canonical roles seeded without default permission mappings (except administrator)**  
   - **Conclusion:** Seed creates `reviewer`, `general_user`, `auditor` roles but only attaches the full permission bundle to `administrator`.  
   - **Evidence:** `repo/app/database/seed.py:23-81`  
   - **Impact:** New deployments require manual RBAC wiring before four-tier behavior matches product expectations.  
   - **Minimum fix:** Seed least-privilege mappings per role or document mandatory post-deploy RBAC procedure.

6. **Attachment hash deduplication reuses storage path across organizations**  
   - **Conclusion:** On duplicate SHA-256, metadata points to existing `storage_path` from whichever org uploaded first.  
   - **Evidence:** `repo/app/api/v1/attachments.py:64-76`  
   - **Impact:** Intended dedup; verify organizational isolation and legal/contractual acceptability of shared blobs (metadata still per org).  
   - **Minimum fix:** Namespace blobs per org or record cross-tenant dedup explicitly in policy docs.

7. **`docs/api-spec.md` incomplete vs actual routes**  
   - **Conclusion:** Spec omits `/ops` and other details present in router registration.  
   - **Evidence:** `repo/app/api/v1/api.py:8`, `docs/api-spec.md:1-79` (no ops section)  
   - **Impact:** Reviewer onboarding friction; static verification harder.  
   - **Minimum fix:** Regenerate or extend spec to match `api.py`.

8. **Tooling drift: `docker compose` vs `docker-compose` in scripts**  
   - **Conclusion:** README uses `docker compose`; `run_tests.sh` uses `docker-compose`.  
   - **Evidence:** `README.md:39-42`, `repo/run_tests.sh:5`  
   - **Impact:** CI/local failures on machines with only Compose V2 plugin.  
   - **Minimum fix:** Standardize on one CLI and document requirement.

---

### Low

9. **Password validator contains ineffective branch**  
   - **Conclusion:** `validate_strong_password` includes a branch that only `pass`es (`str.isalnum` check).  
   - **Evidence:** `repo/app/schemas/user.py:12-21`  
   - **Impact:** Dead / misleading validation logic.  
   - **Minimum fix:** Remove or implement intended special-character rules; add unit tests.

10. **Dependency vs implementation: `passlib` listed, `bcrypt` used directly**  
    - **Conclusion:** `requirements.txt` includes `passlib[bcrypt]`; `app/core/security.py` imports `bcrypt` directly.  
    - **Evidence:** `repo/requirements.txt:10`, `repo/app/core/security.py:6-16`  
    - **Impact:** Minor maintenance noise.  
    - **Minimum fix:** Align dependency declarations with imports.

---

## 6. Security Review Summary

| Area | Conclusion | Evidence & reasoning |
|------|------------|----------------------|
| Authentication entry points | Partial Pass | Login/register/logout/me and password reset exist (`auth.py:38-291`). JWT includes `sub` and `org_id` (`security.py:30-35`). Password reset stores token rows (`auth.py:227-255`, `models.py:354-361`). **Manual verification:** token overlap with access-token format. |
| Route-level authorization | Partial Pass | Sensitive routes use `RequirePermission` or `get_current_user` (e.g. `exports.py:23`, `workflows.py:31`). **Gap:** `POST /organizations` lacks auth (`organizations.py:22-27`). |
| Object-level authorization | Partial Pass | Export and workflow instances filter by `organization_id` (`exports.py:73-75`, `workflows.py:157-160`). Attachment download requires org + business query params (`attachments.py:118-125`). |
| Function-level authorization | Partial Pass | `RequirePermission` checks permission strings or `*:*` (`deps.py:71-94`). Workflow task resolution additionally checks role assignment or overrides (`workflows.py:292-311`). |
| Tenant / user isolation | Partial Pass | `get_current_user` binds `User.id` and `User.organization_id` to token (`deps.py:53-59`). Open org creation weakens tenant governance (`organizations.py:22-27`). |
| Admin / internal / debug protection | Partial Pass | SLA check and governance admin routes require `RequirePermission("system:cron")` or similar (`workflows.py:377-381`, `imports.py:171-174`). Not publicly unauthenticated; still powerful for any user granted `system:cron`. |

---

## 7. Tests and Logging Review

| Dimension | Conclusion | Evidence |
|-----------|------------|----------|
| Unit tests | Present | `repo/unit_tests/` (e.g. `test_security.py`, `test_core.py`, `test_export_policy.py`) |
| API / integration tests | Present | `repo/API_tests/` |
| Logging / observability | Partial Pass | Request middleware logs method/path and request id (`main.py:37-56`); unhandled errors log stack (`exceptions.py:23-27`) |
| Sensitive data in logs / responses | Partial Pass | Failed login logs hashed hints, not raw username (`auth.py:62-75`). Email masking for non-privileged roles in API responses (`desensitizer.py:25-37`, `response.py:19-31`). |

---

## 8. Test Coverage Assessment (Static Audit)

### 8.1 Test Overview

- **Unit tests:** Yes — under `repo/unit_tests/`.  
- **API tests:** Yes — under `repo/API_tests/`.  
- **Frameworks:** Pytest + pytest-asyncio per `requirements.txt:7-13`.  
- **Entry points:** `run_tests.sh` runs `pytest /app/unit_tests/ /app/API_tests/ -v` (`run_tests.sh:11`).  
- **Documentation of test commands:** README references `./run_tests.sh` (`README.md:83-86`).  
- **Evidence:** `repo/requirements.txt:7-13`, `repo/run_tests.sh:11`, `repo/README.md:83-86`  
- **Note:** Executing tests was **not** done in this audit; whether they pass against a live DB is **Cannot Confirm Statistically**.

### 8.2 Coverage Mapping Table

| Requirement / risk | Mapped test(s) | Key assertion / fixture | Coverage assessment | Gap | Minimum test addition |
|----------------------|----------------|---------------------------|------------------------|-----|-------------------------|
| Password complexity (≥8, letter+digit) | Implicit via Pydantic on register | `UserCreate` validator `repo/app/schemas/user.py:23-29` | **Basically covered** (schema); weak negative cases in API tests | Few API tests assert 422 on weak passwords | API test: register with `short` / `nodigits` passwords |
| Org-scoped login | `API_tests/test_auth.py` | Login form requires `organization_code` `test_login_requires_organization_code` `API_tests/test_auth.py:8-13` | **Basically covered** (validation) | No proof of multi-org isolation in `test_auth` | Integration test with two orgs seeded |
| Login lockout 5 in 10 min / 30 min lock | `API_tests/test_auth.py` | Comment admits DB not seeded `API_tests/test_auth.py:45-60` | **Insufficient** | Lockout not actually exercised | Seed user + 5 bad attempts + assert 403 |
| JWT + revocation | `unit_tests/test_security.py` | `test_revoked_token_is_rejected` `unit_tests/test_security.py:37-57` | **Basically covered** for revoked JTI | — | — |
| RBAC 403 | `API_tests/test_rbac.py`, `test_security_enforcement.py` | Forbidden without permission `API_tests/test_rbac.py:12-18` | **Basically covered** (mocked user) | Real DB role assignment not used | DB-backed role permission test |
| Workflow idempotency 24h | `API_tests/test_security_enforcement.py`, `test_workflows.py` | `test_idempotency_same_request_returns_same_instance` `test_security_enforcement.py:217+` | **Basically covered** with mocked DB | Real concurrency/DB unique constraint | Integration test with Postgres |
| Export permission + org boundary | `test_security_enforcement.py` | `test_forbidden_without_permission_on_exports`, `test_cross_tenant_export_job_access_blocked` `test_security_enforcement.py:198-263` | **Basically covered** under mocks | Exporter worker not exercised end-to-end | Async job completion + CSV assertions |
| Attachment size / MIME | `API_tests/test_attachments.py` | Noop DB + user override `test_attachments.py:42-66` | **Basically covered** for handler branches | Persistence not committed | Integration test with filesystem + DB |
| Audit append-only (ORM) | `API_tests/test_audit.py` | `test_audit_logs_cannot_be_deleted_via_sqlalchemy` `API_tests/test_audit.py:23-42` | **Basically covered** for SQLAlchemy hook | Requires live DB session | Mark as integration; assert trigger-level too |
| HTTPS middleware | `API_tests/test_main.py` | Uses `TestClient` against `http://` — not exercising `ENFORCE_HTTPS` branch | **Insufficient** for HTTPS gate | `main.py:43-46` not asserted | Client with `https` base or ASGI transport + headers |
| Organization open creation | — | No test asserting unauthenticated create | **Missing** | Security regression risk | Test: create org without token → expect 401 |
| Data governance import quality | `unit_tests/test_import_quality.py` (exists per glob) | Not expanded here | **Cannot confirm** without reading file | — | Spot-review file in follow-up |

### 8.3 Security Coverage Audit

| Topic | Tests meaningfully reduce risk? | Residual static concern |
|-------|----------------------------------|-------------------------|
| Authentication | Partial — JWT/revocation unit test; API tests mostly shallow | Password reset flow not deeply tested; lockout test ineffective without DB (`API_tests/test_auth.py:45-60`) |
| Route authorization | Partial — mocks prove dependency wiring | Unauthenticated org create not covered by tests |
| Object-level authorization | Partial — export tests with mocks | Real DB FK/org mismatch scenarios not proven |
| Tenant isolation | Partial — `test_workflow_instance_rejects_template_from_other_org` etc. with overrides | Attachment cross-tenant dedup path not tested |
| Admin / internal protection | Weak statically | `system:cron` privilege is powerful; no negative test in reviewed files for low-privilege caller |

### 8.4 Final Coverage Judgment

**Partial Pass**

**Covered (statically):** Password hashing and JWT structure (`unit_tests/test_security.py:9-33`); revoked token rejection (`unit_tests/test_security.py:37-57`); several authorization paths via dependency overrides (`API_tests/test_security_enforcement.py:137-263`); validation/error format (`unit_tests/test_core.py:16-33`, `API_tests/test_main.py`).

**Uncovered / weak:** Effective lockout integration (`API_tests/test_auth.py:45-60` explicitly documents limitation); HTTPS enforcement path (`app/main.py:43-46` vs tests); unauthenticated organization creation; end-to-end export background job writing CSV; full PostgreSQL constraint behavior under concurrency.

**Why severe defects could remain:** Mocked `get_db` and noop commits mean many tests do not exercise real persistence, constraints, or race conditions that production PostgreSQL would enforce.

---

## 9. Final Notes

- Static analysis supports that the project is a **serious architectural attempt** at the prompt, with identifiable gaps in **export breadth**, **sensitive-field modeling vs documentation**, **open organization registration**, and **test realism** (mocks vs database).  
- **Cannot Confirm Statistically:** Whether Docker startup, Alembic migrations, PostgreSQL rules from `enforce_audit_immutability`, and the full pytest suite succeed in a clean environment.  
- No code was modified during this audit; fixes belong in future implementation work only after stakeholder agreement.

---

*End of report.*
