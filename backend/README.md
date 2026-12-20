# TrustDoc — Unified Backend (Django REST Framework + MySQL)

Modular REST API powering the **Employee**, **HR**, **Super Admin**, and **Public Verification** panels of the TrustDoc Blockchain Employee Document Verification System.

---

## 1. Architecture & Directory Layout

```text
backend/
├── manage.py
├── requirements.txt
├── .env.example
├── config/
│   ├── settings.py          # Environment-driven Django, DRF, SimpleJWT, CORS & MySQL config
│   ├── urls.py              # Root API routing
│   └── wsgi.py
└── apps/
    ├── common/              # Shared TimeStampedModel, RBAC permissions, pagination, exception handler, utilities
    ├── accounts/            # Custom User model, JWT auth, AuthService
    ├── companies/           # Company registration, status lookup, profiles, moderation & doc downloads
    ├── employees/           # Company & EmployeeProfile models, employee registration & self-service profile APIs
    ├── documents/           # IssuedDocument, DocumentAuditLog, issuance, revocation, multi-page QR PDFs
    ├── verification/        # Public & admin SHA-256 verification service and endpoints
    ├── blockchain/          # DocumentRegistry.sol, Web3.py signing, SHA-256 hashing & QR service
    ├── audit_logs/          # Shared AuditLogService & ActivityLog query endpoints
    ├── dashboard/           # Shared DashboardService & unified KPI endpoints for Admin, HR & Employee
    ├── hr/                  # HRProfile, HR workspace profile & workforce directory
    ├── admin_panel/         # Super Admin profile, user lifecycle, company moderation & document oversight
    └── superadmin/          # ActivityLog model/migrations + backward-compatible re-exports
```

---

## 2. Prerequisites

- Python 3.10+ (tested on Python 3.11.9)
- MySQL Server 8.0+
- `pip`

---

## 3. Environment Setup

1. Create and activate a virtual environment (optional if packages are already installed globally):
   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS:
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Update `backend/.env` with your MySQL database credentials:
   ```env
   DJANGO_SECRET_KEY=your-strong-random-secret
   DJANGO_DEBUG=True
   DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

   DB_ENGINE=django.db.backends.mysql
   DB_NAME=trustdoc_db
   DB_USER=root
   DB_PASSWORD=your_mysql_password
   DB_HOST=127.0.0.1
   DB_PORT=3306

   CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
   ```

---

## 4. MySQL Database Initialization & Migrations

Create the database in MySQL if it does not already exist:

```sql
CREATE DATABASE IF NOT EXISTS trustdoc_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Run Django migrations:

```bash
python manage.py migrate
```

Optionally provision the platform Super Admin account (`username: admin`) via environment variables:

```powershell
$env:ADMIN_USERNAME="admin"
$env:ADMIN_EMAIL="admin@trustdoc.local"
$env:ADMIN_PASSWORD="your-strong-admin-password"
python manage.py ensure_admin
```

Start the API server:

```bash
python manage.py runserver 0.0.0.0:8000
```

---

## 5. Employee Panel API Endpoints

### Authentication & Authorization (`/api/auth/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `POST` | `/api/auth/login/` | Public | Authenticate via `email` or `employee_id`, returns JWT `{ access, refresh, token, user }` |
| `POST` | `/api/auth/logout/` | Authenticated | Blacklists supplied refresh token (`204 No Content`) |
| `POST` | `/api/auth/refresh/` | Public | Refreshes JWT access token |
| `GET` | `/api/auth/me/` | Authenticated | Returns current user and role profile |

### Employee Profile Management (`/api/employees/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `POST` | `/api/employees/register/` | Public | Creates `User` (`role='employee'`) and `EmployeeProfile` atomically |
| `GET` | `/api/employees/me/` | Employee Role | Retrieves authenticated employee profile details |
| `PATCH` / `PUT` | `/api/employees/me/` | Employee Role | Updates editable profile fields (`name`, `phone`, `designation`, `department`, `location`, `bio`, `linkedin_url`) |

