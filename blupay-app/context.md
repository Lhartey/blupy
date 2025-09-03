### Project: BluPay Withdrawal + Transaction Monitoring System

This project is a FastAPI-based microservice designed to handle wallet withdrawals through BluPay's payment gateway. It is built to be robust, reliable, and easily integrable with other applications.

---

### Core Features & Architecture

*   **Atomic Withdrawals**: The system guarantees that funds are reserved in our database *before* any external API call is made. This is achieved by starting a database transaction, locking the user's wallet row, debiting the amount, and creating a `PENDING` transaction record—all as a single, atomic operation. This prevents data loss and inconsistent states if the external API call fails.

*   **Idempotency**: Every withdrawal request to BluPay includes a unique idempotency key (`X-IDEMPOTENCY-KEY`) generated from our internal transaction ID. This allows for safe retries of API requests without the risk of creating duplicate transactions.

*   **Background Status Polling**: Since we are not using webhooks, a background service powered by `APScheduler` runs periodically. It queries our database for any transactions stuck in the `PENDING` state.

*   **Automated Reconciliation**: The polling service checks the status of each pending transaction with BluPay's API.
    *   If a transaction `SUCCEEDED`, its status is updated in our database.
    *   If a transaction `FAILED`, the service initiates an atomic refund to the user's wallet and updates the status accordingly.

*   **Modular & Asynchronous Design**:
    *   **Layers**: The code is cleanly separated into `routes`, `services`, `crud`, and `utils` layers.
    *   **Async**: The entire stack is asynchronous, using `FastAPI`, `httpx`, `SQLAlchemy (asyncio)`, and `redis.asyncio` to ensure high performance and non-blocking I/O.

---

### Key Flows

1.  **Withdrawal Request Flow (`POST /api/v1/wallets/{wallet_id}/withdraw`)**
    1.  The `cashout_service` initiates a database transaction.
    2.  It debits the user's wallet and creates a `PENDING` transaction record.
    3.  The database transaction is committed.
    4.  The service calls the BluPay `/transactions/cashout` endpoint.
    5.  It saves the `transactionReference` returned by BluPay to our database record for future polling.
    6.  A `202 Accepted` response is returned to the client with the pending transaction details.

2.  **Polling Service Flow (Runs every minute)**
    1.  The service queries the database for all transactions with `status = PENDING`.
    2.  For each transaction, it calls BluPay's `GET /transactions/{transactionReference}` endpoint.
    3.  Based on the response (`successful`, `failed`, `pending`), it updates the transaction status in our database, issuing a refund if necessary.