# TrustDoc — Blockchain Employee Document Verification System

> **Verifiable, Tamper-Proof Employment Credentials using Django REST Framework, React (Vite), MySQL 8.0, and Ethereum/Polygon EVM Smart Contracts.**

---

## Table of Contents
1. [Overview & Hybrid Architecture](#1-overview--hybrid-architecture)
2. [Prerequisites](#2-prerequisites)
3. [MySQL Workbench & Database Setup](#3-mysql-workbench--database-setup)
4. [Backend Setup (Django REST Framework)](#4-backend-setup-django-rest-framework)
5. [Blockchain Setup & Smart Contract Deployment](#5-blockchain-setup--smart-contract-deployment)
6. [Frontend Setup (React + Vite)](#6-frontend-setup-react--vite)
7. [Step-by-Step Running Guide](#7-step-by-step-running-guide)
8. [How to See Blockchain Data When a Certificate is Created](#8-how-to-see-blockchain-data-when-a-certificate-is-created)
   - [Method 1: Inside MySQL Workbench](#method-1-inside-mysql-workbench)
   - [Method 2: In the React User Interface](#method-2-in-the-react-user-interface)
   - [Method 3: Via REST API Endpoints](#method-3-via-rest-api-endpoints)
   - [Method 4: In the Local Ganache Terminal or Public Testnet Explorer](#method-4-in-the-local-ganache-terminal-or-public-testnet-explorer)
9. [Verification Statuses Explained](#9-verification-statuses-explained)
10. [Troubleshooting & FAQs](#10-troubleshooting--faqs)

---

## 1. Overview & Hybrid Architecture

TrustDoc uses a secure **Hybrid Architecture: MySQL + Secure Storage + Blockchain**:

* **MySQL Database**: Stores organization, employee, document metadata, audit history, and on-chain transaction records.
* **Secure File Storage**: Stores original multi-page PDF documents generated dynamically with embedded QR codes.
* **Blockchain Ledger (`DocumentRegistry.sol`)**: Stores **strictly non-PII cryptographic proofs** (`SHA-256` document hash, company authorization ref, document type, version, timestamp, and status). **Personal details and full PDFs are never placed on-chain.**
* **Django REST Framework API**: Coordinates authentication, role-based authorization, PDF generation, cryptographic hashing, Web3 transaction signing, and verification.
* **React Frontend**: Clean, responsive portals for Platform Super Admins, Approved HR Managers, Employees, and Public Verifiers.

---

## 2. Prerequisites

Ensure the following tools are installed on your machine:

| Tool | Recommended Version | Check Command |
|---|---|---|
| **Python** | 3.10+ (tested on Python 3.11.9) | `python --version` |
| **Node.js & npm** | Node 18+ (tested on v22) | `node -v` & `npm -v` |
| **MySQL Server** | MySQL 8.0+ | `Get-Service -Name "*mysql*"` |
| **MySQL Workbench** | 8.0+ | Available in Windows Start Menu |

---

## 3. MySQL Workbench & Database Setup

### Database Connection Parameters
Your local MySQL Server service (`MySQL80`) is installed and configured with:

* **Hostname / IP**: `127.0.0.1` (or `localhost`)
* **Port**: `3307` *(Important: Your local MySQL 8.0 instance listens on port `3307`)*
* **Username**: `root`
* **Password**: `root@123`
* **Default Database**: `trustdoc_db`

### Connecting in MySQL Workbench (Step-by-Step)
1. Open **MySQL Workbench**.
2. On the home screen, click the **`+`** icon next to **MySQL Connections**.
3. Fill in the connection settings:
   * **Connection Name**: `TrustDoc MySQL (Local)`
   * **Connection Method**: `Standard (TCP/IP)`
   * **Hostname**: `127.0.0.1`
   * **Port**: `3307`
   * **Username**: `root`
4. Click **Store in Vault...** next to Password, enter `root@123`, and click **OK**.
5. Click **Test Connection**. You will see:
   > *Successfully made the MySQL connection*
6. Click **OK** to save the connection and click on it to open the SQL Editor.

### Initializing the Database in MySQL Workbench
In the SQL query tab, execute:

```sql
-- Create database with UTF-8 character encoding
CREATE DATABASE IF NOT EXISTS trustdoc_db 
CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

-- Confirm database creation
USE trustdoc_db;
SHOW TABLES;
```

---

## 4. Backend Setup (Django REST Framework)

### 1. Open Terminal & Navigate to `backend/`
Open PowerShell or Command Prompt:

```powershell
cd "d:\blockchain emp system\backend"
```

### 2. Install Python Dependencies
Install required packages (Django, DRF, Web3.py, Py-Solc-X, ReportLab, QRCode, PyMySQL, etc.):

```powershell
pip install -r requirements.txt
```

### 3. Configure `.env` File
The file `backend/.env` is already configured for you:

```env
# Django Core Configuration
DJANGO_SECRET_KEY=trustdoc-blockchain-secure-secret-key-2026-prod
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# MySQL Database Configuration
DB_ENGINE=django.db.backends.mysql
DB_NAME=trustdoc_db
DB_USER=root
DB_PASSWORD=root@123
DB_HOST=127.0.0.1
DB_PORT=3307

# Frontend URL
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
FRONTEND_BASE_URL=http://localhost:5173

# Platform Admin Credentials
ADMIN_USERNAME=admin
ADMIN_EMAIL=admin@trustdoc.local
ADMIN_PASSWORD=AdminSecurePassword123

# Blockchain / Web3 Settings
BLOCKCHAIN_ENABLED=True
BLOCKCHAIN_NETWORK=ganache-local
BLOCKCHAIN_CHAIN_ID=1337
BLOCKCHAIN_RPC_URL=http://127.0.0.1:8545
BLOCKCHAIN_PRIVATE_KEY=
BLOCKCHAIN_CONTRACT_ADDRESS=
BLOCKCHAIN_TX_TIMEOUT=120
```

### 4. Run Django Migrations
Create all necessary tables in MySQL (`users`, `companies`, `employee_profiles`, `issued_documents`, `blockchain_transactions`, etc.):

```powershell
python manage.py migrate
```

### 5. Seed the Platform Super Admin
Run the automated command to seed/verify the `admin` account:

```powershell
python manage.py ensure_admin
```
*(Default Super Admin: Username `admin` | Password `AdminSecurePassword123`)*

---

## 5. Blockchain Setup & Smart Contract Deployment

TrustDoc supports both **Local Development EVM (Ganache)** and **Public EVM Testnets (Polygon Amoy)**.

### Option A: Local EVM Blockchain (Fast & Recommended for Development)

1. Open a **new, dedicated PowerShell terminal** and start a local Ganache EVM node:
   ```powershell
   npx ganache --port 8545 --chain.chainId 1337
   ```
2. Ganache will print **10 Available Accounts and Private Keys**.
3. Copy the **Private Key (0)** (the first private key, e.g., `0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d`).
4. Paste it into `backend/.env`:
   ```env
   BLOCKCHAIN_ENABLED=True
   BLOCKCHAIN_NETWORK=ganache-local
   BLOCKCHAIN_CHAIN_ID=1337
   BLOCKCHAIN_RPC_URL=http://127.0.0.1:8545
   BLOCKCHAIN_PRIVATE_KEY=0xYOUR_COPIED_PRIVATE_KEY
   ```
5. In your backend terminal, compile and deploy `DocumentRegistry.sol`:
   ```powershell
   python manage.py deploy_contract --network ganache-local
   ```
6. The command will output:
   ```text
   Deployed DocumentRegistry on ganache-local (chain_id=1337)
     Contract Address: 0x1234567890abcdef...
     Deploy Tx Hash  : 0xabcdef123456...
     Block Number    : 1
     Deployer        : 0x987654...
   ```
7. Copy the printed `Contract Address` into `backend/.env`:
   ```env
   BLOCKCHAIN_CONTRACT_ADDRESS=0x1234567890abcdef...
   ```

### Option B: Polygon Amoy Testnet (Public Testnet)
1. Get free testnet MATIC from the Polygon Faucet: [https://faucet.polygon.technology/](https://faucet.polygon.technology/)
2. Update `backend/.env`:
   ```env
   BLOCKCHAIN_ENABLED=True
   BLOCKCHAIN_NETWORK=polygon-amoy
   BLOCKCHAIN_CHAIN_ID=80002
   BLOCKCHAIN_RPC_URL=https://rpc-amoy.polygon.technology/
   BLOCKCHAIN_PRIVATE_KEY=0xYOUR_METAMASK_OR_TESTNET_PRIVATE_KEY
   ```
3. Deploy the contract:
   ```powershell
   python manage.py deploy_contract --network polygon-amoy
   ```
4. Copy the resulting `Contract Address` into `BLOCKCHAIN_CONTRACT_ADDRESS`.

---

## 6. Frontend Setup (React + Vite)

1. Open a new terminal and navigate to `Frontend/`:
   ```powershell
   cd "d:\blockchain emp system\Frontend"
   ```
2. Install Node dependencies:
   ```powershell
   npm install
   ```
3. Start the Vite development server:
   ```powershell
   npm run dev
   ```
4. The React application will be live at:
   👉 **[http://localhost:5173](http://localhost:5173)**

---

## 7. Step-by-Step Running Guide

To run the complete system, keep 3 terminals running:

### Terminal 1: Local Blockchain (Ganache)
```powershell
npx ganache --port 8545 --chain.chainId 1337
```

### Terminal 2: Django REST Framework Backend
```powershell
cd "d:\blockchain emp system\backend"
python manage.py runserver 0.0.0.0:8000
```
Backend API will be running at 👉 **[http://localhost:8000](http://localhost:8000)**

### Terminal 3: React Frontend
```powershell
cd "d:\blockchain emp system\Frontend"
npm run dev
```
Frontend will be running at 👉 **[http://localhost:5173](http://localhost:5173)**

---

## 8. How to See Blockchain Data When a Certificate is Created

When an HR administrator creates an Offer Letter, LOI, Experience Letter, or Relieving Letter:
1. **PDF Generation**: The backend generates a multi-page PDF certificate with an embedded verification QR code.
2. **Cryptographic Fingerprint**: The backend calculates the exact `SHA-256` hash of the generated PDF bytes.
3. **Smart Contract Registration**: The backend signs an EVM transaction calling `DocumentRegistry.registerDocument()`.
4. **On-Chain Confirmation**: Once the transaction is mined into a block, the transaction hash, block number, and contract address are anchored into the database.

Here are the 4 ways you can inspect this blockchain data:

---

### Method 1: Inside MySQL Workbench

Open **MySQL Workbench**, open the `trustdoc_db` schema, and run these queries:

#### 1. Inspect Issued Documents and their Blockchain Anchors:
```sql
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
```
* **`file_hash`**: The exact 64-character SHA-256 fingerprint of the PDF.
* **`transaction_hash`**: The real Ethereum/Polygon transaction hash (starts with `0x`).
* **`block_number`**: The exact block number where this credential was mined.
* **`contract_address`**: The `DocumentRegistry.sol` contract holding the proof.
* **`blockchain_status`**: Shows `confirmed` once the transaction receipt is validated.

#### 2. Inspect the Real-Time Blockchain Transactions Ledger:
```sql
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
```
* Shows the audit trail of every `deploy`, `authorize_company`, `register_document`, `reissue_document`, or `revoke_document` transaction, including gas used and block confirmations.

#### 3. Inspect Active Smart Contract Deployment:
```sql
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

---

### Method 2: In the React User Interface

1. **HR Portal — Issued Documents Ledger (`/hr/documents`)**:
   * Navigate to the HR dashboard and open **Issued Documents**.
   * You will see the document's **Verification ID** (`VC-2026-XXXXXX`), recipient name, document type, and **Verified on Blockchain** status badge.
   * Click **View** to inspect the full certificate.
   * At the bottom of the certificate is the **Blockchain Verification Metadata Box** displaying the `Verification ID`, `Transaction Hash`, `File SHA-256`, and online verification URL.

2. **Employee Portal — Document Details (`/employee/documents/:id`)**:
   * Log in as the recipient employee.
   * Click **View Document**.
   * The sidebar and certificate footer present the tamper-proof ledger metadata:
     * Verification ID
     * Transaction Hash (`0x...`)
     * SHA-256 Document Hash
     * QR Code linked to the verification ledger

3. **Public Verification Page (`/verify?id=...`)**:
   * Open [http://localhost:5173/verify](http://localhost:5173/verify).
   * Enter the **Verification ID** (e.g., `VC-2026-XXXXXX`) or scan the QR code with any phone camera.
   * **Optional File Integrity Check**: Upload the employee's received PDF. The browser and backend will compute the SHA-256 checksum and verify it against the smart contract.
   * The portal queries the smart contract in real-time and displays:
     * **Verification Status**: `VERIFIED`
     * **Cryptographic Proof Metadata**:
       * `blockchainHash`: Registered on-chain hash
       * `checkedPdfHash`: Computed hash of uploaded file (`MATCH`)
       * `issuerAuthorization`: `Valid`
       * `onChainStatus`: `ACTIVE`
       * `txHash`: Transaction hash and block number
       * `contract`: Deployed contract address and network

---

### Method 3: Via REST API Endpoints

You can inspect the live smart contract state directly using `curl` or your browser:

#### 1. Live Smart Contract Proof for a Document:
```bash
curl http://localhost:8000/api/blockchain/documents/<VERIFICATION_ID>/proof/
```
**Example Response from Smart Contract:**
```json
{
  "verification_id": "VC-2026-A1B2C3",
  "verification_status": "VERIFIED",
  "is_authentic": true,
  "blockchain_verified": true,
  "hash_matches": true,
  "issuer_authorized": true,
  "onchain_status": "ACTIVE",
  "original_blockchain_hash": "6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b",
  "transaction_hash": "0x5c8b2b7f2cf03cae5fdb7496f8efff494a6cdd0697d2a46e058fa867716c484b",
  "block_number": 12,
  "contract_address": "0xeC1e0B1464C9550193dCB2BF6aa55688D9f53357",
  "blockchain_network": "ganache-local"
}
```

#### 2. QR Code Image Endpoint:
```text
http://localhost:8000/api/blockchain/documents/<VERIFICATION_ID>/qr/
```
Returns a high-resolution PNG QR code pointing directly to the public verification portal.

#### 3. Blockchain Diagnostic Status:
```bash
curl http://localhost:8000/api/blockchain/status/
```
Shows connection status, block height, active contract address, and network name.

---

### Method 4: In the Local Ganache Terminal or Public Testnet Explorer

1. **In the Ganache Terminal**:
   Whenever a certificate is issued or reissued, the Ganache terminal will output live transaction mining logs:
   ```text
   eth_sendRawTransaction
     Transaction: 0x5c8b2b7f2cf03cae5fdb7496f8efff494a6cdd0697d2a46e058fa867716c484b
     Gas usage: 142850
     Block Number: 12
     Block Hash: 0x98127398127391823...
   ```

2. **On Polygon Amoy Testnet**:
   If deployed to Polygon Amoy, visit the PolygonScan explorer:
   👉 **[https://amoy.polygonscan.com/](https://amoy.polygonscan.com/)**
   * Paste the `transaction_hash` or `contract_address` in the search bar.
   * You can inspect the mined block, gas fee, timestamp, and the contract's verified transactions!

---

## 9. Verification Statuses Explained

TrustDoc's verification engine enforces strict cryptographic rules:

| Status | Condition | Meaning |
|---|---|---|
| **`VERIFIED`** | Hash matches + Issuer authorized + Active on-chain | Authentic document, genuine issuer, zero tampering. |
| **`DOCUMENT MODIFIED`** | Uploaded PDF hash does not match blockchain hash | The PDF was edited or altered after issuance. |
| **`REVOKED`** | Issuer revoked credential on blockchain | The issuing organization has officially cancelled this letter. |
| **`SUPERSEDED`** | A newer corrected version was reissued | An updated version exists (previous version is archived). |
| **`ISSUER UNVERIFIED`** | Company suspended or wallet not authorized | The issuing organization is not approved on TrustDoc. |
| **`DOCUMENT NOT FOUND`** | Verification ID does not exist on-chain | Fake document or unregistered verification ID. |
| **`SERVICE UNAVAILABLE`** | Blockchain RPC node is unreachable | Verification cannot be completed safely without live proof. |

---

## 10. Troubleshooting & FAQs

### Q1: Why is MySQL connecting on port 3307 instead of 3306?
Your system's MySQL 8.0 Windows service (`MySQL80`) is bound to port `3307` (with port `33060` for X-Protocol). Both `backend/.env` and your MySQL Workbench connection are configured to port `3307` with user `root` and password `root@123`.

### Q2: What if Ganache is restarted?
If you restart Ganache, its in-memory blockchain state resets. Simply re-run:
```powershell
python manage.py deploy_contract --network ganache-local
```
and update the new contract address in `backend/.env`.

### Q3: How do I run all automated tests?
Run the full test suite (34 comprehensive unit and live EVM tests):
```powershell
cd "d:\blockchain emp system\backend"
$env:DB_ENGINE="django.db.backends.sqlite3"; $env:DB_NAME=":memory:"; python manage.py test -v 2
```

---

## License & Credits
Developed for the **TrustDoc Blockchain Employee Document Verification System**. Built with React, Django REST Framework, ReportLab, Web3.py, and Solidity.