### Issued Documents, Issuance, Revocation & Secure Downloads (`/api/employee/documents/` & `/api/documents/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/employee/documents/` | Employee Role | Lists documents belonging strictly to the authenticated employee (`?type=`, `?status=`, `?search=`) |
| `GET` | `/api/employee/documents/{id}/` | Owner / HR / Admin | Inspects full document metadata and logs a `viewed` audit entry |
| `GET` | `/api/employee/documents/{id}/download/` | Owner / HR / Admin | Authenticated, ownership-verified PDF download (`Content-Disposition: attachment`) |
| `GET` | `/api/documents/` | Approved HR Role | Lists company issued documents (`?type=`, `?status=`, `?search=`) |
| `POST` | `/api/documents/` | Approved HR Role | Issues Offer/LOI/Experience/Relieving letters with custom descriptions, QR URL, SHA-256 & multi-page PDF |
| `GET` | `/api/documents/{id}/` | Owner / Issuing HR / Admin | Shared alias for document inspection |
| `GET` | `/api/documents/{id}/download/` | Owner / Issuing HR / Admin | Streams stored file or dynamically generated multi-page QR PDF certificate |
| `POST` | `/api/documents/{id}/revoke/` | Approved Issuing HR | Revokes an issued document with mandatory audit reason |

### HR & Company Management (`/api/companies/` & `/api/hr/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `POST` | `/api/companies/register/` | Public | Multipart/JSON organization registration + primary HR admin (starts `pending`) |
| `GET` | `/api/companies/status/?query=` | Public | Checks registration audit status by CIN, ID, or tracking ref |
| `GET` / `PATCH` | `/api/companies/me/` | HR Role | Views or updates HR's organization profile |
| `GET` / `PATCH` | `/api/hr/profile/` | HR Role | Views or updates HR administrator's personal profile |
| `GET` | `/api/hr/dashboard/stats/` | HR Role | Returns real database metrics (`total_employees`, `total_documents`, `verified_documents`, `revoked_documents`, `recent_documents`) |
| `GET` / `POST` | `/api/hr/employees/` | Approved HR Role | Searches, filters (`?department=`, `?search=`, `?employment_type=`, `?status=`), and onboards company employees |
| `GET` / `PATCH` / `DELETE` | `/api/hr/employees/{id}/` | Approved HR Role | Inspects, updates, or suspends a company employee |

### Super Admin Oversight (`/api/admin/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` / `PATCH` | `/api/admin/profile/` | Super Admin | Views or updates Super Admin profile and password |
| `GET` | `/api/admin/companies/stats/` | Super Admin | Live DB platform KPIs (`total_companies`, `pending_companies`, `total_hr_users`, `total_employees`, `total_documents`, etc.) |
| `GET` | `/api/admin/companies/` | Super Admin | Paginated company list (`?status=`, `?search=`, `?page=`, `?page_size=`) |
| `GET` | `/api/admin/companies/{id}/` | Super Admin | Detailed company profile and verification documents list |
| `GET` | `/api/admin/companies/{id}/documents/{doc_key}/download/` | Super Admin | Secure download of uploaded company verification files (`incorporation`, `tax_id`, `address_proof`, `hr_authorization`) |
| `POST` | `/api/admin/companies/{id}/approve/` | Super Admin | Approves organization registration (unlocks HR workspace) |
| `POST` | `/api/admin/companies/{id}/reject/` | Super Admin | Rejects organization registration (requires `remarks`) |
| `POST` | `/api/admin/companies/{id}/suspend/` | Super Admin | Suspends an approved organization |
| `POST` | `/api/admin/companies/{id}/reactivate/` | Super Admin | Reactivates a suspended/rejected organization |
| `GET` | `/api/admin/users/` | Super Admin | Paginated user directory (`?role=`, `?status=`, `?search=`, `?page=`) |
| `GET` / `PATCH` | `/api/admin/users/{id}/` | Super Admin | Inspects or updates user account details |
| `POST` | `/api/admin/users/{id}/status/` | Super Admin | Activates or suspends HR / Employee accounts (`{ status }`) |
| `GET` | `/api/admin/documents/` | Super Admin | Lists all issued documents across companies (`?type=`, `?status=`, `?company_id=`, `?search=`, `?page=`) |
| `GET` | `/api/admin/documents/{id}/` | Super Admin | Detailed document metadata and audit logs |
| `POST` | `/api/admin/documents/{id}/verify/` | Super Admin | Verifies SHA-256 cryptographic integrity and logs audit event |
| `POST` | `/api/admin/documents/{id}/revoke/` | Super Admin | Administratively revokes an issued document with `reason` |
| `GET` | `/api/admin/activity-logs/` | Super Admin | Paginated system activity logs (`?action=`, `?target_type=`, `?search=`, `?page=`) |

