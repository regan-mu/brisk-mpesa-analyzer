"""Pydantic schemas for AI-powered statement analysis."""
from pydantic import BaseModel, Field
from typing import Optional, List


class InstallmentPaymentSchema(BaseModel):
    """Schema for a single loan installment payment."""
    amount: float = Field(..., description="Amount paid for this installment in KES")
    date: Optional[str] = Field(None, description="Date of payment (format: YYYY-MM-DD)")
    receipt_number: Optional[str] = Field(None, description="M-Pesa receipt number for this payment")


class DetectedLoanSchema(BaseModel):
    """Schema for a detected loan in the statement."""
    credit_provider: str = Field(..., description="Name of the lender/credit provider")
    loan_amount: float = Field(..., description="Original loan amount received in KES")
    disbursement_date: Optional[str] = Field(None, description="Date loan was credited (format: YYYY-MM-DD)")
    receipt_number: Optional[str] = Field(None, description="M-Pesa receipt number for the loan disbursement")
    installments_paid: List[InstallmentPaymentSchema] = Field(
        default_factory=list, 
        description="List of installment payments made"
    )
    total_repaid: float = Field(0.0, description="Sum of all installments paid")
    estimated_remaining: float = Field(0.0, description="Estimated amount still owed")
    repayment_status: str = Field(
        "unknown", 
        description="Status: 'active', 'likely_completed', or 'unknown'"
    )


class ClientInfoSchema(BaseModel):
    """Schema for client information from the statement."""
    name: Optional[str] = Field(None, description="Full name of the account holder")
    phone_number: Optional[str] = Field(None, description="M-Pesa phone number (format: 254XXXXXXXXX)")


class StatementInfoSchema(BaseModel):
    """Schema for statement metadata."""
    period_start: Optional[str] = Field(None, description="Start date of statement period (format: YYYY-MM-DD)")
    period_end: Optional[str] = Field(None, description="End date of statement period (format: YYYY-MM-DD)")
    request_date: Optional[str] = Field(None, description="Date the statement was generated/requested (format: YYYY-MM-DD)")


class CashflowSchema(BaseModel):
    """Schema for cashflow summary."""
    total_money_in: float = Field(0.0, description="Total amount received (credits) in KES")
    total_money_out: float = Field(0.0, description="Total amount sent/paid (debits) in KES")
    net_cashflow: float = Field(0.0, description="Difference (money_in - money_out)")
    opening_balance: Optional[float] = Field(None, description="Balance at start of period")
    closing_balance: Optional[float] = Field(None, description="Balance at end of period")


class LoanAnalysisSummarySchema(BaseModel):
    """Schema for loan analysis summary."""
    total_loans_detected: int = Field(0, description="Count of loans found")
    total_borrowed: float = Field(0.0, description="Sum of all loan amounts")
    total_loan_repayments: float = Field(0.0, description="Sum of all loan repayments made")
    has_active_loans: bool = Field(False, description="Whether there appear to be unpaid loans")


class AnalysisConfidenceSchema(BaseModel):
    """Schema for analysis confidence metrics."""
    overall: str = Field("medium", description="Confidence level: 'high', 'medium', or 'low'")
    notes: str = Field("", description="Any important observations or caveats about the analysis")


class StatementAnalysisResponse(BaseModel):
    """Complete statement analysis response schema."""
    client_info: ClientInfoSchema = Field(default_factory=ClientInfoSchema)
    statement_info: StatementInfoSchema = Field(default_factory=StatementInfoSchema)
    cashflow: CashflowSchema = Field(default_factory=CashflowSchema)
    loans_detected: List[DetectedLoanSchema] = Field(
        default_factory=list, 
        description="List of detected loans from credit providers"
    )
    loan_analysis_summary: LoanAnalysisSummarySchema = Field(default_factory=LoanAnalysisSummarySchema)
    analysis_confidence: AnalysisConfidenceSchema = Field(default_factory=AnalysisConfidenceSchema)
    
    class Config:
        json_schema_extra = {
            "example": {
                "client_info": {
                    "name": "John Doe",
                    "phone_number": "254712345678"
                },
                "statement_info": {
                    "period_start": "2024-01-01",
                    "period_end": "2024-01-31",
                    "request_date": "2024-02-01"
                },
                "cashflow": {
                    "total_money_in": 150000.00,
                    "total_money_out": 120000.00,
                    "net_cashflow": 30000.00,
                    "opening_balance": 5000.00,
                    "closing_balance": 35000.00
                },
                "loans_detected": [
                    {
                        "credit_provider": "Tala",
                        "loan_amount": 10000.00,
                        "disbursement_date": "2024-01-05",
                        "receipt_number": "QJK123ABC456",
                        "installments_paid": [
                            {
                                "amount": 3500.00,
                                "date": "2024-01-15",
                                "receipt_number": "QJK789DEF012"
                            },
                            {
                                "amount": 3500.00,
                                "date": "2024-01-25",
                                "receipt_number": "QJK345GHI678"
                            }
                        ],
                        "total_repaid": 7000.00,
                        "estimated_remaining": 3000.00,
                        "repayment_status": "active"
                    }
                ],
                "loan_analysis_summary": {
                    "total_loans_detected": 1,
                    "total_borrowed": 10000.00,
                    "total_loan_repayments": 7000.00,
                    "has_active_loans": True
                },
                "analysis_confidence": {
                    "overall": "high",
                    "notes": "Clear loan pattern identified with Tala"
                }
            }
        }


class AnalyzeStatementRequest(BaseModel):
    """Request schema for analyzing a statement."""
    statement_id: int = Field(..., description="ID of the statement to analyze")


class AnalyzeStatementResponse(BaseModel):
    """Response schema for statement analysis endpoint."""
    statement_id: int
    filename: str
    analysis: StatementAnalysisResponse
    analyzed_at: str = Field(..., description="Timestamp of analysis (ISO format)")
    
    class Config:
        from_attributes = True
