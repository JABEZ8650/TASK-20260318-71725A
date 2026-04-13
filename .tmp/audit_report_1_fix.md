# Re-check vs `static_audit_report.md` (static-only, simple)

**Overall:** **Partial Pass** — most Blocker/High items from that report are addressed in code.

---

## Issues

| # | Topic  | Status | Evidence |
|---|-----------------------------|--------|----------|
| B1 | API spec vs implementation | **Fixed** | `docs/api-spec.md` lists real routes and paths; no fake `app/models` tree. |
| B2 | Migrations / `create_all` | **Partial** | `repo/app/main.py` no longer calls `create_all`; `repo/entrypoint.sh` runs `alembic upgrade head`. Baseline still uses `Base.metadata.create_all` inside Alembic (`repo/alembic/versions/20260413_0000_baseline_schema.py`), not hand-written DDL. |
| H3 | Login audit: raw username | **Fixed** | `repo/app/api/v1/auth.py` uses `user_hint` / `org_hint` fingerprints, not raw username. |
| H4 | Lineage | **Fixed** | `DataLineage` in `repo/app/database/models.py`; writes in workflows/imports/exporter. |
| H5 | Username globally unique | **Fixed** | `uq_users_org_username_lookup_hash` on `User`; login uses `organization_code`. |
| H6 | Export failure: raw exception in audit | **Fixed** | `repo/app/services/exporter.py` uses `error_code` in audit `details`, `logger.exception` for ops. |
| M7 | Approval comments | **Fixed** | `ResolveTaskRequest.comment`, `WorkflowTask.decision_comment`, audit `details`. |
| M8 | HTTPS / docs | **Partial** | `repo/README.md` explains TLS at proxy and `ENFORCE_HTTPS`; local URLs still HTTP by default for dev. |
| M9 | Tests shallow | **Open** | Many API tests still only check 401/422; e.g. `repo/API_tests/test_governance.py`, `repo/API_tests/test_attachments.py`. |
| L10 | Standard response envelope | **Partial** | Mixed raw bodies vs `{code,msg}` pattern still applies in places. |

---

## Extra note (startup)

- **Encryption key:** `repo/app/main.py` now fails fast if `DATA_ENCRYPTION_KEY` is missing. Template: `repo/.env.example`. Committed `repo/.env` may still be incomplete — operators must follow README / `.env.example`.

---

## Verdict (one line)

**Partial Pass:** spec, tenant username, login logging, lineage, comments, and export audit leakage match the fixes the first static report asked for; **migration DDL quality** and **test depth** are the main remaining material gaps relative to that report.
