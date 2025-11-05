# Document Extraction Multi-Agent System

**Version 3.0.0 with Memory** - StateGraph Pattern with Learning Capabilities

## Overview
A production-ready document extraction system built on LangGraph 1.0's StateGraph pattern with intelligent memory capabilities. The system parses documents using LlamaParse, generates schemas from templates, pauses for human validation, and extracts structured JSON/CSV outputs. It learns from every extraction, remembers successful patterns, and provides intelligent suggestions to improve efficiency over time. FastAPI powers the REST API, while a Streamlit wizard provides an intuitive 4-step interface for document processing.

## Key Features
- **StateGraph Workflow** - Deterministic, explicit execution with SQLite persistence for workflow resumption
- **Memory System** - Learn from extractions and provide intelligent schema suggestions
- **Human-in-the-Loop** - Built-in approval step for schema validation before extraction
- **Schema Reuse** - Save and reuse successful extraction schemas automatically
- **User Preferences** - Personalized settings and defaults per user
- **Analytics & Insights** - Track success rates, extraction history, and usage patterns
- **Smart Suggestions** - AI-powered schema recommendations based on past work
- **4-Step Wizard UI** - Streamlit interface mirroring the parse → schema → approve → extract lifecycle
- **REST API** - FastAPI endpoints for programmatic access to all workflow operations (30+ endpoints)
- **LlamaParse Integration** - Advanced document parsing with OCR and table extraction
- **Multiple Output Formats** - JSON and CSV export with downloadable artifacts
- **Persistent Checkpoints** - SQLite-based workflow state for server restarts and resumption

## Architecture

### System Overview
```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Document Extraction System                       │
│                           Version 3.0.0 (StateGraph)                     │
└─────────────────────────────────────────────────────────────────────────┘

┌───────────────────────────┐           ┌──────────────────────────────┐
│   Streamlit Wizard UI     │           │      FastAPI REST API        │
│      (ui/app.py)          │           │        (api.py)              │
│                           │           │                              │
│  Tab 1: Document Mgmt     │◄─────────►│  POST /upload/document       │
│  Tab 2: Template/Schema   │   HTTP    │  POST /upload/template       │
│  Tab 3: Extraction        │  Requests │  POST /extract               │
│  Tab 4: Results/Download  │           │  GET  /status/{thread_id}    │
│                           │           │  POST /approve-schema        │
└───────────────────────────┘           │  GET  /download/{file}       │
                                        └──────────────────────────────┘
                                                     │
                                                     │ invokes
                                                     ▼
                        ┌────────────────────────────────────────────┐
                        │     LangGraph StateGraph Workflow         │
                        │      (workflow_stategraph.py)             │
                        │                                           │
                        │  ┌─────────────────────────────────────┐ │
                        │  │ Node 1: parse_node                  │ │
                        │  │  - Calls ParseDocumentTool          │ │
                        │  │  - Saves to /parsed/*.md            │ │
                        │  └──────────────┬──────────────────────┘ │
                        │                 │                         │
                        │  ┌──────────────▼──────────────────────┐ │
                        │  │ Node 2: generate_schema_node        │ │
                        │  │  - Calls GenerateSchemaTool         │ │
                        │  │  - Saves to /schema/*.json          │ │
                        │  └──────────────┬──────────────────────┘ │
                        │                 │                         │
                        │  ┌──────────────▼──────────────────────┐ │
                        │  │ Node 3: await_approval_node         │ │
                        │  │  - INTERRUPT (human review)         │ │
                        │  │  - Workflow PAUSES here             │ │
                        │  └──────────────┬──────────────────────┘ │
                        │                 │                         │
                        │        ┌────────┴─────────┐              │
                        │        │                  │              │
                        │    approve            reject             │
                        │        │                  │              │
                        │  ┌─────▼──────┐    ┌─────▼──────┐       │
                        │  │  extract   │    │ regenerate │       │
                        │  │   node     │    │   schema   │       │
                        │  └────────────┘    └────────────┘       │
                        │                                           │
                        └───────────────────────────────────────────┘
                                         │
                                         │ calls directly
                                         ▼
                        ┌────────────────────────────────────────────┐
                        │         LangChain Tools                    │
                        │           (tools.py)                       │
                        │                                            │
                        │  • ParseDocumentTool                       │
                        │    - LlamaParse integration               │
                        │    - OCR, tables, multi-page              │
                        │                                            │
                        │  • GenerateSchemaTool                      │
                        │    - Template analysis (CSV/XLSX)         │
                        │    - Type inference + LLM enhancement     │
                        │                                            │
                        │  • ExtractDataTool                         │
                        │    - Structured output with validation    │
                        │    - Pydantic model generation            │
                        │                                            │
                        └────────────────────────────────────────────┘
                                         │
                                         │ calls directly
                                         ▼
                        ┌────────────────────────────────────────────┐
                        │          Memory Integration                │
                        │      (memory_integration.py)               │
                        │                                            │
                        │  • track_extraction_start()               │
                        │  • track_schema_generation()              │
                        │  • track_approval_feedback()              │
                        │  • track_extraction_complete()            │
                        │  • suggest_schema_from_memory()           │
                        │  • get_extraction_context()               │
                        │                                            │
                        └────────────────────────────────────────────┘
                                         │
                                         │ reads/writes
                                         ▼
                        ┌────────────────────────────────────────────┐
                        │          Memory Store                      │
                        │           (memory.py)                      │
                        │                                            │
                        │  • User Preferences                       │
                        │  • Schema Memory (save/reuse)             │
                        │  • Extraction History                     │
                        │  • Conversation Memory                    │
                        │  • Document Patterns                      │
                        │                                            │
                        └────────────────────────────────────────────┘
                                         │
                                         ▼
                        ┌────────────────────────────────────────────┐
                        │          External Services                 │
                        │                                            │
                        │  • OpenAI GPT-4o-mini (LLM)               │
                        │  • LlamaParse (Document parsing)          │
                        │                                            │
                        └────────────────────────────────────────────┘

                    ┌──────────────────────────────────────────────┐
                    │           Persistent Storage                  │
                    │                                               │
                    │  • extractor.db (SQLite - workflow state)    │
                    │  • memory_store.db (SQLite - long-term       │
                    │    memory: preferences, schemas, history)    │
                    │  • uploads/ (source documents & templates)   │
                    │  • parsed/ (markdown outputs)                │
                    │  • schema/ (JSON schemas)                    │
                    │  • extracted/ (final JSON/CSV data)          │
                    │                                               │
                    └──────────────────────────────────────────────┘
```

