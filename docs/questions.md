# questions.md

## 1. Resource Definition
**Question:** What exactly is a “resource” in the permission system? (APIs, DB tables, or business entities?)  
**Assumption:** Resource = business entity (appointment, report, workflow, etc.). Use RBAC + Resource-Action model (actions: create, read, update, delete, approve, export).  
**Solution:** Implemented RBAC with resource-action permissions stored in database tables.

---

## 2. Multi-Organization Support
**Question:** Can a user belong to multiple organizations?  
**Assumption:** Yes. Users can belong to multiple orgs, but only one active org per session. All queries scoped by organization_id.  
**Solution:** Added user_organization mapping table and organization context in JWT token.

---

## 3. Authentication Method
**Question:** What authentication method is used and how are tokens handled?  
**Assumption:** JWT-based authentication with short-lived access tokens (15-30 min) + refresh tokens. Org context embedded in token.  
**Solution:** Implemented JWT with refresh token rotation and organization_id claim.

---

## 4. Workflow Configurability
**Question:** Are workflows hardcoded or fully dynamic/configurable?  
**Assumption:** Fully dynamic and configurable. Stored as DB-defined state machines (nodes, transitions, conditions).  
**Solution:** Built dynamic workflow engine using tables for definitions, nodes, and transitions.

---

## 5. SLA Violation Handling
**Question:** What happens when the 48h SLA is violated?  
**Assumption:** Triggers reminders + escalation to higher role (e.g. Admin). No auto-approval.  
**Solution:** Implemented SLA timer with reminders and escalation logic on workflow steps.

---

## 6. Analytics Implementation
**Question:** Are analytics real-time or batch-based?  
**Assumption:** Hybrid - real-time for critical counters, batch (daily) for heavy analytics.  
**Solution:** Real-time counters via queries + scheduled batch snapshots for dashboard metrics.

---

## 7. Data Export Constraints
**Question:** What are the limits and handling for data exports?  
**Assumption:** Async jobs, downloadable files, max limit (e.g. 100k rows), fully logged (who, what, when).  
**Solution:** Async export jobs with background worker and full audit logging.

---

## 8. Idempotency in Approvals
**Question:** What defines “idempotency” and what is the “business number”?  
**Assumption:** Business number provided by client/frontend. Unique per action with time-bounded constraint (24h).  
**Solution:** Enforced unique constraint on (business_number, organization_id) with 24-hour window.

---

## 9. File Storage
**Question:** Where are uploaded files stored?  
**Assumption:** Files in object storage (S3-compatible). Database stores only metadata + file hash.  
**Solution:** Files saved to Docker volume (planned S3 migration), metadata + SHA256 hash in database.

---

## 10. Data Isolation (Multi-Tenancy)
**Question:** How strict is data isolation between organizations?  
**Assumption:** Shared database + row-level isolation using organization_id in every table.  
**Solution:** Added organization_id to all relevant tables with query middleware enforcement.

---

## 11. Error Response Format
**Question:** What should be the standard format for all API error responses?  
**Assumption:** Consistent simple format for easier frontend handling.  
**Solution:** All errors return {"code": 400, "msg": "human readable message"}.

---

## 12. Audit Logging Scope
**Question:** Which actions must create immutable audit logs?  
**Assumption:** All data-modifying actions (create, update, approve, reject, export, etc.).  
**Solution:** Automatic audit logging via middleware and service layer for all sensitive operations.