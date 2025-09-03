from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.database import get_db
from app.schemas import Transaction as TransactionSchema
from app.crud import transaction as crud_transaction

router = APIRouter()


@router.get(
    "/wallets/{wallet_id}/transactions", response_model=List[TransactionSchema]
)
async def get_transaction_history(
    wallet_id: int, db: AsyncSession = Depends(get_db)
):
    """Retrieves transaction history for a specific wallet."""
    # In a real app, you'd verify that the authenticated user owns this wallet_id
    transactions = await crud_transaction.get_transactions_by_wallet_id(db, wallet_id)
    return transactions

