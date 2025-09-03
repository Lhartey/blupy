from pydantic import BaseModel
from datetime import datetime

class TransactionCreate(BaseModel):
    sender_id: str
    receiver_id: str
    amount: float

class TransactionResponse(BaseModel):
    id: str
    sender_id: str
    receiver_id: str
    amount: float
    timestamp: datetime
    status: str

    class Config:
        orm_mode = True
