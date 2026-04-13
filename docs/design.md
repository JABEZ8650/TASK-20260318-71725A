# design.md

## 1. System Overview

The Medical Operations and Process Governance Middle Platform API Service is a secure, multi-tenant backend system designed to provide unified domain interface capabilities for hospital operation administrators, department reviewers, general business personnel, and auditors.

It delivers comprehensive support for identity management, role-based access control, workflow approvals, operations analysis, secure data export, and full data governance with strong compliance and audit requirements.

---

## 2. Design Goals

- Enforce strict multi-tenant data isolation at organization level
- Implement four-tier role-based access control
- Provide complete audit trails and compliance capabilities
- Support complex approval workflows with SLA management
- Ensure secure and traceable data export with desensitization
- Maintain high data quality through validation, versioning and lineage
- Deliver a Docker-first, portable, and maintainable architecture
- Ensure all core logic is database-backed with zero mock data

---

## 3. High-Level Architecture

```text
HTTP Layer (FastAPI Routes)
        ↓
Security & Context Layer (JWT Auth, RBAC, Organization Context)
        ↓
Service Layer (Business Logic)
        ↓
Repository Layer (SQLAlchemy Data Access)
        ↓
PostgreSQL Database (Single Source of Truth)
```

---

## 4. Core Architectural Principles

- **Multi-Tenancy**: All data is strictly isolated by `organization_id`
- **Single Source of Truth**: PostgreSQL is the only source of data and state
- **API-First Design**: All features are exposed via RESTful APIs
- **Docker-First**: System must run completely with `docker compose up --build`
- **Auditability by Design**: Every critical action is logged immutably
- **Security by Default**: Encryption, desensitization, and access control at every layer

---

## 5. Tech Stack

- Framework: FastAPI (Python 3.11+)
- Database: PostgreSQL 16+
- ORM & Migrations: SQLAlchemy 2.x + Alembic
- Authentication: JWT + OAuth2
- Workflow Engine: Custom SQLAlchemy-based engine
- Containerization: Docker + Docker Compose
- Testing: Pytest

---

## 6. Identity & Organization Domain

- User registration, login, logout, and password recovery
- Username as unique identifier
- Password policy: minimum 8 characters including letters and numbers
- Organization creation and membership management
- Login protection (5 failed attempts within 10 minutes → 30-minute lockout)

---

## 7. RBAC Design

Four roles:
- Administrator
- Reviewer
- General User
- Auditor

Permissions use `resource:action` format (e.g., `workflow:approve`, `report:export`, `data:export`).

---

## 8. Operations Analysis Domain

- Key performance indicator dashboards
- Customizable reporting
- Multi-criteria search and advanced filtering
- Metrics: activity, message reach, attendance anomalies, work order SLA, etc.

---

## 9. Workflow Engine Design

Supports two main workflow types:
- Resource application → approval → allocation
- Credit change approval

Key features:
- Conditional branching
- Joint and parallel signing
- SLA time limits (default 48 hours) with reminders
- Attachment upload and approval comments
- Full audit trail with final result write-back

---

## 10. Export & Data Governance Domain

- Field whitelist-based exports
- Role-based data desensitization
- Data validation (missing, duplicate, out-of-bounds)
- Data versioning, snapshots, and rollback
- Lineage tracing
- Export task records for full traceability

---

## 11. Security & Compliance Design

- Encrypted storage of sensitive fields (ID numbers, contact info)
- HTTPS-only communication
- Role-based response desensitization
- Immutable operation logs and audit trails
- File upload validation (≤20MB, format check, fingerprint deduplication)
- Strict ownership validation for attachments

---

## 12. Database Design

- All core tables include `organization_id`
- Unique indexes on username and organization code
- Idempotent approval processing (same business key within 24 hours)
- Heavy indexing on status and timestamp fields
- JSONB columns for workflow definitions and snapshots
- Alembic for migration management

---

## 13. Error Handling

All errors return consistent format:

```json
{
  "code": 400,
  "msg": "Human readable error message"
}
```

---

## 14. Logging & Audit

- Immutable `audit_logs` table for all critical actions
- Dual logging (database + stdout)
- Full traceability of user, organization, action, and timestamp

---

## 15. Deployment Model

The entire system runs in a single offline environment using Docker Compose.

```bash
docker compose up --build
```

---

## 16. Summary

This platform is built as a secure, compliant, and extensible middle-platform service that prioritizes:

- Strong multi-tenant isolation
- Comprehensive workflow and approval management
- Full auditability and compliance
- Data security and governance
- Clean, maintainable, and testable architecture

The design emphasizes correctness, traceability, and real-world hospital operational needs while remaining practical to implement and extend.

```