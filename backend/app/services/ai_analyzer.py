"""
AI-Powered M-Pesa Statement Analyzer Service.

This service uses OpenAI to analyze M-Pesa statement text and extract:
- Cashflow (Money In/Out)
- Statement period and request date
- Client information
- Loan detection and analysis
"""
import json
import logging
import re
import time
from typing import Optional, List, Dict, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from collections import defaultdict

from openai import OpenAI, RateLimitError

from ..config import settings

logger = logging.getLogger(__name__)


# Well-defined prompt for consistent JSON output
ANALYSIS_PROMPT = """You are an expert financial analyst specializing in M-Pesa mobile money statements. 
Analyze the provided M-Pesa statement text and extract structured information.

IMPORTANT: You must return a valid JSON object with the EXACT structure defined below. 
All fields are REQUIRED - use null for missing values and empty arrays [] where no data exists.

## Required JSON Structure:

{
  "client_info": {
    "name": "string or null - Full name of the account holder as shown in statement",
    "phone_number": "string or null - M-Pesa phone number (format: 254XXXXXXXXX)"
  },
  "statement_info": {
    "period_start": "string or null - Start date of statement period (format: YYYY-MM-DD)",
    "period_end": "string or null - End date of statement period (format: YYYY-MM-DD)", 
    "request_date": "string or null - Date the statement was generated/requested (format: YYYY-MM-DD)"
  },
  "cashflow": {
    "total_money_in": "number - Total amount received (credits) in KES",
    "total_money_out": "number - Total amount sent/paid (debits) in KES",
    "net_cashflow": "number - Difference (money_in - money_out)",
    "opening_balance": "number or null - Balance at start of period",
    "closing_balance": "number or null - Balance at end of period"
  },
  "loans_detected": [
    {
      "credit_provider": "string - Name of the lender/credit provider",
      "loan_amount": "number - Original loan amount received in KES",
      "disbursement_date": "string - Date loan was credited (format: YYYY-MM-DD)",
      "receipt_number": "string or null - M-Pesa receipt number for the loan disbursement",
      "installments_paid": [
        {
          "amount": "number - Amount paid for this installment",
          "date": "string - Date of payment (format: YYYY-MM-DD)",
          "receipt_number": "string or null - M-Pesa receipt number for this payment"
        }
      ],
      "total_repaid": "number - Sum of all installments paid",
      "estimated_remaining": "number - Estimated amount still owed (loan_amount - total_repaid, or calculated based on typical loan terms)",
      "repayment_status": "string - One of: 'active', 'likely_completed', 'unknown'"
    }
  ],
  "loan_analysis_summary": {
    "total_loans_detected": "number - Count of loans found",
    "total_borrowed": "number - Sum of all loan amounts",
    "total_loan_repayments": "number - Sum of all loan repayments made",
    "has_active_loans": "boolean - Whether there appear to be unpaid loans"
  },
  "analysis_confidence": {
    "overall": "string - 'high', 'medium', or 'low'",
    "notes": "string - Any important observations or caveats about the analysis"
  }
}

## Loan Detection Guidelines:

1. **Identifying Loans**: Look for incoming transactions from credit providers:
   - **OYA MICRO CREDIT** (Paybill 4087825) - Digital lender
   - **WATU CREDIT** (Paybill 650880) - Asset finance
   - **M-KOPA** (Paybill 333222/333223) - Pay-as-you-go finance
   - **FULIZA/M-PESA Overdraw** (Code 232323) - M-Pesa overdraft facility
   - **EQUITY BANK** (Paybill 247247) - Bank loans
   - **FAMILY BANK** (Paybill 222111) - Bank loans
   - **TALA** (Paybill 5010000), **BRANCH** (990990), **ZENKA** (503000), **OKASH** (7097000)
   - **KCB M-PESA** (522522), **M-SHWARI** (400222), **TIMIZA** (887700)
   - Any "Business Payment from" that looks like loan disbursement
   - "OverDraft of Credit Party" entries indicate Fuliza usage

2. **Identifying Loan Repayments**: Match outgoing payments to providers:
   - Paybill payments to lender paybill numbers (e.g., "Pay Bill to 4087825 - OYA MICRO CREDIT")
   - "OD Loan Repayment to 232323" entries are Fuliza repayments
   - Direct payments mentioning loan/repayment
   - Recurring similar amounts to the same recipient after a loan

3. **Estimating Remaining Balance**:
   - Calculate: loan_amount - total_repaid (simple estimate)
   - Note: This is an estimate as interest rates vary by provider

4. **Repayment Status**:
   - "active": Recent loan with repayments less than loan amount
   - "likely_completed": Repayments equal or exceed loan amount
   - "unknown": Cannot determine status

## Important Notes:
- **CRITICAL**: A PRE-EXTRACTED LOAN TRANSACTION SUMMARY is provided before the statement text. This summary was extracted from ALL pages and contains accurate loan data. USE THIS AS YOUR PRIMARY SOURCE for loan detection.
- Parse monetary amounts carefully (remove commas, handle decimals)
- Dates should be in YYYY-MM-DD format
- If a loan disbursement is found but no repayments, still include it with empty installments_paid array
- Include ALL loan providers mentioned in the pre-extracted summary
- Return empty arrays (not null) for loans_detected if no loans found

Now analyze this M-Pesa statement:
"""

