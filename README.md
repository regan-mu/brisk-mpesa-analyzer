# M-Pesa Statement Analyzer

A comprehensive application for analyzing M-Pesa statements to understand cashflows and transaction behavior.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Frontend (HTML/CSS/JS)                        │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────────────┐ │
│  │ Upload Form │  │ PDF Viewer   │  │ Transaction Dashboard   │ │
│  └─────────────┘  └──────────────┘  └─────────────────────────┘ │
└────────────────────────────┬────────────────────────────────────┘
                             │ REST API
┌────────────────────────────▼────────────────────────────────────┐
│                      FastAPI Backend                             │
│  ┌────────────────┐  ┌───────────────┐  ┌────────────────────┐  │
│  │ Upload Router  │  │ Statement API │  │ Analysis API       │  │
│  └────────────────┘  └───────────────┘  └────────────────────┘  │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │                    Services Layer                           │ │
│  │  ┌─────────────────┐  ┌──────────────┐  ┌───────────────┐  │ │
│  │  │ PDF Processor   │  │ M-Pesa Parser│  │ AI Analyzer   │  │ │
│  │  │ (pikepdf/fitz)  │  │ (regex/text) │  │ (future)      │  │ │
│  │  └─────────────────┘  └──────────────┘  └───────────────┘  │ │
│  └────────────────────────────────────────────────────────────┘ │
└────────────────────────────┬────────────────────────────────────┘
                             │ SQLAlchemy ORM
┌────────────────────────────▼────────────────────────────────────┐
│                       PostgreSQL Database                        │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │  statements  │  │ transactions │  │ analysis_results       │ │
│  └──────────────┘  └──────────────┘  └────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Features

### Current (POC)
- ✅ Upload M-Pesa statement PDFs
- ✅ Handle password-protected PDFs (using pikepdf)
- ✅ Extract text from PDFs (using PyMuPDF)
- ✅ Parse M-Pesa transactions
- ✅ View extracted text
- ✅ Transaction categorization
- ✅ Basic analytics (totals, summaries)

### Future (AI-Powered)
- 🔜 AI-powered transaction categorization
- 🔜 Spending pattern analysis
- 🔜 Cash flow predictions
- 🔜 Anomaly detection
- 🔜 Natural language queries

## Tech Stack

- **Backend**: FastAPI (Python 3.10+)
- **Database**: PostgreSQL + SQLAlchemy ORM
- **PDF Processing**: 
  - pikepdf (password-protected PDFs)
  - PyMuPDF/fitz (text extraction)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript

## Project Structure

```
testApp/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI application
│   │   ├── config.py            # Configuration settings
│   │   ├── database.py          # Database connection
│   │   ├── models/              # SQLAlchemy models
│   │   │   ├── statement.py
│   │   │   └── transaction.py
│   │   ├── schemas/             # Pydantic schemas
│   │   │   ├── statement.py
│   │   │   └── transaction.py
│   │   ├── api/
│   │   │   └── routes/          # API endpoints
│   │   │       ├── upload.py
│   │   │       └── statements.py
│   │   └── services/            # Business logic
│   │       ├── pdf_processor.py
│   │       └── mpesa_parser.py
│   ├── requirements.txt
│   └── .env
├── frontend/
│   ├── index.html
│   ├── css/
│   │   └── styles.css
│   └── js/
│       └── app.js
├── uploads/                      # Uploaded files (auto-created)
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10+
- Docker & Docker Compose (for PostgreSQL)
- Git

### Installation

1. **Clone the repository**
   ```bash
   cd c:\Users\regan\Desktop\Brisk\testApp
   ```

2. **Start PostgreSQL**
   ```bash
   docker-compose up -d
   ```

3. **Set up Python environment**
   ```bash
   cd backend
   python -m venv venv
   
   # Windows
   .\venv\Scripts\activate
   
   # Linux/Mac
   source venv/bin/activate
   
   pip install -r requirements.txt
   ```

4. **Run the application**
   ```bash
   cd backend
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

5. **Access the application**
   - Frontend: http://localhost:8000
   - API Docs: http://localhost:8000/docs
   - Health Check: http://localhost:8000/health

## API Endpoints

### Upload
- `POST /api/upload/` - Upload M-Pesa statement PDF
- `POST /api/upload/{id}/unlock` - Unlock password-protected PDF
- `GET /api/upload/{id}/text` - Get extracted text from statement

### Statements
- `GET /api/statements/` - List all statements
- `GET /api/statements/{id}` - Get statement details
- `DELETE /api/statements/{id}` - Delete statement
- `POST /api/statements/{id}/parse` - Parse transactions from statement
- `GET /api/statements/{id}/transactions` - Get statement transactions
- `GET /api/statements/{id}/summary` - Get transaction summary/analytics

## How It Works

### PDF Processing Pipeline

1. **Upload**: User uploads PDF (optionally with password)
2. **Validation**: System validates file type and size
3. **Decryption**: If encrypted, pikepdf decrypts using provided password
4. **Extraction**: PyMuPDF extracts text from all pages
5. **Storage**: Text and metadata stored in PostgreSQL
6. **Parsing**: M-Pesa parser extracts individual transactions
7. **Analysis**: System calculates summaries and statistics

### Password-Protected PDFs

M-Pesa statements are typically password-protected (usually the phone number or ID number). The application handles this:

1. Attempts to open PDF without password
2. If encrypted, prompts user for password
3. Uses pikepdf to decrypt PDF in memory
4. Extracts text from decrypted content
5. Original file remains encrypted

## Database Schema

### statements
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| filename | VARCHAR | Stored filename (UUID) |
| original_filename | VARCHAR | Original upload name |
| file_path | VARCHAR | Storage path |
| file_size | INTEGER | Size in bytes |
| account_name | VARCHAR | Extracted account name |
| phone_number | VARCHAR | Extracted phone number |
| status | VARCHAR | Processing status |
| raw_text | TEXT | Extracted text content |
| total_money_in | FLOAT | Sum of incoming |
| total_money_out | FLOAT | Sum of outgoing |
| created_at | DATETIME | Upload timestamp |

### transactions
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| statement_id | INTEGER | Foreign key to statement |
| receipt_number | VARCHAR | M-Pesa receipt code |
| transaction_date | DATETIME | Transaction time |
| transaction_type | VARCHAR | Type (send, receive, etc.) |
| details | TEXT | Transaction description |
| other_party_name | VARCHAR | Recipient/sender name |
| money_in | FLOAT | Amount received |
| money_out | FLOAT | Amount sent |
| balance | FLOAT | Balance after transaction |

## Development

### Running Tests
```bash
cd backend
pytest
```

### Code Formatting
```bash
black app/
isort app/
```

## Future Enhancements

1. **AI Analysis**
   - Integration with OpenAI/Claude for intelligent categorization
   - Natural language queries ("Show me my largest expenses")
   - Spending predictions

2. **Enhanced Parsing**
   - Support for different M-Pesa statement formats
   - Multi-currency support
   - Merchant identification

3. **Visualization**
   - Charts and graphs
   - Spending trends
   - Category breakdown

4. **Export**
   - CSV/Excel export
   - PDF reports
   - Accounting software integration

## License

MIT License
