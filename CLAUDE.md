# Document Extraction Multi-Agent System - Architecture Guide

**Version**: 3.0.0 (StateGraph Pattern)
**Status**: Production Ready
**Last Updated**: November 2025

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Technology Stack](#technology-stack)
4. [Directory Structure](#directory-structure)
5. [Key Components](#key-components)
6. [Workflow Patterns](#workflow-patterns)
7. [Configuration](#configuration)
8. [Development Guide](#development-guide)
9. [Common Tasks](#common-tasks)
10. [Debugging](#debugging)

---

## Overview

This is a production-ready document extraction system that transforms unstructured documents (PDFs, images, Office files) into clean, structured JSON/CSV data. It leverages LangGraph 1.0's StateGraph pattern for deterministic, cost-efficient workflows with human-in-the-loop approval.

### Key Highlights

- **StateGraph Workflow**: Explicit, deterministic execution with 60-70% cost reduction
- **4-Step Wizard UI**: Streamlit interface with intuitive flow
- **Interactive Schema Editor**: Table-based editing with field customization
- **Human Approval**: Built-in workflow pause for schema review
- **Multiple Outputs**: JSON and CSV export formats
- **LlamaParse Integration**: Advanced document parsing with OCR and table extraction
- **FastAPI REST API**: Granular endpoints for each operation
- **SQLite Persistence**: Workflow checkpointing for resumption

---

## Architecture

### High-Level Workflow

```
User Input (Document + Template)
    |
    v
Parse Node
  - Use LlamaParse to parse documents
  - Handle PDFs, images, Office files
  - Extract text, tables, structure
  - Save to /parsed directory
    |
    v
Schema Generation Node
  - Analyze template structure
  - Infer field types
  - Enhance with LLM
  - Save to /schema directory
    |
    v
Approval Node
  - INTERRUPT (wait for human review)
  - UI displays schema for editing
  - User can modify fields
  - Must approve to proceed
    |
    +-- APPROVE --> Extract Node
    |
    +-- REJECT --> Regenerate Schema (loop)
    |
    v
Extract Node
  - Use LLM with structured output
  - Validate against schema
  - Save to /extracted directory
    |
    v
Output: Structured Data (JSON)
```

---

## Technology Stack

### Core AI/ML

- **LangChain 1.0.2**: AI framework for agents and tools
- **LangGraph 1.0.1**: StateGraph workflow engine
- **LangGraph Checkpoint 3.0.0**: SQLite-based persistence
- **OpenAI 1.66.3+**: GPT models for extraction
- **LlamaParse**: Advanced document parsing with OCR

### API & Web

- **FastAPI 0.104.0+**: REST API server
- **Uvicorn 0.24.0+**: ASGI server
- **Streamlit 1.28.0+**: Web UI

### Data Processing

- **Pandas**: Data manipulation and analysis
- **Pydantic 2.0.0+**: Type validation and serialization
- **OpenPyXL**: Excel file handling

### Persistence

- **SQLite**: Workflow state checkpointing
- **aiosqlite**: Async SQLite support

---

## Directory Structure

```
extractor_agent_v1/
├── Core Implementation
│   ├── api.py                  # FastAPI application
│   ├── workflow_stategraph.py   # StateGraph workflow
│   ├── config.py                # Settings and configuration
│   ├── models.py                # Pydantic data models
│   ├── utils.py                 # Helper functions
│   └── requirements.txt         # Python dependencies
│
├── Agent & Tools
│   ├── agents.py                # Agent creation functions
│   ├── tools.py                 # Tool implementations
│   ├── prompts.py               # LLM system prompts
│   └── parser.py                # LlamaParse client config
│
├── User Interface
│   └── ui/app.py                # Streamlit wizard UI
│
├── Data Directories
│   ├── uploads/                 # User-uploaded documents
│   │   └── templates/           # Extraction templates
│   ├── parsed/                  # Parsed markdown files
│   ├── schema/                  # Generated JSON schemas
│   └── extracted/               # Extracted data (JSON)
│
├── Configuration
│   ├── .env                     # API keys
│   ├── .gitignore              # Git ignore rules
│   └── extractor.db            # SQLite checkpoint database
│
└── Testing & Docs
    ├── test_workflow.py        # Integration tests
    ├── README.md               # User documentation
    └── CLAUDE.md               # This architecture guide
```

---

## Key Components

### 1. API Layer (api.py)

FastAPI application with 20+ endpoints organized by function.

**File Management Endpoints:**
- `POST /upload/document` - Upload source documents
- `POST /upload/template` - Upload extraction templates
- `GET /files/documents` - List all uploaded documents
- `GET /files/templates` - List all uploaded templates
- `GET /download/{type}/{filename}` - Download files

**Workflow Endpoints:**
- `POST /extract` - Start complete extraction workflow
- `GET /status/{thread_id}` - Get workflow status
- `POST /approve-schema` - Approve or reject schema

**Granular Endpoints (for advanced use):**
- `POST /parse` - Parse document independently
- `POST /generate-schema` - Generate schema independently
- `POST /extract-data` - Extract data independently
- `PUT /schema/{filename}` - Update schema

**Utility Endpoints:**
- `GET /` - API information
- `GET /health` - Health check

**Running the API:**
```bash
python api.py
# API at http://localhost:8000
# Docs at http://localhost:8000/docs
```

### 2. Workflow Engine (workflow_stategraph.py)

Core StateGraph implementation with persistence.

**Key Classes and Functions:**

```
ExtractionState (TypedDict)
  - document_path: str
  - template_path: str
  - parsed_content: Optional[str]
  - parsed_file_path: Optional[str]
  - schema: Optional[Dict[str, Any]]
  - schema_file_path: Optional[str]
  - extracted_data: Optional[Dict[str, Any]]
  - extracted_file_path: Optional[str]
  - current_step: Literal["parse", "schema", "approval", "extract", "complete", "error"]
  - requires_approval: bool
  - approval_feedback: Optional[str]
  - thread_id: str
  - status: str
  - error: Optional[str]
  - retry_count: int
  - created_at: str
  - updated_at: str

Node Functions:
  - parse_node(state): Calls ParseDocumentTool
  - generate_schema_node(state): Calls GenerateSchemaTool
  - await_approval_node(state): Marks workflow as awaiting approval
  - extract_node(state): Calls ExtractDataTool

Conditional Routing:
  - should_continue_after_approval(state): Routes based on feedback
    Returns: "extract" | "regenerate" | "waiting"

Execution Functions:
  - run_extraction_workflow_stategraph(): Start workflow
  - continue_workflow_after_approval_stategraph(): Continue after approval
  - get_workflow_status_stategraph(): Get current status
```

**SQLite Checkpointing:**
All workflow state is persisted to extractor.db, allowing:
- Workflow resumption after server restart
- Historical tracking of all extractions
- Thread-safe concurrent workflows

### 3. Tools Layer (tools.py)

Three specialized tools that do the actual work.

**ParseDocumentTool:**
- Parses documents using LlamaParse
- Supported formats: PDF, DOC, DOCX, JPG, JPEG, PNG
- Features: OCR, high-resolution image handling, table extraction
- Output: Markdown file saved to /parsed directory
- Returns: ParseResult(success, parsed_content, parsed_file_path)

**GenerateSchemaTool:**
- Analyzes template files (CSV, XLSX)
- Infers field types from column names and data
- Enhances descriptions using LLM
- Output: JSON schema saved to /schema directory
- Returns: SchemaResult(success, schema, schema_file_path)

**ExtractDataTool:**
- Extracts structured data using LLM with structured output
- Creates Pydantic model from schema for type safety
- Validates extracted data against schema
- Output: JSON file saved to /extracted directory
- Returns: ExtractionResult(success, extracted_data, extracted_file_path)

### 4. Configuration (config.py)

Pydantic BaseSettings with environment variable support.

**API Configuration:**
```python
APP_NAME = "Document Extraction Multi-Agent System"
VERSION = "3.0.0"
API_HOST = "0.0.0.0"
API_PORT = 8000
DEBUG = True
```

**LLM Configuration:**
```python
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = "gpt-4o-mini"
OPENAI_TEMPERATURE = 0.0
OPENAI_MAX_TOKENS = 4096
OPENAI_REQUEST_TIMEOUT = 60
```

**LlamaParse Configuration:**
```python
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY", "")
LLAMA_PARSE_MODE = "parse_page_with_agent"
LLAMA_PARSE_MODEL = "gemini-2.5-flash"
```

**Directory Configuration:**
```python
PARSED_DIR = BASE_DIR / "parsed"
SCHEMA_DIR = BASE_DIR / "schema"
EXTRACTED_DIR = BASE_DIR / "extracted"
UPLOADS_DIR = BASE_DIR / "uploads"
DATABASE_PATH = BASE_DIR / "extractor.db"
```

**Upload Limits:**
```python
MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB
ALLOWED_DOCUMENT_TYPES = [".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"]
ALLOWED_TEMPLATE_TYPES = [".csv", ".xlsx", ".xls"]
```

### 5. Models (models.py)

Pydantic models for type safety and validation.

**Result Models:**
- ParseResult: success, parsed_content, parsed_file_path, error
- SchemaResult: success, schema_data, schema_file_path, error
- ExtractionResult: success, extracted_data, extracted_file_path, error

**State Models:**
- WorkflowState: Lightweight state tracker for API monitoring

**Schema Models:**
- FieldDefinition: name, type, description, required, example
- ExtractionSchema: schema_name, description, fields, version

**Status Constants:**
- WorkflowStatus.STARTED
- WorkflowStatus.PARSING
- WorkflowStatus.SCHEMA_GENERATION
- WorkflowStatus.AWAITING_APPROVAL
- WorkflowStatus.EXTRACTING
- WorkflowStatus.COMPLETED
- WorkflowStatus.FAILED

### 6. UI Layer (ui/app.py)

Streamlit-based 4-step wizard interface.

**Tab 1: Document Management**
- Upload documents
- Parse with LlamaParse
- View and edit parsed content
- Download parsed markdown

**Tab 2: Template & Schema**
- Upload templates (CSV, XLSX)
- Generate schemas automatically
- Edit fields interactively (name, type, required, description)
- Save edited schemas

**Tab 3: Extraction**
- Select parsed files and schemas
- Run extraction
- View extracted data

**Tab 4: Results**
- Table view (formatted and readable)
- JSON view (syntax-highlighted)
- Side-by-side comparison
- Download JSON or CSV

**Running the UI:**
```bash
cd ui
streamlit run app.py
# Opens at http://localhost:8501
```

---

## Workflow Patterns

### Pattern 1: Complete Workflow (Most Common)

```python
from workflow_stategraph import (
    run_extraction_workflow_stategraph,
    continue_workflow_after_approval_stategraph,
    get_workflow_status_stategraph
)

# Step 1: Start workflow (runs until approval pause)
result = run_extraction_workflow_stategraph(
    document_path="/uploads/invoice.pdf",
    template_path="/uploads/templates/template.xlsx",
    thread_id="unique_id_123"
)
# Workflow pauses at approval node
# Returns: requires_approval=True, current_step="approval"

# Step 2: Poll status (optional)
status = get_workflow_status_stategraph("unique_id_123")
print(f"Current step: {status['current_step']}")
print(f"Schema: {status['schema']}")

# Step 3: Continue after approval
final_result = continue_workflow_after_approval_stategraph(
    thread_id="unique_id_123",
    feedback="approve"  # or "reject"
)
# Workflow resumes and completes
# Returns: extracted_data, extracted_file_path
```

### Pattern 2: Granular Operations

For advanced use cases where you need independent operations:

```python
from tools import ParseDocumentTool, GenerateSchemaTool, ExtractDataTool

# Step 1: Parse only
parse_tool = ParseDocumentTool()
parse_result = parse_tool._run("/uploads/document.pdf")
# Returns: parsed_content, parsed_file_path

# Step 2: Generate schema only
schema_tool = GenerateSchemaTool()
schema_result = schema_tool._run("/uploads/templates/template.xlsx")
# Returns: schema, schema_file_path

# Step 3: Extract only
extract_tool = ExtractDataTool()
extract_result = extract_tool._run(
    parsed_content=parse_result["parsed_content"],
    schema=schema_result["schema"]
)
# Returns: extracted_data, extracted_file_path
```

### Pattern 3: REST API

For external integrations:

```bash
# Start workflow
curl -X POST http://localhost:8000/extract \
  -H "Content-Type: application/json" \
  -d '{
    "document_path": "/uploads/doc.pdf",
    "template_path": "/uploads/templates/template.xlsx",
    "thread_id": "custom_id"
  }'
# Returns: thread_id, status="started"

# Poll status
curl http://localhost:8000/status/custom_id
# Returns: current_step, requires_approval, schema, etc.

# Approve schema
curl -X POST http://localhost:8000/approve-schema \
  -H "Content-Type: application/json" \
  -d '{"thread_id": "custom_id", "feedback": "approve"}'

# Poll until completion
# Eventually returns: status="completed", extracted_file_path
```

---

## Configuration

### Environment Variables (.env)

Required:
```bash
OPENAI_API_KEY=sk-YOUR_KEY_HERE
LLAMA_CLOUD_API_KEY=llx-YOUR_KEY_HERE
```

Optional:
```bash
LLAMA_CLOUD_PROJECT_ID=your_project_id
LLAMA_CLOUD_ORG_ID=your_org_id
```

### Settings Customization

Edit config.py to change:

**LLM Model:**
```python
OPENAI_MODEL = "gpt-4-turbo"  # More capable but more expensive
# or
OPENAI_MODEL = "gpt-3.5-turbo"  # Cheaper
```

**Temperature (for consistency):**
```python
OPENAI_TEMPERATURE = 0.0  # Deterministic
# vs
OPENAI_TEMPERATURE = 0.5  # More creative
```

**File Upload Size:**
```python
MAX_UPLOAD_SIZE = 100 * 1024 * 1024  # Increase to 100 MB
```

**Add New File Types:**
```python
ALLOWED_DOCUMENT_TYPES = [".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png", ".txt"]
```

**Change Parsing Model:**
```python
LLAMA_PARSE_MODEL = "gemini-2.5-pro"  # More capable
# or
LLAMA_PARSE_MODEL = "openai"
```

---

## Development Guide

### Initial Setup

```bash
# 1. Clone/download project
cd extractor_agent_v1

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env file
cat > .env << EOF
OPENAI_API_KEY=sk-YOUR_KEY
LLAMA_CLOUD_API_KEY=llx-YOUR_KEY
EOF

# 5. Verify installation
python -c "from config import validate_settings; validate_settings()"
```

### Adding a New Tool

1. Create tool class in `tools.py`:
```python
class MyNewTool(BaseTool):
    name: str = "my_new_tool"
    description: str = "Does something useful"
    
    def _run(self, input_param: str) -> Dict[str, Any]:
        try:
            # Your implementation
            return {"success": True, "result": result_value}
        except Exception as e:
            return {"success": False, "error": str(e)}
```

2. Create agent in `agents.py`:
```python
def create_my_agent() -> CompiledStateGraph:
    return _build_agent(MY_AGENT_PROMPT, [my_new_tool])
```

3. Add prompt in `prompts.py`:
```python
MY_AGENT_PROMPT = """You are a specialized agent for...

Your responsibilities:
1. ...
2. ...

Guidelines:
- ...
- ...
"""
```

### Adding a Workflow Node

1. Create node function in `workflow_stategraph.py`:
```python
def my_node(state: ExtractionState) -> ExtractionState:
    print(f"MY NODE: Starting...")
    try:
        # Do work
        my_result = do_something(state)
        
        return {
            **state,
            "my_field": my_result,
            "current_step": "next_step",
            "status": WorkflowStatus.SOME_STATUS,
            "updated_at": get_timestamp(),
        }
    except Exception as e:
        return {
            **state,
            "current_step": "error",
            "status": WorkflowStatus.FAILED,
            "error": str(e),
            "updated_at": get_timestamp(),
        }
```

2. Register node in `build_extraction_workflow()`:
```python
workflow.add_node("my_node", my_node)
workflow.add_edge("previous_node", "my_node")
workflow.add_edge("my_node", "next_node")
```

### Adding API Endpoints

In `api.py`:

```python
@app.post("/my-operation", response_model=MyResponse)
async def my_operation(request: MyRequest):
    """Description of what this endpoint does."""
    try:
        # Implementation
        result = do_something(request.param)
        
        return MyResponse(
            success=True,
            result=result
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

### Code Organization Principles

1. **No nested agents**: Nodes call tools directly, not agents
2. **Explicit state**: Always use TypedDict for state
3. **Linear edges**: Prefer explicit edges over complex conditionals
4. **Error handling**: Always catch exceptions and update state
5. **Logging**: Use print() for progress (visible in logs)
6. **Type hints**: All functions must have type hints
7. **Documentation**: Docstrings for all public functions

---

## Common Tasks

### Task: Modify Schema Before Extraction

1. Get workflow status to retrieve schema:
```python
status = get_workflow_status_stategraph("thread_id")
schema = status["schema"]
```

2. Allow user to modify schema (UI already supports this)

3. Save modified schema:
```python
response = requests.put(
    f"http://localhost:8000/schema/{schema_filename}",
    json=modified_schema
)
```

4. Continue workflow:
```python
continue_workflow_after_approval_stategraph("thread_id", "approve")
```

### Task: Customize Extraction Prompts

Edit `prompts.py` and modify EXTRACTOR_AGENT_PROMPT:

```python
EXTRACTOR_AGENT_PROMPT = """You are a Data Extractor Agent...

Custom Guidelines for Your Domain:
- Always preserve monetary amounts with 2 decimal places
- If a field is missing, mark as null (not empty string)
- Validate dates are in YYYY-MM-DD format
- For arrays, preserve order
- For complex objects, flatten when appropriate
"""
```

### Task: Add Custom Validation

Enhance FieldDefinition in models.py:

```python
class FieldDefinition(ModelBase):
    name: str
    type: str
    description: Optional[str]
    required: bool
    example: Optional[str]
    # NEW VALIDATION FIELDS:
    pattern: Optional[str]              # Regex pattern
    min_length: Optional[int]           # For strings
    max_length: Optional[int]
    min_value: Optional[float]          # For numbers
    max_value: Optional[float]
    allowed_values: Optional[List[str]] # Enum values
```

Then add validation in ExtractDataTool._create_pydantic_model().

### Task: Implement Result Caching

Add caching to expensive operations:

```python
from functools import lru_cache
from datetime import datetime

class CachedSchema:
    def __init__(self):
        self._cache = {}
        self._timestamps = {}
    
    def get(self, template_path: str):
        # Check if template file has been modified
        mtime = Path(template_path).stat().st_mtime
        cache_key = str(mtime)
        
        if cached := self._cache.get(template_path):
            if self._timestamps.get(template_path) == cache_key:
                return cached
        
        # Generate new
        result = self._generate(template_path)
        self._cache[template_path] = result
        self._timestamps[template_path] = cache_key
        return result
```

### Task: Use Different LLM for Each Step

In config.py:

```python
# Use optimal model for each step
PARSE_MODEL = "gpt-4o-mini"        # Fast, cheap
SCHEMA_MODEL = "gpt-4-turbo"       # More analytical
EXTRACTION_MODEL = "gpt-4o-mini"   # Excellent structured output
```

Then update tools:

```python
class GenerateSchemaTool:
    def _enhance_schema_with_llm(self):
        llm = init_chat_model(
            settings.SCHEMA_MODEL,  # Use schema-specific model
            model_provider="openai"
        )
```

---

## Debugging

### Enable Debug Mode

In config.py:
```python
DEBUG = True
```

In api.py startup:
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.DEBUG:
        print("DEBUG MODE ENABLED")
```

### Monitor Workflow Progress

```python
from workflow_stategraph import get_workflow_status_stategraph
import json

thread_id = "your_thread_id"
status = get_workflow_status_stategraph(thread_id)

print(f"Current step: {status['current_step']}")
print(f"Status: {status['status']}")
print(f"Requires approval: {status['requires_approval']}")
print(f"Error: {status.get('error')}")
print(json.dumps(status, indent=2))
```

### Check SQLite Database

```bash
# Open database
sqlite3 extractor.db

# View all threads
SELECT DISTINCT json_extract(value, '$.thread_id') as thread_id,
       json_extract(value, '$.status') as status,
       json_extract(value, '$.current_step') as step
FROM checkpoints;

# View specific thread
SELECT json_extract(value, '$.status'),
       json_extract(value, '$.current_step'),
       json_extract(value, '$.error')
FROM checkpoints
WHERE json_extract(value, '$.thread_id') = 'thread_id_here'
ORDER BY pk DESC LIMIT 1;
```

### Test Individual Components

```bash
# Test Parse Tool
python << 'EOF'
from tools import ParseDocumentTool
tool = ParseDocumentTool()
result = tool._run('docs/sample.pdf')
print(f"Success: {result['success']}")
print(f"File: {result.get('parsed_file_path')}")
EOF

# Test API Health
curl http://localhost:8000/health

# Test Workflow
python test_workflow.py

# View API logs
# (API logs print to console by default)
```

### Common Issues and Solutions

**Issue: LLAMA_CLOUD_API_KEY not found**
```
Solution: 
1. Create .env file in project root
2. Add: LLAMA_CLOUD_API_KEY=llx-YOUR_KEY
3. Restart API
```

**Issue: Workflow not found after server restart**
```
Solution: 
- Workflows persist in extractor.db
- Check database: sqlite3 extractor.db
- If corrupted, delete extractor.db (loses history)
```

**Issue: API connection refused**
```
Solution:
1. Check API running: ps aux | grep api.py
2. Check port: lsof -i :8000
3. Try: python api.py
4. Check firewall: sudo ufw allow 8000
```

**Issue: Schema generation fails**
```
Solution:
1. Verify template has headers in first row
2. Verify file is valid CSV or XLSX
3. Check template not empty
4. View API logs for LLM error
```

**Issue: Extraction produces empty/null results**
```
Solution:
1. Check parsed_content not empty
2. Verify schema matches document structure
3. Try custom extraction_prompt parameter
4. Check LLM hasn't hit token limits
5. Increase OPENAI_MAX_TOKENS in config
```

**Issue: File upload fails with "413 Payload too large"**
```
Solution:
1. Check file size < MAX_UPLOAD_SIZE
2. Increase MAX_UPLOAD_SIZE in config.py
3. Restart API
```

---

## Performance Tuning

### Cost Optimization

- Use gpt-4o-mini (same quality as gpt-4 for extraction at 1/10 cost)
- Cache schemas when processing similar templates
- Batch process documents before approval

### Speed Optimization

- Parse multiple documents in parallel using BackgroundTasks
- Use faster models: gpt-3.5-turbo for preprocessing
- Implement early stopping for validation errors
- Cache LLM responses when possible

### Reliability

- Always verify requires_approval before continuing workflow
- Implement exponential backoff for LLM retries
- Log all errors with full stack trace
- Use SQLite checkpointer (already configured)

---

## References

### Documentation

- **LangChain**: https://docs.langchain.com
- **LangGraph**: https://langchain-ai.github.io/langgraph
- **FastAPI**: https://fastapi.tiangolo.com
- **Streamlit**: https://docs.streamlit.io
- **LlamaParse**: https://docs.cloud.llamaindex.ai

### Quick File Reference

| File | Purpose |
|------|---------|
| api.py | REST API endpoints and request handling |
| workflow_stategraph.py | StateGraph workflow logic and node definitions |
| tools.py | Tool implementations for parse, schema, extract |
| config.py | Configuration, settings, environment variables |
| models.py | Pydantic models for type safety |
| agents.py | Agent factory functions |
| prompts.py | System prompts for LLM agents |
| parser.py | LlamaParse client configuration |
| ui/app.py | Streamlit 4-step wizard interface |
| utils.py | Helper functions for file operations |

---

**Last Updated**: November 2025
**Status**: Production Ready
**Version**: 3.0.0 (StateGraph Enhanced)
