import uuid
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.crud import wallet as crud_wallet, transaction as crud_transaction
from app.schemas import WithdrawalRequest, TransactionCreate
from app.utils.blupay_client import blupay_client
from app.exceptions import InsufficientFundsError

logger = logging.getLogger(__name__)

async def process_withdrawal(
    db: AsyncSession, withdrawal: WithdrawalRequest, wallet_id: int
):
    """
    Orchestrates an atomic withdrawal.

    1. Starts a database transaction.
    2. Locks the wallet row for update.
    3. Checks balance and debits the amount.
    4. Creates a PENDING transaction record.
    5. Commits the transaction.
    6. Calls the external BluPay API.
    """
    transaction_id = str(uuid.uuid4())
    idempotency_key = f"blupay-cashout-{transaction_id}"

    try:
        # --- Atomic Database Operation Block ---
        async with db.begin():
            # Step 1: Lock wallet row and get the most up-to-date balance
            wallet = await crud_wallet.get_wallet_for_update(db, wallet_id=wallet_id)
            if not wallet or wallet.balance < withdrawal.amount:
                raise InsufficientFundsError("Insufficient funds.")

            # Step 2: Debit the wallet
            await crud_wallet.debit(db, wallet=wallet, amount=withdrawal.amount)

            # Step 3: Create a PENDING transaction record
            transaction_in = TransactionCreate(
                id=transaction_id, wallet_id=wallet_id, amount=withdrawal.amount
            )
            db_transaction = await crud_transaction.create_transaction(
                db, transaction_in=transaction_in
            )
            logger.info(
                f"Transaction {db_transaction.id}: Debited {withdrawal.amount} from wallet {wallet_id}. Status is PENDING."
            )
        # --- End of Atomic Block. DB changes are now committed. ---

        # Step 4: Call the external BluPay API
        # This is done *after* our DB state is consistent.
        blupay_response = await blupay_client.cashout(
            txn_id=transaction_id,
            amount=withdrawal.amount,
            mobile_number=withdrawal.mobile_number,
            name=withdrawal.name,
        )

        # Step 5: Save the provider's reference ID for polling.
        # This happens after the atomic block, as it's not critical to the debit.
        # The polling service will simply skip this transaction until the ref is present.
        try:
            # The exact path to the reference depends on BluPay's API response structure
            # Based on your client, it might be in: data.registeredTranx[0].transactionReference
            registered_tranx = blupay_response.get("data", {}).get("registeredTranx")
            if registered_tranx and isinstance(registered_tranx, list) and registered_tranx[0]:
                provider_ref = registered_tranx[0].get("transactionReference")
                if provider_ref:
                    await crud_transaction.set_provider_ref(
                        db, transaction_id=db_transaction.id, provider_ref=provider_ref
                    )
                    logger.info(f"Transaction {db_transaction.id}: Associated with BluPay ref {provider_ref}.")
                else:
                    logger.warning(f"Transaction {db_transaction.id}: No provider_ref found in BluPay response.")
        except (IndexError, KeyError, Exception) as e:
            logger.error(f"Transaction {db_transaction.id}: Could not parse or save provider_ref. Error: {e}")

        return db_transaction # Return the original transaction object

    except InsufficientFundsError as e:
        # This is a controlled business logic error, not a server error.
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # If any other exception occurs (e.g., DB connection issue),
        # the `async with db.begin()` block ensures a rollback.
        # Log the error and return a generic server error.
        logger.error(f"An unexpected error occurred during withdrawal for wallet {wallet_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal error occurred.")