### Workflow State Transitions
```
START
  │
  ├─► [STARTED] ──► parse_node ──► [PARSING]
  │
  ├─► schema generation ──► [SCHEMA_GENERATION]
  │
  ├─► approval pause ──► [AWAITING_APPROVAL] ◄─── INTERRUPT HERE
  │                              │
  │                    ┌─────────┴──────────┐
  │                    │                    │
  │               "approve"            "reject"
  │                    │                    │
  │                    ▼                    ▼
  │            [EXTRACTING]        [SCHEMA_GENERATION]
  │                    │               (regenerate)
  │                    ▼
  │              [COMPLETED]
  │
  └─► (any error) ──► [FAILED]
```

## Project Structure
```
extractor_agent_v1/
├── Core Application
│   ├── api.py                    # FastAPI application (30+ endpoints)
│   ├── workflow_stategraph.py    # StateGraph workflow definition
│   ├── tools.py                  # Base tools (Parse, Schema, Extract)
│   ├── memory.py                 # Memory store implementation (NEW!)
│   ├── memory_integration.py     # Memory integration helpers (NEW!)
│   ├── config.py                 # Settings, env validation, directories
│   ├── models.py                 # Pydantic models and status constants
│   ├── parser.py                 # LlamaParse client configuration
│   ├── utils.py                  # File helpers and utilities
│   ├── prompts.py                # Reserved for future prompts
│   └── requirements.txt          # Python dependencies
│
├── User Interface
│   └── ui/
│       ├── app.py                # Streamlit 4-step wizard
│       └── __init__.py
│
├── Testing & Documentation
│   ├── test_workflow.py          # Integration tests
│   ├── test_memory_demo.py       # Memory system demos (NEW!)
│   ├── README.md                 # This file
│   ├── CLAUDE.md                 # Detailed architecture guide
│   ├── AGENTS.md                 # Development guidelines
│   ├── MEMORY.md                 # Memory usage guide (NEW!)
│   └── MEMORY_SUMMARY.md         # Memory implementation summary (NEW!)
│
├── Data Directories (auto-created)
│   ├── uploads/                  # User uploads
│   │   └── templates/            # Template files
│   ├── parsed/                   # Parsed markdown (*.md)
│   ├── schema/                   # Generated schemas (*.json)
│   └── extracted/                # Extracted data (*.json)
│
├── Configuration & Databases
│   ├── .env                      # API keys (not in git)
│   ├── .gitignore                # Git exclusions
│   ├── extractor.db              # SQLite workflow checkpoints
│   └── memory_store.db           # SQLite long-term memory (NEW!)
│
└── Samples (optional)
    └── docs/                     # Sample documents for testing
```

