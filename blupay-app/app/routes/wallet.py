from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.wallet import Wallet
from schemas.wallet import WalletCreate, WalletResponse

router = APIRouter(prefix="/wallet", tags=["Wallet"])

@router.post("/", response_model=WalletResponse)
def create_wallet(wallet_data: WalletCreate, db: Session = Depends(get_db)):
    existing_wallet = db.query(Wallet).filter(Wallet.user_id == wallet_data.user_id).first()
    if existing_wallet:
        raise HTTPException(status_code=400, detail="Wallet already exists for this user")
    
    new_wallet = Wallet(user_id=wallet_data.user_id, balance=wallet_data.balance)
    db.add(new_wallet)
    db.commit()
    db.refresh(new_wallet)
    return new_wallet

@router.get("/{user_id}", response_model=WalletResponse)
def get_wallet(user_id: str, db: Session = Depends(get_db)):
    wallet = db.query(Wallet).filter(Wallet.user_id == user_id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return wallet
