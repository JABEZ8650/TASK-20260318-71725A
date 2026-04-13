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
- **Database**: PostgreSQL 15+
- **ORM**: SQLAlchemy 2.x + Alembic
- **Authentication**: JWT + OAuth2
- **Workflow**: Custom SQLAlchemy-based workflow engine with SLA support
- **Background Tasks**: FastAPI `BackgroundTasks`
- **Containerization**: Docker + Docker Compose
- **Testing**: Pytest

---

## 🐳 One-Click Startup (MANDATORY)

Start the entire system using:

```bash
docker compose up --build
```

This will build the API service, start PostgreSQL, run `alembic upgrade head` via `entrypoint.sh`, then start the API.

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
   - Copy `.env.example` to `.env` and set `DATA_ENCRYPTION_KEY` (Fernet key; see **Database & Migrations** below).
   - **Default Admin Login** (after seed runs on startup):
     - `username`: `admin`
     - `organization_code`: `DEFAULT_ORG`
     - `password`: `AdminPassword123!`
   - Register a new user against the seeded **Default Organization** UUID (from Swagger `GET` responses or your database).
   - Login with **username**, **password**, and **organization_code**
   - **Create a dedicated tenant**: `POST /api/v1/organizations` requires a JWT; the response includes a new **access_token** scoped to the new organization (use it for subsequent calls).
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
│   ├── api/                  # FastAPI routes and dependencies
│   ├── core/                 # Security, config, exception/response policies
│   ├── database/             # SQLAlchemy models, session, seed, triggers
│   ├── engine/               # Workflow execution engine
│   ├── schemas/              # Pydantic request/response models
│   ├── services/             # Audit/export domain services
│   ├── utils/                # Shared desensitization helpers
│   └── main.py
├── alembic/                  # Database migrations
├── docker-compose.yml
├── Dockerfile
├── entrypoint.sh             # alembic upgrade head, then uvicorn
├── requirements.txt
├── run_tests.sh
├── README.md
├── API_tests/                # API-level tests
└── unit_tests/               # Unit tests
```

---

## 🗄️ Database & Migrations

- **Docker**: migrations run **before** the app starts (`entrypoint.sh` runs `alembic upgrade head`).
- **Baseline**: revision `20260413_0000` is explicit Alembic DDL (`create_table`, `create_index`, constraints) for deterministic reviewable schema setup.
- **Incremental revisions**: `20260413_0001` adds organization invites, and `20260414_0002` adds lineage/task comment + tenant-scoped username uniqueness.
- **Encryption key**: set `DATA_ENCRYPTION_KEY` in `.env` to a Fernet key (required for encrypted fields):

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Manual migration (inside the container or with the same `DATABASE_URL`):

```bash
alembic upgrade head
```

## Required Configuration

Before startup, create `.env` from `.env.example` and set a valid `DATA_ENCRYPTION_KEY`.
The application fails fast if this key is missing or invalid.

---

## 🔐 Security Features

- Production TLS is mandatory via reverse proxy/load balancer termination
- Application-level HTTPS enforcement is controlled by `ENFORCE_HTTPS=true`
- Local development can use `ENFORCE_HTTPS=false`
- Encrypted storage of sensitive authentication fields (username and email at rest)
- Role-based data desensitization
- Login attempt lockout (5 consecutive wrong passwords → 30 min lock)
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