# Known loan/credit providers and their paybill numbers
LOAN_PROVIDERS = {
    # Digital lenders
    "4087825": "OYA MICRO CREDIT",
    "650880": "WATU CREDIT",
    "333222": "M-KOPA",
    "333223": "M-KOPA",
    "247247": "EQUITY BANK",
    "222111": "FAMILY BANK",
    "290292": "FULIZA",
    "232323": "M-PESA OVERDRAW/FULIZA",
    "5010000": "TALA",
    "990990": "BRANCH",
    "503000": "ZENKA",
    "7097000": "OKASH",
    "6060606": "IPESA",
    "5050506": "BERRY",
    "3045400": "KASHWAY",
    "522522": "KCB M-PESA",
    "400222": "M-SHWARI",
    "5058800": "OPESA",
    "887700": "TIMIZA",
}

# Keywords that indicate loan-related transactions
LOAN_KEYWORDS = [
    r'CREDIT',
    r'LOAN',
    r'FULIZA',
    r'OVERDRA[WF]T?',
    r'OD\s+LOAN',
    r'DISBURSEM[E]?NT',
    r'M-?KOPA',
    r'TALA',
    r'BRANCH',
    r'ZENKA',
    r'OKASH',
    r'IPESA',
    r'BERRY',
    r'KASHWAY',
    r'M-?SHWARI',
    r'KCB\s*M-?PESA',
    r'OYA',
    r'WATU',
    r'TIMIZA',
    r'OPESA',
]