## Quick Start

### 1. Environment Setup
```bash
# Clone/download the project
cd extractor_agent_v1

# Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration
Create a `.env` file in the project root:
```bash
# Required API Keys
OPENAI_API_KEY=sk-your-openai-key-here
LLAMA_CLOUD_API_KEY=llx-your-llama-key-here

# Optional LlamaCloud settings
LLAMA_CLOUD_PROJECT_ID=your_project_id
LLAMA_CLOUD_ORG_ID=your_org_id
```

### 3. Validate Setup
```bash
python -c "from config import validate_settings; validate_settings()"
# Should output: "✓ Configuration valid"
```

### 4. Launch Services

**Option A: FastAPI Backend**
```bash
python api.py
# API: http://localhost:8000
# Swagger docs: http://localhost:8000/docs
```

**Option B: Streamlit UI**
```bash
cd ui
streamlit run app.py
# UI: http://localhost:8501
```

**Option C: Both (in separate terminals)**
```bash
# Terminal 1
python api.py

# Terminal 2
cd ui && streamlit run app.py
```

### 5. Run Tests
```bash
pytest -s test_workflow.py
```

### 6. Test Memory System (Optional)
```bash
# Run memory demos to see learning capabilities
python test_memory_demo.py
```

## Usage Patterns

### Pattern 1: Streamlit UI (Recommended for Users)
The 4-step wizard provides the easiest interface:

1. **Tab 1: Document Management** - Upload and parse documents
2. **Tab 2: Template & Schema** - Upload templates and generate/edit schemas
3. **Tab 3: Extraction** - Run extraction workflow with approval
4. **Tab 4: Results** - View and download extracted data (JSON/CSV)

### Pattern 2: REST API (Programmatic Access)
```bash
# Upload document
curl -X POST "http://localhost:8000/upload/document" \
  -F "file=@invoice.pdf"

# Upload template
curl -X POST "http://localhost:8000/upload/template" \
  -F "file=@template.xlsx"

# Start extraction workflow
curl -X POST "http://localhost:8000/extract" \
  -H "Content-Type: application/json" \
  -d '{
    "document_path": "/uploads/invoice.pdf",
    "template_path": "/uploads/templates/template.xlsx",
    "thread_id": "demo-001"
  }'

# Check status
curl "http://localhost:8000/status/demo-001"

# Approve schema (when requires_approval=true)
curl -X POST "http://localhost:8000/approve-schema" \
  -H "Content-Type: application/json" \
  -d '{"thread_id": "demo-001", "feedback": "approve"}'

# Download extracted data
curl "http://localhost:8000/download/extracted/ExtractedData.json" \
  --output result.json
```

### Pattern 3: Python API (Direct Integration)
```python
from workflow_stategraph import (
    run_extraction_workflow_stategraph,
    continue_workflow_after_approval_stategraph,
    get_workflow_status_stategraph
)

# Start workflow (runs until approval pause)
result = run_extraction_workflow_stategraph(
    document_path="/uploads/invoice.pdf",
    template_path="/uploads/templates/template.xlsx",
    thread_id="demo-thread-001"
)

# Check if approval required
if result.get("requires_approval"):
    status = get_workflow_status_stategraph("demo-thread-001")
    schema = status["schema"]

    # Review schema, then approve
    final_result = continue_workflow_after_approval_stategraph(
        thread_id="demo-thread-001",
        feedback="approve"  # or "reject" to regenerate
    )

    print(f"Extracted data: {final_result['extracted_data']}")
    print(f"Saved to: {final_result['extracted_file_path']}")
```

### Pattern 4: Using Memory Features (Smart Extraction)
```python
from memory_integration import (
    suggest_schema_from_memory,
    track_extraction_start,
    track_extraction_complete,
    get_user_preferences
)

# Get user preferences
user_id = "analyst_001"
prefs = get_user_preferences(user_id)
print(f"Using model: {prefs['default_model']}")

# Check for schema suggestion from past work
suggestion = suggest_schema_from_memory(
    user_id=user_id,
    template_name="invoice_template.xlsx",
    document_type="invoice"
)

if suggestion:
    print(f"✓ Using saved schema (used {suggestion['use_count']} times)")
    # You can pre-load or suggest this schema to the user
else:
    print("No matching schema found, will generate new one")

