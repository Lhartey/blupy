from fastapi import APIRouter, Request, HTTPException
from app.config import settings
from app.blupay_client import BluPayClient
from app.db import AsyncSessionLocal
from app.models import WebhookLog, Transaction, TxStatus
import json
from app.models import TxType


router = APIRouter()
client = BluPayClient()

@router.post("/blupay")
async def blupay_webhook(request: Request):
    raw = await request.body()
    headers = dict(request.headers)
    try:
        payload = await request.json()
    except Exception:
        payload = None

    # log webhook
    async with AsyncSessionLocal() as session:
        log = WebhookLog(payload=json.dumps(payload) if payload else raw.decode('utf-8', errors='ignore'), headers=json.dumps(headers))
        session.add(log)
        await session.commit()
        await session.refresh(log)

    # Basic verification: try to obtain transactionReference from payload
    tx_ref = None
    if payload:
        # attempt common paths
        tx_ref = payload.get('data', {}).get('transactionReference') or payload.get('transactionReference') or payload.get('transaction_id')

    if not tx_ref:
        # cannot verify without reference; return 400
        raise HTTPException(status_code=400, detail="no transaction reference in webhook payload")

    # fetch authoritative transaction data from BluPay
    try:
        fetched = await client.fetch_transaction(tx_ref)
    except Exception as e:
        # if fetch fails, respond 202 to let provider retry
        return {"status": "deferred", "detail": f"fetch failed: {str(e)}"}

    # fetched expected structure: ensure success
    fetched_status = fetched.get('data', {}).get('transactionStatus') if isinstance(fetched, dict) else None

    # Find our DB transaction by provider_ref or match by idempotency if provided in payload
    provider_ref = tx_ref
    internal_txn = None
    async with AsyncSessionLocal() as session:
        # try provider_ref match
        res = await session.exec(Transaction.__table__.select().where(Transaction.provider_ref == provider_ref))
        row = res.first()
        if row:
            internal_txn = row[0]
        else:
            # try to match idempotency if payload contains your reference
            my_ref = payload.get('your_reference') if payload else None
            if my_ref:
                res2 = await session.exec(Transaction.__table__.select().where(Transaction.id == my_ref))
                r2 = res2.first()
                if r2:
                    internal_txn = r2[0]

    if not internal_txn:
        # Could not find internal txn - respond 404
        return {"status": "ignored", "detail": "no matching internal transaction"}

    # Update internal txn according to fetched_status
    new_status = None
    if fetched_status and fetched_status.lower() in ("success", "completed", "confirmed"):
        new_status = TxStatus.completed
    elif fetched_status and fetched_status.lower() in ("failed", "cancelled"):
        new_status = TxStatus.failed
    else:
        new_status = TxStatus.pending

    async with AsyncSessionLocal() as session:
        db_txn = await session.get(Transaction, internal_txn.id)
        db_txn.status = new_status
        db_txn.provider_ref = provider_ref
        db_txn.response_payload = json.dumps(fetched)
        session.add(db_txn)
        await session.commit()

        # if completed and deposit: credit wallet; if completed and withdrawal: finalize reserved funds
        if new_status == TxStatus.completed:
            from app.models import Wallet
            wsel = await session.exec(Wallet.__table__.select().where(Wallet.user_id == db_txn.user_id))
            w = wsel.first()
            if w:
                if db_txn.type == TxType.deposit:
                    w.balance = (w.balance or 0) + db_txn.amount
                elif db_txn.type == TxType.withdrawal:
                    # reduce reserved
                    w.reserved = max((w.reserved or 0) - db_txn.amount, 0)
                session.add(w)
                await session.commit()

    return {"status": "ok"}