import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import transaction as crud_transaction
from app.crud import wallet as crud_wallet
from app.database import SessionLocal
from app.models import TransactionStatus
from app.utils.blupay_client import blupay_client

logger = logging.getLogger(__name__)

async def check_pending_transactions():
    """
    The core job function that will be scheduled.
    It checks for pending transactions and updates their status.
    """
    logger.info("Polling service starting...")
    db: AsyncSession = SessionLocal()
    try:
        pending_transactions = await crud_transaction.get_transactions_by_status(
            db, status=TransactionStatus.PENDING
        )

        if not pending_transactions:
            logger.info("No pending transactions found.")
            return

        logger.info(f"Found {len(pending_transactions)} pending transaction(s) to check.")

        for txn in pending_transactions:
            try:
                if not txn.provider_ref:
                    logger.warning(f"Skipping transaction {txn.id}: missing provider_ref.")
                    continue

                status_data = await blupay_client.get_transaction_status(txn.provider_ref)
                blupay_status = (
                    status_data.get("data", {}).get("transactionStatus", "").lower()
                )

                if blupay_status == "successful":
                    logger.info(f"Transaction {txn.id} SUCCEEDED. Updating status.")
                    await crud_transaction.update_transaction_status(
                        db, transaction_id=txn.id, status=TransactionStatus.SUCCESS
                    )
                    await db.commit()

                elif blupay_status == "failed":
                    logger.info(f"Transaction {txn.id} FAILED. Refunding user and updating status.")
                    # Atomically refund the user and update the transaction
                    async with db.begin():
                        wallet = await crud_wallet.get_wallet_for_update(
                            db, wallet_id=txn.wallet_id
                        )
                        if wallet:
                            await crud_wallet.credit(db, wallet=wallet, amount=txn.amount)
                            await crud_transaction.update_transaction_status(
                                db, transaction_id=txn.id, status=TransactionStatus.FAILED
                            )
                        else:
                            logger.critical(f"Wallet {txn.wallet_id} not found for failed transaction {txn.id}. REFUND FAILED.")

                elif blupay_status == "pending":
                    logger.debug(f"Transaction {txn.id} is still pending.")
                else:
                    logger.warning(f"Unknown status '{blupay_status}' for transaction {txn.id}.")

            except Exception as e:
                logger.error(f"Error processing transaction {txn.id}: {e}", exc_info=True)
    finally:
        logger.info("Polling service finished.")
        await db.close()


# Create a scheduler instance
scheduler = AsyncIOScheduler(timezone="UTC")

# Add the job to the scheduler to run every 1 minute.
scheduler.add_job(check_pending_transactions, "interval", minutes=1, id="transaction_polling_job")