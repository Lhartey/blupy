from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.models import Wallet


async def get_wallet(db: AsyncSession, wallet_id: int) -> Wallet | None:
    """Retrieves a wallet from the database."""
    result = await db.execute(select(Wallet).where(Wallet.id == wallet_id))
    return result.scalars().one_or_none()


async def get_wallet_for_update(db: AsyncSession, wallet_id: int) -> Wallet | None:
    """
    Retrieves a wallet from the database with a row-level lock to prevent
    race conditions during balance updates.
    """
    result = await db.execute(
        select(Wallet).where(Wallet.id == wallet_id).with_for_update()
    )
    return result.scalars().one_or_none()


async def debit(db: AsyncSession, wallet: Wallet, amount: float) -> Wallet:
    """
    Debits a given amount from a wallet.
    Assumes the wallet object is already locked and part of a transaction.
    The commit is handled by the service layer.
    """
    wallet.balance -= amount
    return wallet


async def credit(db: AsyncSession, wallet: Wallet, amount: float) -> Wallet:
    """
    Credits a given amount to a wallet.
    Assumes the wallet object is already locked and part of a transaction.
    The commit is handled by the service layer.
    """
    wallet.balance += amount
    return wallet