def extract_loan_transactions(text: str) -> Dict[str, List[str]]:
    """
    Pre-extract ALL loan-related LINES from the statement text.
    This runs BEFORE truncation to ensure no loan transactions are missed.
    
    Returns raw lines grouped by detected provider for AI to analyze.
    """
    loan_lines = defaultdict(list)
    
    # Split text into lines
    lines = text.split('\n')
    
    # Track which lines we've added to avoid duplicates
    added_lines = set()
    
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if not line_stripped:
            continue
        
        # Determine which provider this line relates to
        provider = None
        
        # Check for specific loan providers by name
        if re.search(r'OYA\s*MICRO\s*CREDIT', line, re.IGNORECASE):
            provider = "OYA MICRO CREDIT"
        elif re.search(r'WATU\s*CREDIT', line, re.IGNORECASE):
            provider = "WATU CREDIT"
        elif re.search(r'M-?KOPA', line, re.IGNORECASE):
            provider = "M-KOPA"
        elif re.search(r'OD\s+Loan\s+Repayment', line, re.IGNORECASE):
            provider = "FULIZA/M-PESA OVERDRAFT"
        elif re.search(r'OverDraft\s+of\s+Credit', line, re.IGNORECASE):
            provider = "FULIZA (CREDIT)"
        elif re.search(r'Fuliza', line, re.IGNORECASE):
            provider = "FULIZA"
        elif re.search(r'Equity\s*(Bank|Paybill|Bulk)', line, re.IGNORECASE):
            provider = "EQUITY BANK"
        elif re.search(r'Family\s*Bank', line, re.IGNORECASE):
            provider = "FAMILY BANK"
        elif re.search(r'4087825', line):  # OYA paybill
            provider = "OYA MICRO CREDIT"
        elif re.search(r'650880', line):  # WATU paybill
            provider = "WATU CREDIT"
        elif re.search(r'333222|333223', line):  # M-KOPA paybill
            provider = "M-KOPA"
        elif re.search(r'232323', line):  # Fuliza/OD paybill
            provider = "FULIZA/M-PESA OVERDRAFT"
        
        if provider and i not in added_lines:
            # Get context: 2 lines before and 2 after
            context_start = max(0, i - 2)
            context_end = min(len(lines), i + 3)
            context_block = '\n'.join(lines[context_start:context_end])
            
            # Mark these lines as added
            for j in range(context_start, context_end):
                added_lines.add(j)
            
            loan_lines[provider].append(context_block)
    
    return dict(loan_lines)


def create_loan_summary(loan_lines: Dict[str, List[str]]) -> str:
    """
    Create a textual summary of all extracted loan-related lines.
    This summary is included in the AI prompt to ensure visibility.
    """
    if not loan_lines:
        return "No loan-related transactions detected in pre-scan."
    
    summary_parts = ["## PRE-EXTRACTED LOAN TRANSACTION DATA ##\n"]
    summary_parts.append("(Extracted from ALL pages - use this as primary loan data source)\n")
    
    for provider, line_blocks in sorted(loan_lines.items()):
        summary_parts.append(f"\n### {provider} ({len(line_blocks)} transactions found) ###\n")
        
        # Include up to 50 transaction blocks per provider
        for block in line_blocks[:50]:
            summary_parts.append("---")
            summary_parts.append(block)
        
        if len(line_blocks) > 50:
            summary_parts.append(f"\n... and {len(line_blocks) - 50} more transactions")
    
    return "\n".join(summary_parts)


@dataclass
class InstallmentPayment:
    """Represents a single loan installment payment."""
    amount: float
    date: str
    receipt_number: Optional[str] = None


@dataclass
class DetectedLoan:
    """Represents a detected loan in the statement."""
    credit_provider: str
    loan_amount: float
    disbursement_date: str
    receipt_number: Optional[str] = None
    installments_paid: list = field(default_factory=list)
    total_repaid: float = 0.0
    estimated_remaining: float = 0.0
    repayment_status: str = "unknown"


@dataclass
class ClientInfo:
    """Client information from the statement."""
    name: Optional[str] = None
    phone_number: Optional[str] = None


@dataclass
class StatementInfo:
    """Statement metadata."""
    period_start: Optional[str] = None
    period_end: Optional[str] = None
    request_date: Optional[str] = None


@dataclass
class Cashflow:
    """Cashflow summary."""
    total_money_in: float = 0.0
    total_money_out: float = 0.0
    net_cashflow: float = 0.0
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None


@dataclass
class LoanAnalysisSummary:
    """Summary of loan analysis."""
    total_loans_detected: int = 0
    total_borrowed: float = 0.0
    total_loan_repayments: float = 0.0
    has_active_loans: bool = False


@dataclass
class AnalysisConfidence:
    """Confidence metrics for the analysis."""
    overall: str = "medium"
    notes: str = ""


@dataclass
class StatementAnalysis:
    """Complete statement analysis result."""
    client_info: ClientInfo = field(default_factory=ClientInfo)
    statement_info: StatementInfo = field(default_factory=StatementInfo)
    cashflow: Cashflow = field(default_factory=Cashflow)
    loans_detected: list = field(default_factory=list)
    loan_analysis_summary: LoanAnalysisSummary = field(default_factory=LoanAnalysisSummary)
    analysis_confidence: AnalysisConfidence = field(default_factory=AnalysisConfidence)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)


