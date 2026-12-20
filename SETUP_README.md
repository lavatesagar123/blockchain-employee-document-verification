# TrustDoc — Setup & Run Instructions

---

## Step 1: Connect MySQL Workbench

1. Open **MySQL Workbench**.
2. Click **"+"** next to **MySQL Connections**.
3. Set the connection parameters:
   - **Connection Name**: `TrustDoc MySQL`
   - **Hostname**: `127.0.0.1`
   - **Port**: `3307`
   - **Username**: `DBusername`
   - **Password**: Click **Store in Vault...** and enter `DBpassword`
4. Click **Test Connection**, then click **OK**.
5. Double-click the connection to open the query editor.
6. Verify database schema:
   ```sql
   USE trustdoc_db;
   SHOW TABLES;
   ```

---

## Step 2: Start Local Blockchain (Ganache)

1. Open a new terminal.
2. Run Ganache on port `8545` with network ID `5777`:
   ```bash
   npx ganache --port 8545 --networkId 5777 --deterministic
   ```
   *(Keep this terminal running)*

---

## Step 3: Setup & Start Backend

1. Open a new terminal and navigate to `backend`:
   ```bash
   cd "d:\blockchain emp system\backend"
   ```

2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Verify environment configuration in `backend/.env`:
   ```ini
   DB_NAME=trustdoc_db
   DB_USER=DBusername
   DB_PASSWORD=DBpassword
   DB_HOST=127.0.0
   DB_PORT=33
   BLOCKCHAIN_ENABLED=true
   BLOCKCHAIN_PROVIDER_URL=http://127.0.0.1:8545
   ```

4. Apply database migrations:
   ```bash
   python manage.py migrate
   ```

5. (Optional) Re-seed Super Admin, HR, or Employee accounts if needed:
   ```bash
   python manage.py ensure_admin
   python manage.py seed_demo_accounts --hr-email="--emmail="
   ```

6. Start Django REST API server:
   ```bash
   python manage.py runserver 127.0.0.1:8000
   ```
   *(Keep this terminal running)*

---

## Step 4: Setup & Start Frontend

1. Open a new terminal and navigate to `Frontend`:
   ```bash
   cd "d:\blockchain emp system\Frontend"
   ```

2. Install npm packages:
   ```bash
   npm install
   ```

3. Start Vite development server:
   ```bash
   npm run dev
   ```

4. Open your browser at:
   - App URL: `http://localhost:5173`
   - Backend API: `http://127.0.0.1:8000/api/`

---

## Step 5: How to View Blockchain Data

### A. In Ganache Terminal
When HR issues a certificate or letter:
1. Watch the Ganache terminal output.
2. You will see an `eth_sendRawTransaction` or `eth_sendTransaction` log with the mined transaction hash and block number.

### B. In MySQL Workbench
Run the query to see the on-chain hash and transaction receipt:
```sql
SELECT 
    d.document_id,
    d.title,
    d.document_type,
    d.blockchain_hash,
    b.tx_hash,
    b.block_number,
    b.status,
    b.created_at
FROM documents d
LEFT JOIN blockchain_records b ON d.id = b.document_id
ORDER BY d.id DESC;
```

### C. In Public Verification Portal
1. Copy the `document_id` (e.g. `DOC-2026-XXXX`).
2. Navigate to `http://localhost:5173/verify`.
3. Paste the verification ID or upload the issued PDF to see instant on-chain verification proof.