# Track workflow start for learning
track_extraction_start(
    user_id=user_id,
    thread_id="thread_001",
    document_path="/uploads/invoice.pdf",
    template_path="/uploads/templates/invoice_template.xlsx"
)

# Run workflow...
result = run_extraction_workflow_stategraph(...)

# Track completion to improve future suggestions
if result.get("extracted_data"):
    track_extraction_complete(
        user_id=user_id,
        thread_id="thread_001",
        document_type="invoice",
        template_name="invoice_template.xlsx",
        schema_id=suggestion["schema_id"] if suggestion else None,
        success=True,
        extracted_data=result["extracted_data"]
    )
```

## API Reference

### File Management
- `POST /upload/document` - Upload source document (PDF, DOC, DOCX, images)
- `POST /upload/template` - Upload template (CSV, XLSX)
- `GET /files/documents` - List uploaded documents
- `GET /files/templates` - List uploaded templates
- `GET /download/{type}/{filename}` - Download parsed/schema/extracted files

### Workflow Operations
- `POST /extract` - Start complete extraction workflow
- `GET /status/{thread_id}` - Get workflow status and current state
- `POST /approve-schema` - Approve or reject generated schema

### Granular Operations
- `POST /parse` - Parse document only
- `POST /generate-schema` - Generate schema only
- `POST /extract-data` - Extract data only
- `PUT /schema/{filename}` - Update existing schema

### Utilities
- `GET /` - API information and version
- `GET /health` - Health check

### Memory Management (NEW!)
- `GET /memory/stats/{user_id}` - Get user statistics and analytics
- `GET /memory/history/{user_id}` - Get extraction history
- `GET /memory/schemas/{user_id}` - Get saved schemas
- `GET /memory/schemas/{user_id}/{schema_id}` - Get specific schema by ID
- `POST /memory/schemas/{user_id}` - Save new schema to memory
- `GET /memory/preferences/{user_id}` - Get user preferences
- `PUT /memory/preferences/{user_id}` - Update user preferences
- `GET /memory/conversation/{thread_id}` - Get conversation history
- `GET /memory/patterns/{user_id}` - Get document extraction patterns
- `GET /memory/suggest-schema/{user_id}` - Get schema suggestion based on template
- `GET /memory/context/{user_id}` - Get comprehensive extraction context

## StateGraph Workflow Details

### Node Execution Flow
```python
# workflow_stategraph.py structure

def parse_node(state: ExtractionState) -> ExtractionState:
    """Parse document using LlamaParse"""
    tool = ParseDocumentTool()
    result = tool._run(state["document_path"])
    return {**state, "parsed_content": result["parsed_content"]}

def generate_schema_node(state: ExtractionState) -> ExtractionState:
    """Generate schema from template"""
    tool = GenerateSchemaTool()
    result = tool._run(state["template_path"])
    return {**state, "schema": result["schema"]}

def await_approval_node(state: ExtractionState) -> ExtractionState:
    """Pause workflow for human review (INTERRUPT)"""
    return {**state, "requires_approval": True, "current_step": "approval"}

def extract_node(state: ExtractionState) -> ExtractionState:
    """Extract structured data"""
    tool = ExtractDataTool()
    result = tool._run(state["parsed_content"], state["schema"])
    return {**state, "extracted_data": result["extracted_data"]}
```

### Key Design Principles
1. **No nested agents** - Nodes call tools directly for transparency
2. **Explicit state** - All data flows through TypedDict state
3. **Linear edges** - Simple node connections for predictability
4. **Error handling** - Every node catches and reports errors
5. **Persistence** - SQLite checkpoint after each node

## Configuration

All settings are in `config.py` and can be customized:

```python
# LLM Configuration
OPENAI_MODEL = "gpt-4o-mini"        # Model for extraction
OPENAI_TEMPERATURE = 0.0             # Deterministic output
OPENAI_MAX_TOKENS = 4096             # Response limit

# LlamaParse Configuration
LLAMA_PARSE_MODE = "parse_page_with_agent"
LLAMA_PARSE_MODEL = "gemini-2.5-flash"

