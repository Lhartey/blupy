from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import WithdrawalRequest, Transaction as TransactionSchema
from app.database import get_db
from app.services import cashout_service

router = APIRouter()


@router.post("/wallets/{wallet_id}/withdraw", response_model=TransactionSchema, status_code=202)
async def withdraw_funds(
    wallet_id: int,
    withdrawal: WithdrawalRequest,
    db: AsyncSession = Depends(get_db),
):
    """Initiates a withdrawal from a user's wallet."""
    # In a real app, you'd verify that the authenticated user owns this wallet_id
    transaction = await cashout_service.process_withdrawal(db, withdrawal, wallet_id)
    return transaction