class AIAnalyzer:
    """
    AI-powered M-Pesa statement analyzer using OpenAI.
    
    Extracts structured information including:
    - Client details
    - Statement period
    - Cashflow summary
    - Loan detection and analysis
    """
    
    # Max characters to send to OpenAI
    # gpt-5-mini has 400k context window (~100k tokens), we can send much more
    # 1.5M chars ≈ 375k tokens, leaving room for response
    MAX_TEXT_CHARS = 1500000
    
    def __init__(self):
        """Initialize the AI analyzer with OpenAI client."""
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        # Use gpt-5-mini for higher rate limits and excellent analysis capability
        self.model = "gpt-5-mini"
    
    def _truncate_text(self, text: str) -> str:
        """
        Truncate statement text intelligently to fit within token limits.
        
        Strategy:
        - Keep ALL header info (first pages have client info, period, balances)
        - Keep transaction data throughout (sample evenly if needed)
        - Keep summary sections (total in/out)
        """
        if len(text) <= self.MAX_TEXT_CHARS:
            return text
        
        # Split by page markers
        pages = text.split("--- Page ")
        
        if len(pages) <= 1:
            # No page markers, do simple truncation
            header_size = 30000
            footer_size = self.MAX_TEXT_CHARS - header_size - 200
            return text[:header_size] + "\n\n[... TRUNCATED ...]\n\n" + text[-footer_size:]
        
        # Reassemble with page markers
        result_pages = []
        total_chars = 0
        
        # Always keep first 3 pages (header info, client details)
        for i, page in enumerate(pages[:4]):
            if page.strip():
                prefix = "--- Page " if i > 0 else ""
                result_pages.append(prefix + page)
                total_chars += len(page) + 10
        
        # Calculate remaining budget
        remaining_budget = self.MAX_TEXT_CHARS - total_chars - 1000  # Buffer
        
        # Get remaining pages
        remaining_pages = pages[4:]
        
        if remaining_pages:
            # Calculate how many pages we can keep
            avg_page_size = sum(len(p) for p in remaining_pages) / len(remaining_pages) if remaining_pages else 0
            
            if avg_page_size > 0:
                pages_to_keep = int(remaining_budget / avg_page_size)
                
                if pages_to_keep >= len(remaining_pages):
                    # Keep all remaining pages
                    for i, page in enumerate(remaining_pages):
                        if page.strip():
                            result_pages.append("--- Page " + page)
                else:
                    # Sample pages evenly throughout + always keep last 2 pages
                    if pages_to_keep > 2:
                        # Keep sampled pages from middle
                        step = len(remaining_pages) / (pages_to_keep - 2)
                        indices = set()
                        for j in range(pages_to_keep - 2):
                            indices.add(int(j * step))
                        # Always include last 2 pages
                        indices.add(len(remaining_pages) - 2)
                        indices.add(len(remaining_pages) - 1)
                        
                        for idx in sorted(indices):
                            if idx < len(remaining_pages) and remaining_pages[idx].strip():
                                result_pages.append("--- Page " + remaining_pages[idx])
                    else:
                        # Just keep last pages
                        for page in remaining_pages[-2:]:
                            if page.strip():
                                result_pages.append("--- Page " + page)
                    
                    result_pages.insert(4, "\n[... SOME PAGES OMITTED FOR LENGTH ...]\n")
        
        truncated = "\n".join(result_pages)
        logger.info(f"Truncated statement from {len(text)} to {len(truncated)} chars ({len(pages)} pages)")
        return truncated
    
    def analyze_statement(self, statement_text: str) -> dict:
        """
        Analyze M-Pesa statement text using AI.
        
        Args:
            statement_text: Raw text extracted from M-Pesa PDF statement
            
        Returns:
            Dictionary containing structured analysis results
        """
        try:
            logger.info(f"Starting AI analysis of M-Pesa statement ({len(statement_text)} chars)")
            
            # STEP 1: Pre-extract ALL loan transactions BEFORE truncation
            # This ensures no loan data is missed even from truncated pages
            logger.info("Pre-extracting loan transactions from full text...")
            loan_transactions = extract_loan_transactions(statement_text)
            loan_summary = create_loan_summary(loan_transactions)
            
            loan_count = sum(len(txs) for txs in loan_transactions.values())
            logger.info(f"Pre-extracted {loan_count} loan transactions from {len(loan_transactions)} providers")
            
            # STEP 2: Truncate text if too large
            processed_text = self._truncate_text(statement_text)
            
            # STEP 3: Prepare the prompt with loan summary + statement text
            # Include pre-extracted loan data FIRST so AI prioritizes it
            full_prompt = ANALYSIS_PROMPT + "\n\n"
            full_prompt += "=" * 60 + "\n"
            full_prompt += loan_summary + "\n"
            full_prompt += "=" * 60 + "\n\n"
            full_prompt += "STATEMENT TEXT (may be truncated):\n\n---\n\n" + processed_text
            
            # Log prompt size for debugging
            estimated_tokens = len(full_prompt) // 4  # Rough estimate: 4 chars per token
            logger.info(f"Sending prompt to AI: {len(full_prompt)} chars (~{estimated_tokens} tokens)")
            
            # Call OpenAI API with retry logic for rate limits
            max_retries = 5
            base_delay = 2  # seconds
            
            for attempt in range(max_retries):
                try:
                    response = self.client.chat.completions.create(
                        model=self.model,
                        messages=[
                            {
                                "role": "developer",  # Reasoning models use 'developer' instead of 'system'
                                "content": "You are a financial analysis assistant that ONLY outputs valid JSON. Never include explanatory text outside the JSON structure. IMPORTANT: The PRE-EXTRACTED LOAN TRANSACTION DATA section contains raw transaction lines from ALL pages grouped by provider. Parse these lines carefully to extract loan amounts, dates, and repayment details. Each transaction block shows the original M-Pesa format with receipt numbers, dates, and amounts."
                            },
                            {
                                "role": "user",
                                "content": full_prompt
                            }
                        ],
                        response_format={"type": "json_object"},
                        max_completion_tokens=32768  # Increased for detailed loan analysis
                    )
                    break  # Success, exit retry loop
                    
                except RateLimitError as e:
                    if attempt < max_retries - 1:
                        # Exponential backoff: 2s, 4s, 8s, 16s, 32s
                        delay = base_delay * (2 ** attempt)
                        logger.warning(f"Rate limit hit, waiting {delay}s before retry {attempt + 2}/{max_retries}...")
                        time.sleep(delay)
                    else:
                        logger.error(f"Rate limit exceeded after {max_retries} retries: {e}")
                        raise
            
            # Parse the response
            result_text = response.choices[0].message.content
            
            # Handle empty or None response
            if not result_text:
                logger.error(f"AI returned empty response. Finish reason: {response.choices[0].finish_reason}")
                return self._get_error_response(f"AI returned empty response (finish_reason: {response.choices[0].finish_reason})")
            
            logger.info(f"AI response received ({len(result_text)} chars), finish_reason: {response.choices[0].finish_reason}")
            logger.debug(f"AI response preview: {result_text[:500]}...")
            
            # Parse JSON response
            analysis_result = json.loads(result_text)
            
            # Validate and ensure required structure
            validated_result = self._validate_and_normalize(analysis_result)
            
            logger.info("AI analysis completed successfully")
            return validated_result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AI response as JSON: {e}")
            return self._get_error_response(f"Failed to parse AI analysis: {str(e)}")
        except Exception as e:
            logger.error(f"AI analysis failed: {e}")
            return self._get_error_response(f"AI analysis error: {str(e)}")
    
    def _validate_and_normalize(self, result: dict) -> dict:
        """
        Validate and normalize the AI response to ensure consistent structure.
        
        Args:
            result: Raw parsed JSON from AI
            
        Returns:
            Normalized dictionary with all required fields
        """
        # Ensure all top-level keys exist
        normalized = {
            "client_info": {
                "name": result.get("client_info", {}).get("name"),
                "phone_number": result.get("client_info", {}).get("phone_number")
            },
            "statement_info": {
                "period_start": result.get("statement_info", {}).get("period_start"),
                "period_end": result.get("statement_info", {}).get("period_end"),
                "request_date": result.get("statement_info", {}).get("request_date")
            },
            "cashflow": {
                "total_money_in": float(result.get("cashflow", {}).get("total_money_in", 0) or 0),
                "total_money_out": float(result.get("cashflow", {}).get("total_money_out", 0) or 0),
                "net_cashflow": float(result.get("cashflow", {}).get("net_cashflow", 0) or 0),
                "opening_balance": result.get("cashflow", {}).get("opening_balance"),
                "closing_balance": result.get("cashflow", {}).get("closing_balance")
            },
            "loans_detected": [],
            "loan_analysis_summary": {
                "total_loans_detected": int(result.get("loan_analysis_summary", {}).get("total_loans_detected", 0) or 0),
                "total_borrowed": float(result.get("loan_analysis_summary", {}).get("total_borrowed", 0) or 0),
                "total_loan_repayments": float(result.get("loan_analysis_summary", {}).get("total_loan_repayments", 0) or 0),
                "has_active_loans": bool(result.get("loan_analysis_summary", {}).get("has_active_loans", False))
            },
            "analysis_confidence": {
                "overall": result.get("analysis_confidence", {}).get("overall", "medium"),
                "notes": result.get("analysis_confidence", {}).get("notes", "")
            }
        }
        
        # Process loans_detected array
        raw_loans = result.get("loans_detected", [])
        if raw_loans and isinstance(raw_loans, list):
            for loan in raw_loans:
                if isinstance(loan, dict):
                    normalized_loan = {
                        "credit_provider": loan.get("credit_provider", "Unknown"),
                        "loan_amount": float(loan.get("loan_amount", 0) or 0),
                        "disbursement_date": loan.get("disbursement_date"),
                        "receipt_number": loan.get("receipt_number"),
                        "installments_paid": [],
                        "total_repaid": float(loan.get("total_repaid", 0) or 0),
                        "estimated_remaining": float(loan.get("estimated_remaining", 0) or 0),
                        "repayment_status": loan.get("repayment_status", "unknown")
                    }
                    
                    # Process installments
                    raw_installments = loan.get("installments_paid", [])
                    if raw_installments and isinstance(raw_installments, list):
                        for installment in raw_installments:
                            if isinstance(installment, dict):
                                normalized_loan["installments_paid"].append({
                                    "amount": float(installment.get("amount", 0) or 0),
                                    "date": installment.get("date"),
                                    "receipt_number": installment.get("receipt_number")
                                })
                    
                    normalized["loans_detected"].append(normalized_loan)
        
        return normalized
    
    def _get_error_response(self, error_message: str) -> dict:
        """
        Return a properly structured error response.
        
        Args:
            error_message: Description of the error
            
        Returns:
            Dictionary with empty but valid structure
        """
        return {
            "client_info": {
                "name": None,
                "phone_number": None
            },
            "statement_info": {
                "period_start": None,
                "period_end": None,
                "request_date": None
            },
            "cashflow": {
                "total_money_in": 0.0,
                "total_money_out": 0.0,
                "net_cashflow": 0.0,
                "opening_balance": None,
                "closing_balance": None
            },
            "loans_detected": [],
            "loan_analysis_summary": {
                "total_loans_detected": 0,
                "total_borrowed": 0.0,
                "total_loan_repayments": 0.0,
                "has_active_loans": False
            },
            "analysis_confidence": {
                "overall": "low",
                "notes": f"Analysis failed: {error_message}"
            }
        }


# Singleton instance
_analyzer_instance = None


def get_ai_analyzer() -> AIAnalyzer:
    """Get or create the AI analyzer singleton instance."""
    global _analyzer_instance
    if _analyzer_instance is None:
        _analyzer_instance = AIAnalyzer()
    return _analyzer_instance