# Upload Limits
MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB
ALLOWED_DOCUMENT_TYPES = [".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"]
ALLOWED_TEMPLATE_TYPES = [".csv", ".xlsx", ".xls"]
```

## Troubleshooting

### Common Issues

**Missing API Keys**
```bash
ValueError: Missing required environment variables: OPENAI_API_KEY, LLAMA_CLOUD_API_KEY
```
Solution: Create `.env` file with valid keys

**Upload Fails**
- Check file size < 50 MB
- Verify file extension is allowed
- Check `settings.ALLOWED_*_TYPES` in config.py

**Workflow Stuck in Approval**
- Workflow pauses at approval node by design
- Call `/approve-schema` or use UI approval button
- Check status with `/status/{thread_id}`

**Import Errors**
```bash
python -c "from workflow_stategraph import build_extraction_workflow; print('OK')"
```
Solution: Reinstall dependencies with `pip install -r requirements.txt`

**SQLite Lock**
- Stop all running processes
- Delete `extractor.db` (safe in development)
- Restart services

**Schema Enhancement Fails**
- Check OpenAI API key is valid
- Verify internet connectivity
- Review API logs for error details

**Memory Database Issues**
- Memory stored in `memory_store.db` (long-term) and `extractor.db` (checkpoints)
- To reset user memory: Delete records from `memory_store.db` for specific user_id
- To backup memory: `cp memory_store.db memory_backup.db`
- To clear all memory: Delete `memory_store.db` (will be recreated on next use)

**Schema Suggestions Not Working**
- Check that schemas have been saved with `save_to_memory=True`
- Verify user_id matches between saving and retrieving
- Template names must match (case-insensitive partial match)
- Run `python test_memory_demo.py` to verify memory system works

## Development

### Running Tests
```bash
# Run all tests
pytest -s test_workflow.py

# Test specific workflow
python test_workflow.py

# Test with verbose output
pytest -v -s test_workflow.py
```

### Adding a New Tool
1. Create tool class in `tools.py` inheriting from `BaseTool`
2. Implement `_run()` method returning Dict
3. Add tool instance at end of file
4. Use in workflow nodes by importing and calling `._run()`

### Adding a Workflow Node
1. Define node function in `workflow_stategraph.py`
2. Accept and return `ExtractionState`
3. Register with `workflow.add_node()`
4. Connect with `workflow.add_edge()` or conditional routing

### Code Style
- Follow existing patterns in the codebase
- Use type hints for all functions
- Add docstrings for public functions
- Keep nodes simple and focused
- Test changes with `test_workflow.py`

## Performance & Optimization

### Cost Efficiency
- Using `gpt-4o-mini` provides 10x cost savings vs GPT-4
- Typical cost: ~$0.20 per document extraction
- StateGraph reduces LLM calls by being deterministic

### Speed Optimization
- Parse multiple documents in parallel (use BackgroundTasks)
- Cache schemas for similar templates
- Use faster models for non-critical steps

### Reliability
- SQLite checkpointing allows workflow resumption
- Explicit error handling at each node
- Human approval prevents bad extractions
- Validation against Pydantic models

## Resources

### Documentation
- **Interactive API Docs**: http://localhost:8000/docs (when running)
- **Detailed Architecture**: See `CLAUDE.md` for in-depth guide
- **Memory System Guide**: See `MEMORY.md` for complete memory documentation
- **Memory Implementation**: See `MEMORY_SUMMARY.md` for technical overview
- **Development Guide**: See `AGENTS.md` for contributing

### External References
- **LangChain**: https://docs.langchain.com
- **LangGraph**: https://langchain-ai.github.io/langgraph
- **FastAPI**: https://fastapi.tiangolo.com
- **Streamlit**: https://docs.streamlit.io
- **LlamaParse**: https://docs.cloud.llamaindex.ai

### Support
- GitHub Issues: Report bugs and feature requests
- Check `CLAUDE.md` for troubleshooting guides
- Review `test_workflow.py` for workflow examples
- Run `python test_memory_demo.py` to see memory features in action

## Memory System

The system includes a comprehensive memory layer that learns from extractions:

### What Memory Does
- **Learns**: Remembers successful schemas and extraction patterns
- **Suggests**: Provides schema recommendations based on past work
- **Tracks**: Records extraction history and success rates
- **Personalizes**: Stores user preferences and settings
- **Analyzes**: Provides statistics and insights

### Memory Types
1. **Short-Term Memory** (extractor.db): Workflow checkpoints for resumption
2. **Long-Term Memory** (memory_store.db): User data, schemas, history, patterns

### Quick Start with Memory
```bash
# Test memory features
python test_memory_demo.py

# View memory documentation
cat MEMORY.md

# Try memory API endpoints
curl http://localhost:8000/memory/stats/demo_user
```

For complete memory documentation, see `MEMORY.md`.

---

**Current Version**: 3.0.0 with Memory
**Status**: Production Ready with Learning Capabilities
**Last Updated**: November 2025
