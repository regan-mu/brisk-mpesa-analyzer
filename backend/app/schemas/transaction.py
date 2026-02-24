"""Pydantic schemas for Transaction model."""
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class TransactionBase(BaseModel):
    """Base schema for Transaction."""
    receipt_number: Optional[str] = None
    transaction_date: Optional[datetime] = None
    transaction_type: Optional[str] = None
    details: Optional[str] = None
    other_party_name: Optional[str] = None
    other_party_phone: Optional[str] = None
    money_in: float = 0.0
    money_out: float = 0.0
    balance: Optional[float] = None
    transaction_fee: float = 0.0
    status: str = "completed"
    category: Optional[str] = None
    subcategory: Optional[str] = None


class TransactionCreate(TransactionBase):
    """Schema for creating a transaction."""
    statement_id: int
    raw_data: Optional[str] = None


class TransactionResponse(TransactionBase):
    """Schema for transaction response."""
    id: int
    statement_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class TransactionListResponse(BaseModel):
    """Schema for list of transactions."""
    transactions: List[TransactionResponse]
    total: int
    page: int
    page_size: int


class TransactionSummary(BaseModel):
    """Schema for transaction summary/analytics."""
    total_transactions: int
    total_money_in: float
    total_money_out: float
    net_flow: float
    avg_transaction_in: float
    avg_transaction_out: float
    by_type: dict
    by_category: dict
    top_recipients: List[dict]
    top_senders: List[dict]