### Unified Verification, Dashboards & Audit Logs (`/api/verification/`, `/api/dashboard/`, `/api/audit-logs/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/verification/{verification_id}/` | Public | Looks up and verifies an issued document by `verification_id` or `reference_number` |
| `POST` | `/api/verification/verify/` | Public | Verifies `verification_id` against an optional uploaded `document_file` via SHA-256 |
| `GET` | `/api/dashboard/admin/` | Super Admin | Unified Super Admin dashboard KPIs |
| `GET` | `/api/dashboard/hr/` | HR Role | Unified HR company workspace KPIs |
| `GET` | `/api/dashboard/employee/` | Employee Role | Unified Employee credential summary counts |
| `GET` | `/api/audit-logs/` | Super Admin | Paginated audit/activity logs (`?action=`, `?target_type=`, `?search=`) |

### Blockchain Registry & Reissue (`/api/blockchain/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/blockchain/status/` | Public | Connected EVM network, `chain_id`, latest block, signer address & active contract |
| `GET` | `/api/blockchain/transactions/` | Super Admin | Paginated audit history of submitted EVM transactions (`?action=`, `?status=`) |
| `POST` | `/api/blockchain/companies/{id}/authorize/` | Super Admin | Authorizes an approved company on `DocumentRegistry.sol` |
| `POST` | `/api/blockchain/documents/{id}/reissue/` | Approved HR Role | Issues a corrected version on-chain and marks previous version `SUPERSEDED` |
| `GET` | `/api/blockchain/documents/{id}/qr/` | Public | Returns PNG QR code linking to `/verify?id={verification_id}` |
| `GET` | `/api/blockchain/documents/{id}/proof/` | Public | Queries `DocumentRegistry.sol` live verification proof |

---

## 6. Smart Contract Deployment (`DocumentRegistry.sol`)

1. Install backend dependencies (`web3`, `py-solc-x`, `qrcode`) via `pip install -r requirements.txt`.
2. Configure EVM network & backend signer credentials in `backend/.env` (never expose private keys in the React frontend):
   ```env
   BLOCKCHAIN_ENABLED=True
   BLOCKCHAIN_NETWORK=polygon-amoy
   BLOCKCHAIN_CHAIN_ID=80002
   BLOCKCHAIN_RPC_URL=https://rpc-amoy.polygon.technology/
   BLOCKCHAIN_PRIVATE_KEY=0xYOUR_FUNDED_TESTNET_SIGNER_KEY
   ```
   For a local development EVM node, run `npx ganache --port 8545 --chain.chainId 1337` and point `BLOCKCHAIN_RPC_URL=http://127.0.0.1:8545` with `BLOCKCHAIN_CHAIN_ID=1337`.
3. Compile `apps/blockchain/contracts/DocumentRegistry.sol` and deploy:
   ```bash
   python manage.py deploy_contract --network polygon-amoy
   ```
   Save the printed `Contract Address` into `BLOCKCHAIN_CONTRACT_ADDRESS` in `.env` (also persisted in `SmartContractDeployment`).

---

## 7. Running Automated Tests

With MySQL configured and running:

```bash
python manage.py test -v 2
```

For isolated in-memory test execution without a running MySQL server:

```powershell
$env:DB_ENGINE="django.db.backends.sqlite3"
$env:DB_NAME=":memory:"
python manage.py test -v 2
```
