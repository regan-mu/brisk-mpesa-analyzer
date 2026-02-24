"""
Upload API routes for handling file uploads.
"""
import os
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.orm import Session

from ...database import get_db
from ...config import settings
from ...models.statement import Statement
from ...services.pdf_processor import PDFProcessor
from ...schemas.statement import StatementResponse, PDFTextResponse

router = APIRouter(prefix="/upload", tags=["Upload"])

# Initialize PDF processor
pdf_processor = PDFProcessor()


def ensure_upload_dir():
    """Ensure upload directory exists."""
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)


@router.post("/", response_model=StatementResponse)
async def upload_statement(
    file: UploadFile = File(...),
    password: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Upload an M-Pesa statement PDF.
    
    - **file**: PDF file to upload
    - **password**: Password for encrypted PDFs (optional)
    """
    ensure_upload_dir()
    
    # Validate file type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )
    
    # Check file size
    contents = await file.read()
    file_size = len(contents)
    
    if file_size > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE // (1024*1024)}MB"
        )
    
    # Generate unique filename
    unique_filename = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(settings.UPLOAD_DIR, unique_filename)
    
    try:
        # Save file
        with open(file_path, "wb") as f:
            f.write(contents)
        
        # Validate PDF
        is_valid, validation_error = pdf_processor.validate_file(file_path)
        if not is_valid:
            os.remove(file_path)
            raise HTTPException(status_code=400, detail=validation_error)
        
        # Check if encrypted and password provided
        is_encrypted = pdf_processor.is_encrypted(file_path)
        if is_encrypted and not password:
            # Create statement record with pending status
            statement = Statement(
                filename=unique_filename,
                original_filename=file.filename,
                file_path=file_path,
                file_size=file_size,
                status="pending_password"
            )
            db.add(statement)
            db.commit()
            db.refresh(statement)
            
            return statement
        
        # Extract text from PDF
        extraction_result = pdf_processor.extract_text(file_path, password)
        
        if not extraction_result.success:
            os.remove(file_path)
            raise HTTPException(
                status_code=400,
                detail=extraction_result.error_message
            )
        
        # Create statement record
        statement = Statement(
            filename=unique_filename,
            original_filename=file.filename,
            file_path=file_path,
            file_size=file_size,
            status="completed",
            raw_text=extraction_result.text,
            processed_at=datetime.utcnow()
        )
        
        db.add(statement)
        db.commit()
        db.refresh(statement)
        
        return statement
        
    except HTTPException:
        raise
    except Exception as e:
        # Clean up file on error
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=500,
            detail=f"Error processing file: {str(e)}"
        )


@router.post("/{statement_id}/unlock", response_model=StatementResponse)
async def unlock_statement(
    statement_id: int,
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    """
    Unlock a password-protected statement.
    
    - **statement_id**: ID of the statement to unlock
    - **password**: PDF password
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    if statement.status != "pending_password":
        raise HTTPException(
            status_code=400,
            detail="Statement is not pending password unlock"
        )
    
    # Try to extract text with password
    extraction_result = pdf_processor.extract_text(statement.file_path, password)
    
    if not extraction_result.success:
        raise HTTPException(
            status_code=400,
            detail=extraction_result.error_message
        )
    
    # Update statement
    statement.status = "completed"
    statement.raw_text = extraction_result.text
    statement.processed_at = datetime.utcnow()
    
    db.commit()
    db.refresh(statement)
    
    return statement


@router.get("/{statement_id}/text", response_model=PDFTextResponse)
async def get_statement_text(
    statement_id: int,
    db: Session = Depends(get_db)
):
    """
    Get extracted text from a statement.
    
    - **statement_id**: ID of the statement
    """
    statement = db.query(Statement).filter(Statement.id == statement_id).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    if statement.status not in ["completed", "analyzed"]:
        raise HTTPException(
            status_code=400,
            detail=f"Statement processing not complete. Status: {statement.status}"
        )
    
    # Get page count from file
    metadata = pdf_processor.get_pdf_metadata(statement.file_path)
    page_count = metadata.get("page_count", 0)
    
    return PDFTextResponse(
        statement_id=statement.id,
        filename=statement.original_filename,
        text=statement.raw_text or "",
        page_count=page_count,
        extraction_method="pymupdf"
    )
