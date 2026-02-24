"""Transaction model for storing individual M-Pesa transactions."""
from sqlalchemy import Column, Integer, String, DateTime, Text, Float, ForeignKey, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from ..database import Base


class TransactionType(str, enum.Enum):
    """Types of M-Pesa transactions."""
    SEND_MONEY = "send_money"
    RECEIVE_MONEY = "receive_money"
    PAY_BILL = "pay_bill"
    BUY_GOODS = "buy_goods"
    WITHDRAW = "withdraw"
    DEPOSIT = "deposit"
    AIRTIME = "airtime"
    BANK_TRANSFER = "bank_transfer"
    REVERSAL = "reversal"
    CHARGE = "charge"
    OTHER = "other"


class TransactionStatus(str, enum.Enum):
    """Transaction completion status."""
    COMPLETED = "completed"
    FAILED = "failed"
    REVERSED = "reversed"


class Transaction(Base):
    """Model representing a single M-Pesa transaction."""
    
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    statement_id = Column(Integer, ForeignKey("statements.id"), nullable=False)
    
    # Transaction identifiers
    receipt_number = Column(String(50), nullable=True, index=True)
    
    # Transaction details
    transaction_date = Column(DateTime, nullable=True)
    transaction_type = Column(String(50), nullable=True)
    details = Column(Text, nullable=True)
    
    # Parties involved
    other_party_name = Column(String(255), nullable=True)
    other_party_phone = Column(String(20), nullable=True)
    
    # Financial details
    money_in = Column(Float, default=0.0)
    money_out = Column(Float, default=0.0)
    balance = Column(Float, nullable=True)
    transaction_fee = Column(Float, default=0.0)
    
    # Status
    status = Column(String(20), default="completed")
    
    # Categorization (for analysis)
    category = Column(String(100), nullable=True)
    subcategory = Column(String(100), nullable=True)
    
    # Raw data (original line from statement)
    raw_data = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    statement = relationship("Statement", back_populates="transactions")
    
    def __repr__(self):
        return f"<Transaction(id={self.id}, receipt='{self.receipt_number}', type='{self.transaction_type}')>"
