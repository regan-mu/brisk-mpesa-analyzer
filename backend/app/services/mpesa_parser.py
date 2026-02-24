"""
M-Pesa Statement Parser Service.

This service handles parsing of extracted text from M-Pesa statements
and converting them into structured transaction data.

M-Pesa statement format typically includes:
- Header with account details
- Transaction rows with: Date, Receipt No, Details, Amount In/Out, Balance
"""
import re
from typing import List, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


@dataclass
class ParsedTransaction:
    """Parsed transaction data."""
    receipt_number: Optional[str] = None
    transaction_date: Optional[datetime] = None
    details: str = ""
    transaction_type: str = "other"
    other_party_name: Optional[str] = None
    other_party_phone: Optional[str] = None
    money_in: float = 0.0
    money_out: float = 0.0
    balance: Optional[float] = None
    transaction_fee: float = 0.0
    status: str = "completed"
    raw_data: str = ""


@dataclass
class StatementMetadata:
    """Parsed statement metadata."""
    account_name: Optional[str] = None
    phone_number: Optional[str] = None
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None


@dataclass
class ParseResult:
    """Result of statement parsing."""
    success: bool
    metadata: StatementMetadata = field(default_factory=StatementMetadata)
    transactions: List[ParsedTransaction] = field(default_factory=list)
    error_message: Optional[str] = None
    total_money_in: float = 0.0
    total_money_out: float = 0.0


