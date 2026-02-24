"""
Statements API routes for managing and analyzing statements.
"""
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from ...database import get_db
from ...models.statement import Statement
from ...models.transaction import Transaction
from ...services.pdf_processor import PDFProcessor
from ...services.mpesa_parser import MpesaParser
from ...schemas.statement import (
    StatementResponse, 
    StatementListResponse, 
    StatementDetailResponse
)
from ...schemas.transaction import (
    TransactionResponse,
    TransactionListResponse,
    TransactionSummary
)

router = APIRouter(prefix="/statements", tags=["Statements"])

# Initialize services
pdf_processor = PDFProcessor()
mpesa_parser = MpesaParser()


@router.get("/", response_model=StatementListResponse)
async def list_statements(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List all uploaded statements.
    
    - **page**: Page number (default: 1)
    - **page_size**: Items per page (default: 10)
    - **status**: Filter by status (optional)
    """
    query = db.query(Statement)
    
    if status:
        query = query.filter(Statement.status == status)
    
    total = query.count()
    
    statements = query.order_by(desc(Statement.created_at)) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()
    
    return StatementListResponse(
        statements=statements,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{statement_id}", response_model=StatementDetailResponse)
async def get_statement(
    statement_id: int,
    db: Session = Depends(get_db)
):
    """
    Get a specific statement by ID.
    
    - **statement_id**: Statement ID
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    return statement


@router.delete("/{statement_id}")
async def delete_statement(
    statement_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a statement and its associated data.
    
    - **statement_id**: Statement ID to delete
    """
    import os
    
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    # Delete file if exists
    if statement.file_path and os.path.exists(statement.file_path):
        try:
            os.remove(statement.file_path)
        except Exception:
            pass  # Continue even if file deletion fails
    
    # Delete from database (cascade will handle transactions)
    db.delete(statement)
    db.commit()
    
    return {"message": "Statement deleted successfully"}


@router.post("/{statement_id}/parse")
async def parse_statement(
    statement_id: int,
    db: Session = Depends(get_db)
):
    """
    Parse a statement and extract transactions.
    
    - **statement_id**: Statement ID to parse
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    if statement.status != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Statement must be in 'completed' status. Current: {statement.status}"
        )
    
    if not statement.raw_text:
        raise HTTPException(
            status_code=400,
            detail="No text available for parsing"
        )
    
    # Parse the statement
    parse_result = mpesa_parser.parse(statement.raw_text)
    
    if not parse_result.success:
        raise HTTPException(
            status_code=500,
            detail=f"Parsing failed: {parse_result.error_message}"
        )
    
    # Update statement metadata
    statement.account_name = parse_result.metadata.account_name
    statement.phone_number = parse_result.metadata.phone_number
    statement.statement_period_start = parse_result.metadata.period_start
    statement.statement_period_end = parse_result.metadata.period_end
    statement.total_money_in = parse_result.total_money_in
    statement.total_money_out = parse_result.total_money_out
    statement.transaction_count = len(parse_result.transactions)
    
    # Delete existing transactions
    db.query(Transaction).filter(Transaction.statement_id == statement_id).delete()
    
    # Create new transactions
    for parsed_tx in parse_result.transactions:
        transaction = Transaction(
            statement_id=statement_id,
            receipt_number=parsed_tx.receipt_number,
            transaction_date=parsed_tx.transaction_date,
            transaction_type=parsed_tx.transaction_type,
            details=parsed_tx.details,
            other_party_name=parsed_tx.other_party_name,
            other_party_phone=parsed_tx.other_party_phone,
            money_in=parsed_tx.money_in,
            money_out=parsed_tx.money_out,
            balance=parsed_tx.balance,
            transaction_fee=parsed_tx.transaction_fee,
            status=parsed_tx.status,
            raw_data=parsed_tx.raw_data
        )
        db.add(transaction)
    
    db.commit()
    db.refresh(statement)
    
    return {
        "message": "Statement parsed successfully",
        "transactions_found": len(parse_result.transactions),
        "total_money_in": parse_result.total_money_in,
        "total_money_out": parse_result.total_money_out
    }


@router.get("/{statement_id}/transactions", response_model=TransactionListResponse)
async def get_statement_transactions(
    statement_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    transaction_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Get transactions for a statement.
    
    - **statement_id**: Statement ID
    - **page**: Page number
    - **page_size**: Items per page
    - **transaction_type**: Filter by type
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    query = db.query(Transaction).filter(Transaction.statement_id == statement_id)
    
    if transaction_type:
        query = query.filter(Transaction.transaction_type == transaction_type)
    
    total = query.count()
    
    transactions = query.order_by(Transaction.transaction_date.desc()) \
        .offset((page - 1) * page_size) \
        .limit(page_size) \
        .all()
    
    return TransactionListResponse(
        transactions=transactions,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{statement_id}/summary", response_model=TransactionSummary)
async def get_statement_summary(
    statement_id: int,
    db: Session = Depends(get_db)
):
    """
    Get summary analytics for a statement.
    
    - **statement_id**: Statement ID
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    transactions = db.query(Transaction).filter(
        Transaction.statement_id == statement_id
    ).all()
    
    if not transactions:
        return TransactionSummary(
            total_transactions=0,
            total_money_in=0,
            total_money_out=0,
            net_flow=0,
            avg_transaction_in=0,
            avg_transaction_out=0,
            by_type={},
            by_category={},
            top_recipients=[],
            top_senders=[]
        )
    
    # Calculate statistics
    total_in = sum(t.money_in for t in transactions)
    total_out = sum(t.money_out for t in transactions)
    
    in_count = len([t for t in transactions if t.money_in > 0])
    out_count = len([t for t in transactions if t.money_out > 0])
    
    # Group by type
    by_type = {}
    for t in transactions:
        tx_type = t.transaction_type or "other"
        if tx_type not in by_type:
            by_type[tx_type] = {"count": 0, "money_in": 0, "money_out": 0}
        by_type[tx_type]["count"] += 1
        by_type[tx_type]["money_in"] += t.money_in
        by_type[tx_type]["money_out"] += t.money_out
    
    # Top recipients (money_out)
    recipients = {}
    for t in transactions:
        if t.money_out > 0 and t.other_party_name:
            name = t.other_party_name
            if name not in recipients:
                recipients[name] = {"name": name, "total": 0, "count": 0}
            recipients[name]["total"] += t.money_out
            recipients[name]["count"] += 1
    
    top_recipients = sorted(
        recipients.values(),
        key=lambda x: x["total"],
        reverse=True
    )[:10]
    
    # Top senders (money_in)
    senders = {}
    for t in transactions:
        if t.money_in > 0 and t.other_party_name:
            name = t.other_party_name
            if name not in senders:
                senders[name] = {"name": name, "total": 0, "count": 0}
            senders[name]["total"] += t.money_in
            senders[name]["count"] += 1
    
    top_senders = sorted(
        senders.values(),
        key=lambda x: x["total"],
        reverse=True
    )[:10]
    
    return TransactionSummary(
        total_transactions=len(transactions),
        total_money_in=total_in,
        total_money_out=total_out,
        net_flow=total_in - total_out,
        avg_transaction_in=total_in / in_count if in_count > 0 else 0,
        avg_transaction_out=total_out / out_count if out_count > 0 else 0,
        by_type=by_type,
        by_category={},  # TODO: Implement categorization
        top_recipients=top_recipients,
        top_senders=top_senders
    )


# ============================================================================
# AI Analysis Endpoints
# ============================================================================

from ...services.ai_analyzer import get_ai_analyzer
from ...schemas.analysis import StatementAnalysisResponse, AnalyzeStatementResponse


@router.post("/{statement_id}/analyze", response_model=AnalyzeStatementResponse)
async def analyze_statement_ai(
    statement_id: int,
    db: Session = Depends(get_db)
):
    """
    Analyze a statement using AI to extract insights.
    
    This endpoint uses OpenAI to analyze the M-Pesa statement and extract:
    - Client information (name, phone number)
    - Statement period and request date
    - Cashflow summary (money in/out)
    - Loan detection (credit providers, amounts, repayment status)
    
    - **statement_id**: Statement ID to analyze
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    if statement.status not in ["completed", "analyzed"]:
        raise HTTPException(
            status_code=400,
            detail=f"Statement must be in 'completed' status. Current: {statement.status}"
        )
    
    if not statement.raw_text:
        raise HTTPException(
            status_code=400,
            detail="No text available for AI analysis"
        )
    
    # Get AI analyzer and analyze the statement
    analyzer = get_ai_analyzer()
    analysis_result = analyzer.analyze_statement(statement.raw_text)
    
    # Store analysis results in database
    statement.ai_analysis = analysis_result
    statement.analyzed_at = datetime.utcnow()
    statement.status = "analyzed"
    
    # Update statement metadata from AI analysis
    if analysis_result.get("client_info", {}).get("name"):
        statement.account_name = analysis_result["client_info"]["name"]
    if analysis_result.get("client_info", {}).get("phone_number"):
        statement.phone_number = analysis_result["client_info"]["phone_number"]
    if analysis_result.get("cashflow", {}).get("total_money_in"):
        statement.total_money_in = analysis_result["cashflow"]["total_money_in"]
    if analysis_result.get("cashflow", {}).get("total_money_out"):
        statement.total_money_out = analysis_result["cashflow"]["total_money_out"]
    
    db.commit()
    db.refresh(statement)
    
    return AnalyzeStatementResponse(
        statement_id=statement.id,
        filename=statement.original_filename,
        analysis=StatementAnalysisResponse(**analysis_result),
        analyzed_at=statement.analyzed_at.isoformat()
    )


@router.get("/{statement_id}/analysis", response_model=AnalyzeStatementResponse)
async def get_statement_analysis(
    statement_id: int,
    db: Session = Depends(get_db)
):
    """
    Get the AI analysis results for a statement.
    
    Returns the previously computed AI analysis. Use POST /analyze to trigger a new analysis.
    
    - **statement_id**: Statement ID
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    if not statement.ai_analysis:
        raise HTTPException(
            status_code=404,
            detail="No AI analysis found. Use POST /analyze to analyze the statement first."
        )
    
    return AnalyzeStatementResponse(
        statement_id=statement.id,
        filename=statement.original_filename,
        analysis=StatementAnalysisResponse(**statement.ai_analysis),
        analyzed_at=statement.analyzed_at.isoformat() if statement.analyzed_at else datetime.utcnow().isoformat()
    )
