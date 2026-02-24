"""Pydantic schemas for Statement model."""
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class StatementBase(BaseModel):
    """Base schema for Statement."""
    pass


class StatementCreate(BaseModel):
    """Schema for creating a statement (file upload)."""
    password: Optional[str] = None  # PDF password if protected


class StatementUpdate(BaseModel):
    """Schema for updating a statement."""
    account_name: Optional[str] = None
    phone_number: Optional[str] = None
    status: Optional[str] = None


class StatementResponse(BaseModel):
    """Schema for statement response."""
    id: int
    filename: str
    original_filename: str
    file_size: int
    account_name: Optional[str] = None
    phone_number: Optional[str] = None
    statement_period_start: Optional[datetime] = None
    statement_period_end: Optional[datetime] = None
    status: str
    error_message: Optional[str] = None
    total_money_in: float
    total_money_out: float
    transaction_count: int
    created_at: datetime
    updated_at: datetime
    processed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class StatementListResponse(BaseModel):
    """Schema for list of statements."""
    statements: List[StatementResponse]
    total: int
    page: int
    page_size: int


class StatementDetailResponse(StatementResponse):
    """Schema for detailed statement response with raw text."""
    raw_text: Optional[str] = None
    
    class Config:
        from_attributes = True


class PDFTextResponse(BaseModel):
    """Schema for extracted PDF text response."""
    statement_id: int
    filename: str
    text: str
    page_count: int
    extraction_method: str
