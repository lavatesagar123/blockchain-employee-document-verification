# TrustDoc — Blockchain Employee Document Verification System

> **Verifiable, tamper-proof employment credentials built with Django REST Framework, React (Vite), MySQL 8.0, and Ethereum/Polygon EVM smart contracts (`DocumentRegistry.sol`).**

---

## Table of Contents

1. [Project Overview & Hybrid Architecture](#1-project-overview--hybrid-architecture)
2. [Directory Structure](#2-directory-structure)
3. [Key Features & Roles](#3-key-features--roles)
4. [Prerequisites](#4-prerequisites)
5. [MySQL Workbench & Database Setup](#5-mysql-workbench--database-setup)
6. [Backend Setup (Django REST Framework)](#6-backend-setup-django-rest-framework)
7. [Blockchain Setup & Smart Contract Deployment](#7-blockchain-setup--smart-contract-deployment)
8. [Frontend Setup (React + Vite)](#8-frontend-setup-react--vite)
9. [Running the Complete Project](#9-running-the-complete-project)
10. [How to View Blockchain Data](#10-how-to-view-blockchain-data)
11. [REST API Reference](#11-rest-api-reference)
12. [Verification Statuses Explained](#12-verification-statuses-explained)
13. [Running Automated Tests](#13-running-automated-tests)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Project Overview & Hybrid Architecture

TrustDoc prevents fake or altered employment documents (Offer Letters, Letters of Intent, Experience Letters, and Relieving Letters) using a **hybrid architecture: MySQL + Secure File Storage + Blockchain**:

- **MySQL 8.0**: Stores users, companies, employee profiles, document metadata, audit logs, and blockchain transaction receipts.
- **Secure File Storage**: Stores generated multi-page PDF documents with embedded QR verification codes.
- **Blockchain (`DocumentRegistry.sol`)**: Stores **only non-PII cryptographic proofs** (`SHA-256` PDF hash, issuer wallet/company reference, document type, version, timestamp, and status). Full PDFs and employee personal details are never written on-chain.
- **Django REST Framework**: Handles JWT authentication, RBAC permissions, PDF generation, SHA-256 hashing, Web3 transaction signing, and external verification.
- **React (Vite)**: Provides separate portals for **Super Admin**, **HR Administrator**, **Employee**, and **Public Verification**.

### Document Lifecycle

```text
Company Registration -> Super Admin Approval & Blockchain Authorization
-> HR Document Creation -> Dynamic Multi-Page PDF + QR Code Generation
-> SHA-256 Hash Calculation -> Smart Contract Registration (DocumentRegistry.sol)
-> Transaction Confirmation Saved in MySQL -> External Public Verification
```

### Reissue & Immutability

When an HR manager corrects an already-issued document:
- A new PDF and SHA-256 hash are generated.
- The corrected document is registered on-chain as a **new version**.
- Previous blockchain proofs are preserved and marked `SUPERSEDED` (never overwritten).

---

## 2. Directory Structure

```text
blockchain emp system/
├── README.md
├── Frontend/                  # React + Vite application
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── services/
│   ├── .env.example
│   └── package.json
└── backend/                   # Unified Django REST Framework API
    ├── manage.py
    ├── requirements.txt
    ├── .env.example
    ├── config/
    │   ├── settings.py        # Environment-driven Django, DRF, JWT, CORS & MySQL config
    │   ├── urls.py            # Root API routing
    │   └── wsgi.py
    └── apps/
        ├── common/            # Shared base models, RBAC permissions, pagination, exceptions & utils
        ├── accounts/          # Custom User model, JWT auth, AuthService, management commands
        ├── companies/         # Company registration, status check, profile & document moderation
        ├── employees/         # Company & EmployeeProfile models, registration & profile APIs
        ├── documents/         # IssuedDocument, audit logs, issuance, revocation & QR PDFs
        ├── verification/      # Public & admin SHA-256 verification service and endpoints
        ├── blockchain/        # DocumentRegistry.sol, Web3.py signing, hashing & QR services
        ├── audit_logs/        # Shared AuditLogService & ActivityLog query endpoints
        ├── dashboard/         # Unified KPI endpoints for Admin, HR & Employee
        ├── hr/                # HRProfile, HR workspace profile & employee directory
        ├── admin_panel/       # Super Admin profile, user lifecycle & oversight APIs
        └── superadmin/        # ActivityLog model/migrations + backward-compatible re-exports
```

---

## 3. Key Features & Roles

| Role | Capabilities |
|---|---|
| **Super Admin** | Approve/reject/suspend/reactivate companies, inspect uploaded company verification docs, authorize companies on blockchain, manage HR/employee accounts, verify/revoke any document, view audit logs & blockchain transactions. |
| **HR Administrator** | Manage HR & company profile, register/search/filter employees, issue Offer Letters / LOIs / Experience Letters / Relieving Letters with custom descriptions & dynamic multi-page QR PDFs, reissue corrected versions, revoke documents, view dashboard stats. |
| **Employee** | Authenticate via Email, Username, or Employee ID; view & update profile; browse issued documents with verification details; securely download PDFs. |
| **Public Verifier** | Open `/verify`, enter Verification ID or scan QR code, optionally upload a PDF for SHA-256 integrity comparison against live smart contract proof. |

---

## 4. Prerequisites

| Tool | Recommended Version | Verification Command |
|---|---|---|
| **Python** | 3.10+ (tested on 3.11.9) | `python --version` |
| **Node.js & npm** | Node 18+ (tested on v22) | `node -v` / `npm -v` |
| **MySQL Server** | MySQL 8.0+ | `Get-Service -Name "*mysql*"` |
| **MySQL Workbench** | 8.0+ | Windows Start Menu |

---

## 5. MySQL Workbench & Database Setup

### Connection Parameters

| Setting | Value |
|---|---|
| **Hostname** | `127.0.0.1` |
| **Port** | `3307` *(local MySQL80 port in this environment; use `3306` if your MySQL runs on the default port)* |
| **Username** | `root` |
| **Password** | Your MySQL `root` password (configured in `backend/.env`) |
| **Database** | `trustdoc_db` |

### Connect in MySQL Workbench

1. Open **MySQL Workbench**.
2. Click **`+`** next to **MySQL Connections**.
3. Enter:
   - **Connection Name**: `TrustDoc MySQL`
   - **Connection Method**: `Standard (TCP/IP)`
   - **Hostname**: `127.0.0.1`
   - **Port**: `3307`
   - **Username**: `root`
4. Click **Store in Vault...** and enter your MySQL password.
5. Click **Test Connection** -> **OK**.
6. Open the connection and run:
   ```sql
   CREATE DATABASE IF NOT EXISTS trustdoc_db
   CHARACTER SET utf8mb4
   COLLATE utf8mb4_unicode_ci;

   USE trustdoc_db;
   SHOW TABLES;
   ```

---

## 6. Backend Setup (Django REST Framework)

1. Navigate to `backend/`:
   ```powershell
   cd "d:\blockchain emp system\backend"
   ```

2. (Optional) Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install Python dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

4. Configure `backend/.env` (copy from `backend/.env.example` if creating fresh):
   ```env
   DJANGO_SECRET_KEY=<your-strong-secret-key>
   DJANGO_DEBUG=True
   DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

   DB_ENGINE=django.db.backends.mysql
   DB_NAME=trustdoc_db
   DB_USER=root
   DB_PASSWORD=<your-mysql-password>
   DB_HOST=127.0.0.1
   DB_PORT=3307

   CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
   FRONTEND_BASE_URL=http://localhost:5173

   ADMIN_USERNAME=admin
   ADMIN_EMAIL=admin@trustdoc.local
   ADMIN_PASSWORD=<your-admin-password>

   BLOCKCHAIN_ENABLED=True
   BLOCKCHAIN_NETWORK=ganache-local
   BLOCKCHAIN_CHAIN_ID=1337
   BLOCKCHAIN_RPC_URL=http://127.0.0.1:8545
   BLOCKCHAIN_PRIVATE_KEY=<your-ganache-or-testnet-private-key>
   BLOCKCHAIN_CONTRACT_ADDRESS=<deployed-contract-address>
   BLOCKCHAIN_TX_TIMEOUT=120
   ```

5. Run database migrations:
   ```powershell
   python manage.py migrate
   ```

6. Provision accounts (no credentials are hardcoded in code):
   - **Super Admin** (reads `ADMIN_USERNAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` from `.env`):
     ```powershell
     python manage.py ensure_admin
     ```
   - **HR & Employee accounts** (accepts CLI flags or env vars; generates random secure passwords if omitted):
     ```powershell
     python manage.py seed_demo_accounts --hr-email="hr@trustdoc.local" --emp-email="emp@trustdoc.local"
     ```

---

## 7. Blockchain Setup & Smart Contract Deployment

> **Security Rule**: Never place blockchain private keys in React frontend code. Keep keys and RPC URLs strictly in `backend/.env`.

### Option A: Local Development Blockchain (Ganache)

1. Start Ganache in a dedicated terminal:
   ```powershell
   npx ganache --port 8545 --chain.chainId 1337
   ```
2. Copy **Private Key (0)** printed by Ganache into `BLOCKCHAIN_PRIVATE_KEY` in `backend/.env`.
3. In the backend terminal, compile and deploy `DocumentRegistry.sol`:
   ```powershell
   cd "d:\blockchain emp system\backend"
   python manage.py deploy_contract --network ganache-local
   ```
4. Copy the printed `Contract Address` into `BLOCKCHAIN_CONTRACT_ADDRESS` in `backend/.env`.

### Option B: Polygon Amoy Public Testnet

1. Fund a testnet wallet via [https://faucet.polygon.technology/](https://faucet.polygon.technology/).
2. Update `backend/.env`:
   ```env
   BLOCKCHAIN_ENABLED=True
   BLOCKCHAIN_NETWORK=polygon-amoy
   BLOCKCHAIN_CHAIN_ID=80002
   BLOCKCHAIN_RPC_URL=https://rpc-amoy.polygon.technology/
   BLOCKCHAIN_PRIVATE_KEY=<your-testnet-private-key>
   ```
3. Deploy the contract:
   ```powershell
   python manage.py deploy_contract --network polygon-amoy
   ```
4. Set `BLOCKCHAIN_CONTRACT_ADDRESS` in `backend/.env` to the deployed address.

---

## 8. Frontend Setup (React + Vite)

1. Navigate to `Frontend/`:
   ```powershell
   cd "d:\blockchain emp system\Frontend"
   ```

2. Install dependencies:
   ```powershell
   npm install
   ```

3. (Optional) Configure `Frontend/.env` from `Frontend/.env.example` if overriding the API base URL.

4. Start the development server:
   ```powershell
   npm run dev
   ```

5. Build for production:
   ```powershell
   npm run build
   ```

---

## 9. Running the Complete Project

Keep **3 terminals** open:

| Terminal | Command | URL |
|---|---|---|
| **1. Blockchain (Ganache)** | `npx ganache --port 8545 --chain.chainId 1337` | `http://127.0.0.1:8545` |
| **2. Backend (Django)** | `cd "d:\blockchain emp system\backend"; python manage.py runserver 0.0.0.0:8000` | `http://127.0.0.1:8000/api/` |
| **3. Frontend (Vite)** | `cd "d:\blockchain emp system\Frontend"; npm run dev` | `http://localhost:5173` |

---

## 10. How to View Blockchain Data

### A. In MySQL Workbench

```sql
-- Issued documents and their blockchain anchors
SELECT
    verification_id,
    recipient_name,
    document_type,
    status,
    blockchain_status,
    file_hash,
    transaction_hash,
    block_number,
    contract_address,
    issuer_wallet_address,
    blockchain_registered_at
FROM trustdoc_db.issued_documents
ORDER BY created_at DESC;

-- All submitted blockchain transactions
SELECT
    id,
    action,
    status,
    tx_hash,
    block_number,
    gas_used,
    signer_address,
    contract_address,
    created_at
FROM trustdoc_db.blockchain_transactions
ORDER BY id DESC;

-- Active smart contract deployment
SELECT
    contract_name,
    network,
    chain_id,
    contract_address,
    deploy_tx_hash,
    block_number,
    deployer_address,
    is_active
FROM trustdoc_db.blockchain_contract_deployments;
```

### B. In the React UI

- **HR Portal (`/hr/documents`)**: Lists issued documents with Verification ID, blockchain status badge, and transaction proof footer.
- **Employee Portal (`/employee/documents/:id`)**: Shows Verification ID, Transaction Hash, SHA-256 hash, and QR code.
- **Public Verification Portal (`/verify`)**: Enter a Verification ID (or scan QR) and optionally upload a PDF to verify authenticity live against the smart contract.

### C. Via REST API

```bash
# Blockchain connection & active contract status
curl http://localhost:8000/api/blockchain/status/

# Live smart contract proof for a document
curl http://localhost:8000/api/blockchain/documents/<VERIFICATION_ID>/proof/

# QR Code PNG image
http://localhost:8000/api/blockchain/documents/<VERIFICATION_ID>/qr/
```

### D. In Ganache Terminal / Block Explorer

- **Local Ganache**: Watch the Ganache terminal for `eth_sendRawTransaction`, transaction hash, gas usage, and block number whenever a document is issued, reissued, or revoked.
- **Polygon Amoy**: Paste the `transaction_hash` or `contract_address` into [https://amoy.polygonscan.com/](https://amoy.polygonscan.com/).

---

## 11. REST API Reference

### Authentication (`/api/auth/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `POST` | `/api/auth/login/` | Public | Login via email, username, or `employee_id`; returns JWT tokens + user payload |
| `POST` | `/api/auth/logout/` | Authenticated | Blacklists refresh token (`204 No Content`) |
| `POST` | `/api/auth/refresh/` | Public | Refreshes JWT access token |
| `GET` | `/api/auth/me/` | Authenticated | Returns current user and role profile |

### Employee (`/api/employees/` & `/api/employee/documents/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `POST` | `/api/employees/register/` | Public | Self-registers employee account + profile |
| `GET` / `PATCH` / `PUT` | `/api/employees/me/` | Employee | View or update own employee profile |
| `GET` | `/api/employee/documents/` | Employee | List own issued documents (`?type=`, `?status=`, `?search=`) |
| `GET` | `/api/employee/documents/{id}/` | Owner / HR / Admin | View document details |
| `GET` | `/api/employee/documents/{id}/download/` | Owner / HR / Admin | Secure PDF download |

### Documents, HR & Companies (`/api/documents/`, `/api/hr/`, `/api/companies/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` / `POST` | `/api/documents/` | Approved HR | List company documents or issue new Offer/LOI/Experience/Relieving letter |
| `GET` | `/api/documents/{id}/` | Owner / HR / Admin | View document metadata |
| `GET` | `/api/documents/{id}/download/` | Owner / HR / Admin | Download stored or dynamically generated QR PDF |
| `POST` | `/api/documents/{id}/revoke/` | Approved Issuing HR | Revoke an issued document with reason |
| `POST` | `/api/companies/register/` | Public | Register a new company + primary HR admin (`pending`) |
| `GET` | `/api/companies/status/?query=` | Public | Check company registration status |
| `GET` / `PATCH` | `/api/companies/me/` | HR | View or update company profile |
| `GET` / `PATCH` | `/api/hr/profile/` | HR | View or update HR personal profile |
| `GET` | `/api/hr/dashboard/stats/` | HR | Real DB HR dashboard metrics |
| `GET` / `POST` | `/api/hr/employees/` | Approved HR | Directory, search, filter & onboard employees |
| `GET` / `PATCH` / `DELETE` | `/api/hr/employees/{id}/` | Approved HR | Inspect, update, or suspend employee |

### Super Admin (`/api/admin/`)
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` / `PATCH` | `/api/admin/profile/` | Super Admin | View/update admin profile |
| `GET` | `/api/admin/companies/stats/` | Super Admin | Platform KPIs |
| `GET` | `/api/admin/companies/` | Super Admin | Paginated company list (`?status=`, `?search=`) |
| `GET` | `/api/admin/companies/{id}/` | Super Admin | Company details & verification docs |
| `GET` | `/api/admin/companies/{id}/documents/{doc_key}/download/` | Super Admin | Download company verification file |
| `POST` | `/api/admin/companies/{id}/approve/` | Super Admin | Approve company |
| `POST` | `/api/admin/companies/{id}/reject/` | Super Admin | Reject company (`remarks` required) |
| `POST` | `/api/admin/companies/{id}/suspend/` | Super Admin | Suspend company |
| `POST` | `/api/admin/companies/{id}/reactivate/` | Super Admin | Reactivate company |
| `GET` | `/api/admin/users/` | Super Admin | Paginated user directory (`?role=`, `?status=`, `?search=`) |
| `GET` / `PATCH` | `/api/admin/users/{id}/` | Super Admin | View/update user |
| `POST` | `/api/admin/users/{id}/status/` | Super Admin | Activate/suspend user |
| `GET` | `/api/admin/documents/` | Super Admin | All issued documents across companies |
| `GET` | `/api/admin/documents/{id}/` | Super Admin | Document details & audit logs |
| `POST` | `/api/admin/documents/{id}/verify/` | Super Admin | Verify SHA-256 integrity |
| `POST` | `/api/admin/documents/{id}/revoke/` | Super Admin | Revoke document with reason |
| `GET` | `/api/admin/activity-logs/` | Super Admin | Paginated system activity logs |

### Verification, Blockchain, Dashboards & Audit Logs
| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/verification/{verification_id}/` | Public | Verify by `verification_id` or `reference_number` |
| `POST` | `/api/verification/verify/` | Public | Verify `verification_id` against uploaded PDF via SHA-256 |
| `GET` | `/api/blockchain/status/` | Public | EVM network, chain ID, block height & contract address |
| `GET` | `/api/blockchain/transactions/` | Super Admin | Paginated EVM transaction history |
| `POST` | `/api/blockchain/companies/{id}/authorize/` | Super Admin | Authorize company on `DocumentRegistry.sol` |
| `POST` | `/api/blockchain/documents/{id}/reissue/` | Approved HR | Reissue corrected version on-chain (`SUPERSEDED` old version) |
| `GET` | `/api/blockchain/documents/{id}/qr/` | Public | PNG QR code linking to `/verify?id=...` |
| `GET` | `/api/blockchain/documents/{id}/proof/` | Public | Live smart contract proof |
| `GET` | `/api/dashboard/admin/` \| `/hr/` \| `/employee/` | Role-scoped | Unified dashboard KPIs |
| `GET` | `/api/audit-logs/` | Super Admin | Paginated audit logs |

---

## 12. Verification Statuses Explained

| Status | Condition | Meaning |
|---|---|---|
| `VERIFIED` | Hash matches + issuer authorized + active on-chain | Authentic, unmodified document from an authorized issuer. |
| `DOCUMENT MODIFIED` | Uploaded PDF hash != on-chain hash | PDF was altered after issuance. |
| `REVOKED` | Revoked on-chain by issuer/admin | Document has been officially cancelled. |
| `SUPERSEDED` | Newer version registered on-chain | Corrected version exists; previous proof preserved. |
| `ISSUER UNVERIFIED` | Company suspended or wallet not authorized | Issuing organization is not authorized. |
| `DOCUMENT NOT FOUND` | Verification ID missing on-chain | Unregistered or invalid Verification ID. |
| `SERVICE UNAVAILABLE` | Blockchain RPC node unreachable | Live proof check could not be completed. |

---

## 13. Running Automated Tests

With MySQL running:
```powershell
cd "d:\blockchain emp system\backend"
python manage.py test -v 2
```

Using isolated in-memory SQLite (no MySQL required):
```powershell
cd "d:\blockchain emp system\backend"
$env:DB_ENGINE="django.db.backends.sqlite3"
$env:DB_NAME=":memory:"
python manage.py test -v 2
```

---

## 14. Troubleshooting

- **MySQL connection refused on `3306`**: This environment's `MySQL80` service listens on port `3307`. Ensure `DB_PORT=3307` in `backend/.env` and MySQL Workbench.
- **Ganache restarted**: Local Ganache chains are in-memory by default. Re-run `python manage.py deploy_contract --network ganache-local` and update `BLOCKCHAIN_CONTRACT_ADDRESS` in `backend/.env`.
- **Missing `README.md` in git**: Ensure `backend/.gitignore` does not ignore `README.md`.
- **Auth errors on seeding**: `ensure_admin` requires `ADMIN_PASSWORD` in `.env` or environment variables. `seed_demo_accounts` accepts `--hr-password` / `--emp-password` flags or generates secure passwords at runtime.
