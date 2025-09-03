from sqlalchemy import Column, String, Float, DateTime, ForeignKey
from sqlalchemy.sql import func
from database import Base

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String, primary_key=True, index=True)
    sender_id = Column(String, ForeignKey("wallets.user_id"), nullable=False)
    receiver_id = Column(String, ForeignKey("wallets.user_id"), nullable=False)
    amount = Column(Float, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    status = Column(String, default="pending")  # pending, completed, failed