class MpesaParser:
    """
    Parser for M-Pesa statement text.
    
    Handles various M-Pesa statement formats and extracts:
    - Account metadata
    - Individual transactions
    - Summary statistics
    """
    
    # Common patterns for M-Pesa statements
    PHONE_PATTERN = re.compile(r'(?:254|\+254|0)?([17]\d{8})', re.IGNORECASE)
    RECEIPT_PATTERN = re.compile(r'([A-Z]{2,3}[A-Z0-9]{7,10})', re.IGNORECASE)
    AMOUNT_PATTERN = re.compile(r'[\d,]+\.?\d*')
    DATE_PATTERNS = [
        re.compile(r'(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AP]M)?)', re.IGNORECASE),
        re.compile(r'(\d{1,2}\s+\w{3}\s+\d{4})\s+(\d{1,2}:\d{2}(?::\d{2})?)', re.IGNORECASE),
        re.compile(r'(\d{4}[-/]\d{1,2}[-/]\d{1,2})\s+(\d{1,2}:\d{2}(?::\d{2})?)', re.IGNORECASE),
    ]
    
    # Transaction type keywords
    TRANSACTION_KEYWORDS = {
        'send_money': ['sent to', 'send money', 'transferred to', 'transfer to'],
        'receive_money': ['received from', 'receive money', 'transferred from'],
        'pay_bill': ['pay bill', 'paybill', 'paid to'],
        'buy_goods': ['buy goods', 'merchant', 'till'],
        'withdraw': ['withdraw', 'cash out', 'agent withdraw', 'atm'],
        'deposit': ['deposit', 'cash in', 'agent deposit'],
        'airtime': ['airtime', 'safaricom', 'topup'],
        'bank_transfer': ['bank', 'to bank', 'from bank'],
        'reversal': ['reversal', 'reversed', 'refund'],
        'charge': ['charge', 'fee', 'transaction cost'],
    }
    
    def __init__(self):
        """Initialize the parser."""
        pass
    
    def parse(self, text: str) -> ParseResult:
        """
        Parse M-Pesa statement text.
        
        Args:
            text: Raw text extracted from PDF
            
        Returns:
            ParseResult with metadata and transactions
        """
        if not text or not text.strip():
            return ParseResult(
                success=False,
                error_message="No text provided for parsing"
            )
        
        try:
            # Extract metadata
            metadata = self._extract_metadata(text)
            
            # Extract transactions
            transactions = self._extract_transactions(text)
            
            # Calculate totals
            total_in = sum(t.money_in for t in transactions)
            total_out = sum(t.money_out for t in transactions)
            
            return ParseResult(
                success=True,
                metadata=metadata,
                transactions=transactions,
                total_money_in=total_in,
                total_money_out=total_out
            )
            
        except Exception as e:
            logger.error(f"Error parsing M-Pesa statement: {e}")
            return ParseResult(
                success=False,
                error_message=f"Parsing error: {str(e)}"
            )
    
    def _extract_metadata(self, text: str) -> StatementMetadata:
        """Extract statement metadata from text."""
        metadata = StatementMetadata()
        
        # Extract phone number
        phone_match = self.PHONE_PATTERN.search(text)
        if phone_match:
            metadata.phone_number = f"254{phone_match.group(1)}"
        
        # Extract account name (usually appears near start)
        # Look for patterns like "Customer Name: John Doe" or "Account Name: John Doe"
        name_patterns = [
            re.compile(r'(?:customer|account|name)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)', re.IGNORECASE),
            re.compile(r'(?:dear|hello)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)', re.IGNORECASE),
        ]
        for pattern in name_patterns:
            match = pattern.search(text)
            if match:
                metadata.account_name = match.group(1).title()
                break
        
        # Extract statement period
        period_pattern = re.compile(
            r'(?:statement\s+period|period)[:\s]+(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\s*(?:to|-)\s*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})',
            re.IGNORECASE
        )
        period_match = period_pattern.search(text)
        if period_match:
            try:
                metadata.period_start = self._parse_date(period_match.group(1))
                metadata.period_end = self._parse_date(period_match.group(2))
            except:
                pass
        
        return metadata
    
    def _extract_transactions(self, text: str) -> List[ParsedTransaction]:
        """Extract individual transactions from text."""
        transactions = []
        
        # Split text into lines
        lines = text.split('\n')
        
        current_transaction = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Check if this line contains a receipt number (likely start of transaction)
            receipt_match = self.RECEIPT_PATTERN.search(line)
            if receipt_match:
                # Save previous transaction if exists
                if current_transaction and (current_transaction.money_in > 0 or current_transaction.money_out > 0):
                    transactions.append(current_transaction)
                
                # Start new transaction
                current_transaction = ParsedTransaction(
                    receipt_number=receipt_match.group(1),
                    raw_data=line
                )
                
                # Try to extract date from same line
                for date_pattern in self.DATE_PATTERNS:
                    date_match = date_pattern.search(line)
                    if date_match:
                        try:
                            date_str = f"{date_match.group(1)} {date_match.group(2)}"
                            current_transaction.transaction_date = self._parse_datetime(date_str)
                        except:
                            pass
                        break
                
                # Extract amounts
                amounts = self._extract_amounts(line)
                if len(amounts) >= 2:
                    # Usually: amount_in, amount_out or amount, balance
                    current_transaction.money_in = amounts[0] if amounts[0] > 0 else 0
                    current_transaction.money_out = amounts[1] if len(amounts) > 1 and amounts[0] == 0 else 0
                    if len(amounts) > 2:
                        current_transaction.balance = amounts[-1]
                elif len(amounts) == 1:
                    # Need to determine if in or out based on context
                    if any(kw in line.lower() for kw in ['received', 'deposit', 'from']):
                        current_transaction.money_in = amounts[0]
                    else:
                        current_transaction.money_out = amounts[0]
                
                # Determine transaction type and extract details
                current_transaction.transaction_type = self._determine_transaction_type(line)
                current_transaction.details = self._clean_details(line)
                
                # Try to extract other party info
                party_info = self._extract_party_info(line)
                current_transaction.other_party_name = party_info[0]
                current_transaction.other_party_phone = party_info[1]
            
            elif current_transaction:
                # This might be a continuation of the previous transaction
                current_transaction.raw_data += f" {line}"
                current_transaction.details += f" {self._clean_details(line)}"
        
        # Don't forget the last transaction
        if current_transaction and (current_transaction.money_in > 0 or current_transaction.money_out > 0):
            transactions.append(current_transaction)
        
        return transactions
    
    def _extract_amounts(self, text: str) -> List[float]:
        """Extract monetary amounts from text."""
        amounts = []
        matches = self.AMOUNT_PATTERN.findall(text)
        
        for match in matches:
            try:
                # Remove commas and convert to float
                amount = float(match.replace(',', ''))
                if amount > 0:  # Filter out zeros and very small numbers
                    amounts.append(amount)
            except ValueError:
                continue
        
        return amounts
    
    def _determine_transaction_type(self, text: str) -> str:
        """Determine the type of transaction based on text content."""
        text_lower = text.lower()
        
        for tx_type, keywords in self.TRANSACTION_KEYWORDS.items():
            if any(kw in text_lower for kw in keywords):
                return tx_type
        
        return "other"
    
    def _extract_party_info(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        """Extract other party name and phone from transaction text."""
        name = None
        phone = None
        
        # Extract phone number
        phone_match = self.PHONE_PATTERN.search(text)
        if phone_match:
            phone = f"254{phone_match.group(1)}"
        
        # Try to extract name (usually in format "to NAME" or "from NAME")
        name_patterns = [
            re.compile(r'(?:to|from)\s+([A-Z][A-Z\s]+?)(?:\s+\d|$)', re.IGNORECASE),
            re.compile(r'(?:to|from)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)', re.IGNORECASE),
        ]
        for pattern in name_patterns:
            match = pattern.search(text)
            if match:
                name = match.group(1).strip().title()
                break
        
        return name, phone
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse a date string into datetime."""
        formats = [
            '%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%d/%m/%y',
            '%d %b %Y', '%d %B %Y'
        ]
        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue
        return None
    
    def _parse_datetime(self, datetime_str: str) -> Optional[datetime]:
        """Parse a datetime string into datetime."""
        formats = [
            '%d/%m/%Y %H:%M:%S', '%d-%m-%Y %H:%M:%S',
            '%d/%m/%Y %H:%M', '%d-%m-%Y %H:%M',
            '%d/%m/%y %H:%M:%S', '%d/%m/%y %H:%M',
            '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M',
            '%d %b %Y %H:%M:%S', '%d %b %Y %H:%M',
            '%d/%m/%Y %I:%M %p', '%d-%m-%Y %I:%M %p',
        ]
        for fmt in formats:
            try:
                return datetime.strptime(datetime_str.strip(), fmt)
            except ValueError:
                continue
        return None
    
    def _clean_details(self, text: str) -> str:
        """Clean transaction details text."""
        # Remove receipt numbers
        text = self.RECEIPT_PATTERN.sub('', text)
        # Remove amounts (numbers with commas and decimals)
        text = re.sub(r'[\d,]+\.\d{2}', '', text)
        # Remove extra whitespace
        text = ' '.join(text.split())
        return text.strip()
