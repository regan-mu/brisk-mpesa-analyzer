"""
PDF Processor Service for handling M-Pesa statement PDFs.

This service handles:
- Password-protected PDF decryption using pikepdf
- Text extraction using PyMuPDF (fitz)
- Page-by-page processing
"""
import os
import tempfile
from typing import Optional, Tuple, List
from dataclasses import dataclass
import logging

# pikepdf for handling encrypted PDFs
import pikepdf

# PyMuPDF for text extraction
import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


@dataclass
class PDFExtractionResult:
    """Result of PDF text extraction."""
    success: bool
    text: str
    page_count: int
    error_message: Optional[str] = None
    extraction_method: str = "pymupdf"
    pages: Optional[List[str]] = None  # Text per page


class PDFProcessor:
    """
    Service for processing PDF files, including password-protected ones.
    
    Uses pikepdf for decryption and PyMuPDF for text extraction.
    """
    
    def __init__(self):
        """Initialize the PDF processor."""
        self.supported_extensions = {'.pdf'}
    
    def is_encrypted(self, file_path: str) -> bool:
        """
        Check if a PDF file is encrypted/password-protected.
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            True if the PDF is encrypted, False otherwise
        """
        try:
            doc = fitz.open(file_path)
            is_encrypted = doc.is_encrypted
            doc.close()
            return is_encrypted
        except Exception as e:
            logger.warning(f"Error checking PDF encryption: {e}")
            # Try with pikepdf as fallback
            try:
                with pikepdf.open(file_path) as pdf:
                    return False  # If it opens without password, not encrypted
            except pikepdf.PasswordError:
                return True
            except Exception as e2:
                logger.error(f"Error checking PDF encryption with pikepdf: {e2}")
                return True  # Assume encrypted if we can't determine
    
    def decrypt_pdf(self, file_path: str, password: str) -> Tuple[bool, str, Optional[str]]:
        """
        Decrypt a password-protected PDF.
        
        Args:
            file_path: Path to the encrypted PDF
            password: Password to decrypt the PDF
            
        Returns:
            Tuple of (success, decrypted_file_path or original_path, error_message)
        """
        try:
            # Try to open with password using pikepdf
            with pikepdf.open(file_path, password=password) as pdf:
                # Create a temporary file for the decrypted PDF
                temp_dir = tempfile.gettempdir()
                decrypted_filename = f"decrypted_{os.path.basename(file_path)}"
                decrypted_path = os.path.join(temp_dir, decrypted_filename)
                
                # Save without encryption
                pdf.save(decrypted_path)
                
                logger.info(f"Successfully decrypted PDF: {file_path}")
                return True, decrypted_path, None
                
        except pikepdf.PasswordError:
            error_msg = "Invalid password provided for the PDF"
            logger.warning(f"Password error for {file_path}: {error_msg}")
            return False, file_path, error_msg
            
        except Exception as e:
            error_msg = f"Error decrypting PDF: {str(e)}"
            logger.error(error_msg)
            return False, file_path, error_msg
    
    def extract_text(self, file_path: str, password: Optional[str] = None) -> PDFExtractionResult:
        """
        Extract text from a PDF file.
        
        Args:
            file_path: Path to the PDF file
            password: Optional password for encrypted PDFs
            
        Returns:
            PDFExtractionResult with extracted text and metadata
        """
        working_path = file_path
        temp_file_created = False
        
        try:
            # Check if file exists
            if not os.path.exists(file_path):
                return PDFExtractionResult(
                    success=False,
                    text="",
                    page_count=0,
                    error_message=f"File not found: {file_path}"
                )
            
            # Check if encrypted and decrypt if necessary
            if self.is_encrypted(file_path):
                if not password:
                    return PDFExtractionResult(
                        success=False,
                        text="",
                        page_count=0,
                        error_message="PDF is password-protected. Please provide the password."
                    )
                
                success, working_path, error = self.decrypt_pdf(file_path, password)
                if not success:
                    return PDFExtractionResult(
                        success=False,
                        text="",
                        page_count=0,
                        error_message=error
                    )
                temp_file_created = (working_path != file_path)
            
            # Extract text using PyMuPDF
            return self._extract_with_pymupdf(working_path)
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            return PDFExtractionResult(
                success=False,
                text="",
                page_count=0,
                error_message=f"Error processing PDF: {str(e)}"
            )
        finally:
            # Clean up temporary decrypted file
            if temp_file_created and os.path.exists(working_path):
                try:
                    os.remove(working_path)
                except Exception as e:
                    logger.warning(f"Could not remove temporary file: {e}")
    
    def _extract_with_pymupdf(self, file_path: str) -> PDFExtractionResult:
        """
        Extract text from PDF using PyMuPDF (fitz).
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            PDFExtractionResult with extracted text
        """
        try:
            doc = fitz.open(file_path)
            pages_text = []
            full_text = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                pages_text.append(text)
                full_text.append(f"--- Page {page_num + 1} ---\n{text}")
            
            page_count = len(doc)
            doc.close()
            
            combined_text = "\n".join(full_text)
            
            return PDFExtractionResult(
                success=True,
                text=combined_text,
                page_count=page_count,
                pages=pages_text,
                extraction_method="pymupdf"
            )
            
        except Exception as e:
            logger.error(f"PyMuPDF extraction error: {e}")
            return PDFExtractionResult(
                success=False,
                text="",
                page_count=0,
                error_message=f"Text extraction failed: {str(e)}"
            )
    
    def get_pdf_metadata(self, file_path: str, password: Optional[str] = None) -> dict:
        """
        Get metadata from a PDF file.
        
        Args:
            file_path: Path to the PDF file
            password: Optional password for encrypted PDFs
            
        Returns:
            Dictionary containing PDF metadata
        """
        try:
            working_path = file_path
            
            # Handle encrypted PDFs
            if self.is_encrypted(file_path) and password:
                success, working_path, _ = self.decrypt_pdf(file_path, password)
                if not success:
                    return {"error": "Could not decrypt PDF"}
            
            doc = fitz.open(working_path)
            metadata = {
                "page_count": len(doc),
                "title": doc.metadata.get("title", ""),
                "author": doc.metadata.get("author", ""),
                "subject": doc.metadata.get("subject", ""),
                "creator": doc.metadata.get("creator", ""),
                "producer": doc.metadata.get("producer", ""),
                "creation_date": doc.metadata.get("creationDate", ""),
                "modification_date": doc.metadata.get("modDate", ""),
                "is_encrypted": self.is_encrypted(file_path)
            }
            doc.close()
            
            # Clean up temp file if created
            if working_path != file_path and os.path.exists(working_path):
                os.remove(working_path)
            
            return metadata
            
        except Exception as e:
            return {"error": str(e)}
    
    def validate_file(self, file_path: str) -> Tuple[bool, Optional[str]]:
        """
        Validate that a file is a valid PDF.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check extension
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in self.supported_extensions:
            return False, f"Invalid file extension: {ext}. Only PDF files are supported."
        
        # Check if file exists
        if not os.path.exists(file_path):
            return False, "File does not exist."
        
        # Try to open as PDF
        try:
            doc = fitz.open(file_path)
            doc.close()
            return True, None
        except Exception as e:
            # Try with pikepdf (might be encrypted)
            try:
                with pikepdf.open(file_path) as pdf:
                    return True, None
            except pikepdf.PasswordError:
                return True, None  # Valid PDF, just encrypted
            except Exception:
                return False, f"Invalid PDF file: {str(e)}"
