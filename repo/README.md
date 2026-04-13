# Medical Operations Platform API

A backend service for managing medical operations, workflows, access control, and audit governance.  
This system is designed as a **multi-tenant, compliance-first platform** with strict role-based access control, workflow processing, and full audit traceability.

---

## 🚀 System Overview

This platform provides unified domain interface capabilities for hospital operation administrators, department reviewers, general business personnel, and auditors.

Key features include:

- Identity & Organization Management (multi-tenant with data isolation)
- Four-tier Role-Based Access Control (Administrator, Reviewer, General User, Auditor)
- Operations Analysis & Customizable Dashboards
- Workflow Engine (Resource application-approval-allocation and Credit change approval)
- Secure Export with desensitization and traceability
- Data Governance, Versioning & Audit Trail
- Full compliance and security controls

---

## 🧱 Tech Stack

- **Framework**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL 16+
- **ORM**: SQLAlchemy 2.x + Alembic
- **Authentication**: JWT + OAuth2
- **Workflow**: Custom SQLAlchemy-based workflow engine with SLA support
- **Background Tasks**: Celery + Redis
- **Containerization**: Docker + Docker Compose
- **Testing**: Pytest

---

## 🐳 One-Click Startup (MANDATORY)

Start the entire system using:

```bash
docker compose up --build
```

This will build the API service, start PostgreSQL, run migrations, and expose all endpoints.

🌐 Service Access
After startup:

- **API Base URL**: `http://localhost:8000`
- **API Documentation (Swagger)**: `http://localhost:8000/docs`
- **API Documentation (ReDoc)**: `http://localhost:8000/redoc`

---

## 🧪 Verification Steps (REQUIRED)

1. **Start the System**
   ```bash
   docker compose up --build
   ```

2. **Verify API Health**
   Open `http://localhost:8000/docs` — Swagger UI should load successfully.

3. **Test Authentication Flow**
   - **Default Admin Login**:
     - Email: `admin@example.com`
     - Password: `AdminPassword123!`
   - Register a new user
   - Login
   - Access protected endpoints with JWT

4. **Verify Multi-Tenancy**
   - Create users in different organizations
   - Confirm cross-organization data isolation

5. **Verify Audit Logging**
   Perform actions (login, create organization, approve request) and check `audit_logs` table.

6. **Run Tests**
   ```bash
   ./run_tests.sh
   ```

---

## 📁 Project Structure

```
.
├── app/
│   ├── api/                  # Domain interfaces (identity, operations, workflow, etc.)
│   ├── core/                 # Security, dependencies, config
│   ├── db/                   # SQLAlchemy models, session, migrations
│   ├── models/               # Core data models
│   ├── schemas/              # Pydantic request/response models
│   ├── services/             # Business logic
│   ├── utils/                # Security, export, desensitization, audit
│   └── main.py
├── alembic/                  # Database migrations
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── run_tests.sh
├── README.md
└── tests/
    ├── unit/
    └── integration/
```

---

## 🗄️ Database & Migrations

Database migrations are managed automatically via Alembic on startup.  
Manual migration command (if needed inside the container):

```bash
alembic upgrade head
```

---

## 🔐 Security Features

- HTTPS only in production
- Encrypted storage of sensitive fields (ID numbers, contact info)
- Role-based data desensitization
- Login attempt lockout (5 failures → 30 min lock)
- Immutable audit trails and operation logs
- File upload validation (≤20MB, format check, deduplication)
- Organization-level data isolation

---

## 📜 Audit & Compliance

- All operations are logged with full traceability
- Approval processes maintain complete audit trail (comments, attachments, status changes)
- Export tasks are recorded with whitelist-based fields and desensitization

---

## ⚠️ Important Notes

- This is a **backend-only** service
- Entire system runs via Docker — no local Python environment required
- All data is persisted in PostgreSQL
- Follows strict multi-tenancy and compliance requirements

---

## 🛑 Stopping the System

```bash
docker compose down -v
```

