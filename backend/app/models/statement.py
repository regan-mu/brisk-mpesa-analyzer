"""Statement model for storing uploaded M-Pesa statements."""
from sqlalchemy import Column, Integer, String, DateTime, Text, Float, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from ..database import Base


class Statement(Base):
    """Model representing an uploaded M-Pesa statement."""
    
    __tablename__ = "statements"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # File information
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)
    
    # Statement metadata (extracted from PDF)
    account_name = Column(String(255), nullable=True)
    phone_number = Column(String(20), nullable=True)
    statement_period_start = Column(DateTime, nullable=True)
    statement_period_end = Column(DateTime, nullable=True)
    
    # Processing status
    status = Column(String(50), default="pending")  # pending, processing, completed, failed, analyzed
    error_message = Column(Text, nullable=True)
    
    # Raw extracted text (for debugging/reprocessing)
    raw_text = Column(Text, nullable=True)
    
    # AI Analysis results (JSON)
    ai_analysis = Column(JSON, nullable=True)
    analyzed_at = Column(DateTime, nullable=True)
    
    # Summary statistics
    total_money_in = Column(Float, default=0.0)
    total_money_out = Column(Float, default=0.0)
    transaction_count = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)
    
    # Relationships
    transactions = relationship("Transaction", back_populates="statement", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Statement(id={self.id}, filename='{self.original_filename}', status='{self.status}')>"
