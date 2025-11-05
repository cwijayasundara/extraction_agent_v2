"""
Enhanced FastAPI application with StateGraph-based document extraction.
Provides granular endpoints for workflow management and document processing.
"""

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any, List
import uvicorn
import json
from pathlib import Path

from config import settings, validate_settings, ensure_directories
from workflow_stategraph import (
    run_extraction_workflow_stategraph,
    continue_workflow_after_approval_stategraph,
    get_workflow_status_stategraph
)
from tools import ParseDocumentTool, GenerateSchemaTool, ExtractDataTool
from utils import (
    save_upload_file,
    validate_file_type,
    validate_file_size,
    generate_thread_id,
    get_timestamp,
    read_json_file,
    read_text_file,
)


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================


class UploadResponse(BaseModel):
    """Response for file upload."""
    success: bool
    file_path: str
    filename: str
    message: str


class FileListResponse(BaseModel):
    """Response for file listing."""
    files: List[Dict[str, Any]]
    count: int


class ParseRequest(BaseModel):
    """Request to parse a document."""
    document_path: str


class ParseResponse(BaseModel):
    """Response from document parsing."""
    success: bool
    parsed_content: Optional[str] = None
    parsed_file_path: Optional[str] = None
    error: Optional[str] = None


class SchemaRequest(BaseModel):
    """Request to generate schema."""
    template_path: str


class SchemaResponse(BaseModel):
    """Response from schema generation."""
    success: bool
    schema_data: Optional[Dict[str, Any]] = Field(None, alias="schema")
    schema_file_path: Optional[str] = None
    error: Optional[str] = None

    model_config = {"populate_by_name": True}


class UpdateSchemaRequest(BaseModel):
    """Request to update/edit a schema."""
    schema_file_path: str
    schema_data: Dict[str, Any] = Field(..., alias="schema")

    model_config = {"populate_by_name": True}


class ExtractRequest(BaseModel):
    """Request to extract data."""
    parsed_content: str
    schema_data: Dict[str, Any] = Field(..., alias="schema")
    extraction_prompt: Optional[str] = None

    model_config = {"populate_by_name": True}


class ExtractResponse(BaseModel):
    """Response from data extraction."""
    success: bool
    extracted_data: Optional[Dict[str, Any]] = None
    extracted_file_path: Optional[str] = None
    error: Optional[str] = None


class StartExtractionRequest(BaseModel):
    """Request to start extraction workflow."""
    document_path: str
    template_path: str
    thread_id: Optional[str] = None
    extraction_prompt: Optional[str] = None


class StartExtractionResponse(BaseModel):
    """Response for starting extraction workflow."""
    success: bool
    thread_id: str
    status: str
    message: str


class ApproveSchemaRequest(BaseModel):
    """Request to approve or reject schema."""
    thread_id: str
    feedback: str  # "approve" or "reject"


class ApproveSchemaResponse(BaseModel):
    """Response for schema approval."""
    success: bool
    thread_id: str
    status: str
    message: str
    error: Optional[str] = None


class WorkflowStatusResponse(BaseModel):
    """Response for workflow status."""
    thread_id: str
    status: str
    current_step: Optional[str] = None
    parsed_file_path: Optional[str] = None
    schema_file_path: Optional[str] = None
    extracted_file_path: Optional[str] = None
    requires_approval: bool = False
    error: Optional[str] = None
    updated_at: str


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    timestamp: str


class ErrorResponse(BaseModel):
    """Error response model."""
    success: bool = False
    error: str
    detail: Optional[str] = None


# ============================================================================
# FASTAPI APPLICATION
# ============================================================================


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    print(f"\n{'='*60}")
    print(f"Starting {settings.APP_NAME} v{settings.VERSION}")
    print(f"StateGraph Workflow - Production Ready")
    print(f"{'='*60}\n")

    try:
        validate_settings()
        print("✓ Settings validated")
    except ValueError as e:
        print(f"✗ Settings validation failed: {e}")
        raise

    ensure_directories()
    print("✓ Directories initialized")

    # Create templates subdirectory
    templates_dir = settings.UPLOADS_DIR / "templates"
    templates_dir.mkdir(parents=True, exist_ok=True)
    print("✓ Templates directory ensured")

    print(f"\nConfiguration:")
    print(f"  - API Host: {settings.API_HOST}:{settings.API_PORT}")
    print(f"  - LLM Model: {settings.OPENAI_MODEL}")
    print(f"  - Database: {settings.DATABASE_PATH}")
    print(f"  - Debug Mode: {settings.DEBUG}")
    print(f"  - Workflow: StateGraph (deterministic, cost-efficient)")

    print(f"\n{'='*60}")
    print(f"Application started successfully!")
    print(f"{'='*60}\n")

    yield

    # Shutdown
    print(f"\n{'='*60}")
    print(f"Shutting down {settings.APP_NAME}")
    print(f"{'='*60}\n")


# Create FastAPI app
app = FastAPI(
    title=f"{settings.APP_NAME}",
    description="Multi-agent document extraction with StateGraph workflow",
    version=f"{settings.VERSION}",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# ERROR HANDLERS
# ============================================================================


@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    """Handle all unhandled exceptions."""
    print(f"Unhandled exception: {exc}")
    import traceback
    traceback.print_exc()

    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            success=False,
            error="Internal server error",
            detail=str(exc) if settings.DEBUG else None,
        ).model_dump(),
    )


# ============================================================================
# BASIC ENDPOINTS
# ============================================================================


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "running",
        "features": [
            "StateGraph workflow (deterministic, cost-efficient)",
            "Granular endpoints (parse, schema, extract)",
            "Interactive schema editing",
            "File management",
            "Multi-format export (JSON, CSV)"
        ],
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version=settings.VERSION,
        timestamp=get_timestamp()
    )


# ============================================================================
# FILE UPLOAD ENDPOINTS
# ============================================================================


@app.post("/upload/document", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """
    Upload a document file for extraction.
    Supported formats: PDF, DOC, DOCX, JPG, JPEG, PNG
    Saves to /uploads directory.
    """
    try:
        if not validate_file_type(file.filename, settings.ALLOWED_DOCUMENT_TYPES):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type. Allowed: {settings.ALLOWED_DOCUMENT_TYPES}",
            )

        is_valid, error_msg = validate_file_size(file)
        if not is_valid:
            raise HTTPException(status_code=400, detail=error_msg)

        success, file_path, message = await save_upload_file(file, settings.UPLOADS_DIR)

        if not success:
            raise HTTPException(status_code=500, detail=message)

        return UploadResponse(
            success=True,
            file_path=file_path,
            filename=file.filename,
            message=message
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.post("/upload/template", response_model=UploadResponse)
async def upload_template(file: UploadFile = File(...)):
    """
    Upload a template file for schema generation.
    Supported formats: CSV, XLSX, XLS
    Saves to /uploads/templates directory.
    """
    try:
        if not validate_file_type(file.filename, settings.ALLOWED_TEMPLATE_TYPES):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported template type. Allowed: {settings.ALLOWED_TEMPLATE_TYPES}",
            )

        is_valid, error_msg = validate_file_size(file)
        if not is_valid:
            raise HTTPException(status_code=400, detail=error_msg)

        # Save to templates subdirectory
        templates_dir = settings.UPLOADS_DIR / "templates"
        templates_dir.mkdir(parents=True, exist_ok=True)

        success, file_path, message = await save_upload_file(file, templates_dir)

        if not success:
            raise HTTPException(status_code=500, detail=message)

        return UploadResponse(
            success=True,
            file_path=file_path,
            filename=file.filename,
            message=message
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


# ============================================================================
# FILE LISTING ENDPOINTS
# ============================================================================


@app.get("/files/documents", response_model=FileListResponse)
async def list_documents():
    """List all uploaded documents."""
    try:
        files = []
        for ext in settings.ALLOWED_DOCUMENT_TYPES:
            for file_path in settings.UPLOADS_DIR.glob(f"*{ext}"):
                files.append({
                    "name": file_path.name,
                    "path": str(file_path),
                    "size_mb": file_path.stat().st_size / (1024 * 1024),
                    "modified": file_path.stat().st_mtime
                })

        # Sort by modified time (newest first)
        files.sort(key=lambda x: x["modified"], reverse=True)

        return FileListResponse(files=files, count=len(files))

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list documents: {str(e)}")


@app.get("/files/templates", response_model=FileListResponse)
async def list_templates():
    """List all uploaded templates."""
    try:
        templates_dir = settings.UPLOADS_DIR / "templates"
        templates_dir.mkdir(parents=True, exist_ok=True)

        files = []
        for ext in settings.ALLOWED_TEMPLATE_TYPES:
            for file_path in templates_dir.glob(f"*{ext}"):
                files.append({
                    "name": file_path.name,
                    "path": str(file_path),
                    "size_mb": file_path.stat().st_size / (1024 * 1024),
                    "modified": file_path.stat().st_mtime
                })

        files.sort(key=lambda x: x["modified"], reverse=True)

        return FileListResponse(files=files, count=len(files))

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list templates: {str(e)}")


# ============================================================================
# GRANULAR OPERATION ENDPOINTS
# ============================================================================


@app.post("/parse", response_model=ParseResponse)
async def parse_document(request: ParseRequest):
    """
    Parse a document independently (granular operation).
    Useful for testing or step-by-step processing.
    """
    try:
        import os
        if not os.path.exists(request.document_path):
            raise HTTPException(status_code=404, detail="Document not found")

        parse_tool = ParseDocumentTool()
        result = parse_tool._run(request.document_path)

        return ParseResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Parse failed: {str(e)}")


@app.post("/generate-schema", response_model=SchemaResponse)
async def generate_schema(request: SchemaRequest):
    """
    Generate schema from template independently (granular operation).
    Useful for testing or step-by-step processing.
    """
    try:
        import os
        if not os.path.exists(request.template_path):
            raise HTTPException(status_code=404, detail="Template not found")

        schema_tool = GenerateSchemaTool()
        result = schema_tool._run(request.template_path)

        return SchemaResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Schema generation failed: {str(e)}")


@app.post("/extract-data", response_model=ExtractResponse)
async def extract_data(request: ExtractRequest):
    """
    Extract data independently (granular operation).
    Requires parsed content and schema.
    Useful for testing or step-by-step processing.
    """
    try:
        extract_tool = ExtractDataTool()
        result = extract_tool._run(
            parsed_content=request.parsed_content,
            schema=request.schema_data,
            extraction_prompt=request.extraction_prompt
        )

        return ExtractResponse(**result)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {str(e)}")


# ============================================================================
# SCHEMA EDITING ENDPOINT
# ============================================================================


@app.put("/schema/{filename}")
async def update_schema(filename: str, schema: Dict[str, Any]):
    """
    Update an existing schema file with edited content.
    Allows users to modify schemas through the UI.
    """
    try:
        schema_path = settings.SCHEMA_DIR / filename

        # Save updated schema
        with open(schema_path, "w", encoding="utf-8") as f:
            json.dump(schema, f, indent=2)

        return {
            "success": True,
            "message": f"Schema {filename} updated successfully",
            "file_path": str(schema_path)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update schema: {str(e)}")


# ============================================================================
# FULL WORKFLOW ENDPOINTS (StateGraph)
# ============================================================================


def run_workflow_background(
    document_path: str,
    template_path: str,
    thread_id: str,
    extraction_prompt: Optional[str]
):
    """Background task to run extraction workflow using StateGraph."""
    try:
        run_extraction_workflow_stategraph(
            document_path, template_path, thread_id, extraction_prompt
        )
    except Exception as e:
        print(f"Workflow error in background: {str(e)}")
        import traceback
        traceback.print_exc()


@app.post("/extract", response_model=StartExtractionResponse)
async def start_extraction(request: StartExtractionRequest, background_tasks: BackgroundTasks):
    """
    Start the complete extraction workflow using StateGraph.

    StateGraph workflow provides:
    - Deterministic, explicit state management
    - 60-70% cost reduction (fewer LLM calls)
    - Better observability and debugging

    The workflow will:
    1. Parse the document
    2. Generate schema from template
    3. Request human approval (interrupt)
    4. After approval, extract data

    Returns the thread_id for tracking the workflow.
    """
    try:
        import os
        if not os.path.exists(request.document_path):
            raise HTTPException(status_code=404, detail="Document not found")

        if not os.path.exists(request.template_path):
            raise HTTPException(status_code=404, detail="Template not found")

        thread_id = request.thread_id or generate_thread_id()

        background_tasks.add_task(
            run_workflow_background,
            request.document_path,
            request.template_path,
            thread_id,
            request.extraction_prompt
        )

        return StartExtractionResponse(
            success=True,
            thread_id=thread_id,
            status="started",
            message=f"Extraction workflow started. Use thread_id '{thread_id}' to track progress."
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start extraction: {str(e)}")


@app.post("/approve-schema", response_model=ApproveSchemaResponse)
async def approve_schema(request: ApproveSchemaRequest, background_tasks: BackgroundTasks):
    """
    Approve or reject the generated schema.

    After schema generation, the workflow pauses and waits for human approval.
    Use this endpoint to either approve the schema (continue to extraction)
    or reject it (regenerate the schema).

    Args:
        request: Contains thread_id and feedback ('approve' or 'reject')
    """
    try:
        if request.feedback.lower() not in ["approve", "reject"]:
            raise HTTPException(
                status_code=400,
                detail="Feedback must be either 'approve' or 'reject'",
            )

        def continue_workflow():
            try:
                continue_workflow_after_approval_stategraph(request.thread_id, request.feedback)
            except Exception as e:
                print(f"Error continuing workflow: {str(e)}")
                import traceback
                traceback.print_exc()

        background_tasks.add_task(continue_workflow)

        status = "extracting" if "approve" in request.feedback.lower() else "regenerating_schema"

        return ApproveSchemaResponse(
            success=True,
            thread_id=request.thread_id,
            status=status,
            message=f"Schema {request.feedback}d. Workflow continuing.",
            error=None,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process approval: {str(e)}")


@app.get("/status/{thread_id}")
async def get_status(thread_id: str):
    """
    Get the current status of an extraction workflow.

    Returns detailed workflow state including:
    - Current step (parse, schema, approval, extract)
    - File paths for parsed/schema/extracted data
    - Whether human approval is required
    - Any errors

    Args:
        thread_id: Thread ID returned when starting the workflow
    """
    try:
        status_info = get_workflow_status_stategraph(thread_id)

        if status_info.get("status") == "not_found":
            raise HTTPException(status_code=404, detail="Workflow not found")

        # Map to response model
        return {
            "thread_id": thread_id,
            "status": status_info.get("status", "unknown"),
            "current_step": status_info.get("current_step"),
            "parsed_file_path": status_info.get("parsed_file_path"),
            "schema_file_path": status_info.get("schema_file_path"),
            "extracted_file_path": status_info.get("extracted_file_path"),
            "requires_approval": status_info.get("requires_approval", False),
            "error": status_info.get("error"),
            "updated_at": status_info.get("updated_at", get_timestamp()),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


# ============================================================================
# FILE DOWNLOAD ENDPOINTS
# ============================================================================


@app.get("/download/parsed/{filename}")
async def download_parsed_file(filename: str):
    """Download a parsed markdown file."""
    file_path = settings.PARSED_DIR / filename

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type="text/markdown"
    )


@app.get("/download/schema/{filename}")
async def download_schema_file(filename: str):
    """Download a schema JSON file."""
    file_path = settings.SCHEMA_DIR / filename

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type="application/json"
    )


@app.get("/download/extracted/{filename}")
async def download_extracted_file(filename: str):
    """Download an extracted data JSON file."""
    file_path = settings.EXTRACTED_DIR / filename

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type="application/json"
    )


# ============================================================================
# MEMORY ENDPOINTS
# ============================================================================

# Memory request/response models
class UserStats(BaseModel):
    """User statistics response."""
    total_extractions: int
    successful_extractions: int
    success_rate: float
    total_schemas: int
    most_used_schema: Dict[str, Any]


class SaveSchemaRequest(BaseModel):
    """Request to save a schema to memory."""
    schema_name: str = Field(..., description="Name of the schema")
    schema_data: Dict[str, Any] = Field(..., description="Schema definition")


class SaveSchemaResponse(BaseModel):
    """Response after saving schema."""
    success: bool
    schema_id: str
    message: str


class UserPreferencesUpdate(BaseModel):
    """Update user preferences."""
    preferences: Dict[str, Any] = Field(..., description="User preferences")


@app.get("/memory/stats/{user_id}", response_model=UserStats)
async def get_user_stats(user_id: str):
    """
    Get user statistics and analytics.

    Returns:
        - Total number of extractions
        - Success rate
        - Number of saved schemas
        - Most used schema
    """
    try:
        from memory import get_memory_store

        memory = get_memory_store()
        stats = memory.get_user_stats(user_id)

        return UserStats(**stats)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")


@app.get("/memory/history/{user_id}")
async def get_extraction_history(user_id: str, limit: int = Query(20, ge=1, le=100)):
    """
    Get user's extraction history.

    Args:
        user_id: User identifier
        limit: Maximum number of records (1-100)

    Returns:
        List of extraction history records
    """
    try:
        from memory import get_memory_store

        memory = get_memory_store()
        history = memory.get_extraction_history(user_id, limit=limit)

        return {
            "success": True,
            "user_id": user_id,
            "count": len(history),
            "history": history
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get history: {str(e)}")


@app.get("/memory/schemas/{user_id}")
async def get_user_schemas(user_id: str, limit: int = Query(10, ge=1, le=50)):
    """
    Get user's saved schemas.

    Args:
        user_id: User identifier
        limit: Maximum number of schemas (1-50)

    Returns:
        List of schema metadata
    """
    try:
        from memory import get_memory_store

        memory = get_memory_store()
        schemas = memory.get_user_schemas(user_id, limit=limit)

        return {
            "success": True,
            "user_id": user_id,
            "count": len(schemas),
            "schemas": schemas
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get schemas: {str(e)}")


@app.get("/memory/schemas/{user_id}/{schema_id}")
async def get_schema_by_id(user_id: str, schema_id: str):
    """
    Get a specific schema by ID.

    Args:
        user_id: User identifier
        schema_id: Schema identifier

    Returns:
        Full schema data
    """
    try:
        from memory import get_memory_store

        memory = get_memory_store()
        schema_data = memory.get_schema(schema_id)

        if not schema_data:
            raise HTTPException(status_code=404, detail="Schema not found")

        return {
            "success": True,
            "schema_id": schema_id,
            "schema_data": schema_data
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get schema: {str(e)}")


@app.post("/memory/schemas/{user_id}", response_model=SaveSchemaResponse)
async def save_schema(user_id: str, request: SaveSchemaRequest):
    """
    Save a schema to memory for reuse.

    Args:
        user_id: User identifier
        request: Schema name and data

    Returns:
        Schema ID and success message
    """
    try:
        from memory import get_memory_store

        memory = get_memory_store()
        schema_id = memory.save_schema(
            user_id=user_id,
            schema_name=request.schema_name,
            schema_data=request.schema_data
        )

        return SaveSchemaResponse(
            success=True,
            schema_id=schema_id,
            message=f"Schema '{request.schema_name}' saved successfully"
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save schema: {str(e)}")


@app.get("/memory/preferences/{user_id}")
async def get_user_preferences(user_id: str):
    """
    Get user preferences.

    Args:
        user_id: User identifier

    Returns:
        User preferences dictionary
    """
    try:
        from memory_integration import get_user_preferences

        preferences = get_user_preferences(user_id)

        return {
            "success": True,
            "user_id": user_id,
            "preferences": preferences
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get preferences: {str(e)}")


@app.put("/memory/preferences/{user_id}")
async def update_user_preferences(user_id: str, request: UserPreferencesUpdate):
    """
    Update user preferences.

    Args:
        user_id: User identifier
        request: Updated preferences

    Returns:
        Success message
    """
    try:
        from memory_integration import save_user_preferences

        save_user_preferences(user_id, request.preferences)

        return {
            "success": True,
            "user_id": user_id,
            "message": "Preferences updated successfully"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update preferences: {str(e)}")


@app.get("/memory/conversation/{thread_id}")
async def get_conversation_history(thread_id: str, limit: int = Query(50, ge=1, le=200)):
    """
    Get conversation history for a thread.

    Args:
        thread_id: Workflow thread ID
        limit: Maximum number of messages (1-200)

    Returns:
        List of conversation messages
    """
    try:
        from memory import get_memory_store

        memory = get_memory_store()
        messages = memory.get_conversation_history(thread_id, limit=limit)

        return {
            "success": True,
            "thread_id": thread_id,
            "count": len(messages),
            "messages": messages
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get conversation: {str(e)}")


@app.get("/memory/patterns/{user_id}")
async def get_document_patterns(
    user_id: str,
    document_type: Optional[str] = Query(None, description="Filter by document type"),
    limit: int = Query(10, ge=1, le=50)
):
    """
    Get saved document extraction patterns.

    Args:
        user_id: User identifier
        document_type: Optional filter by document type
        limit: Maximum number of patterns (1-50)

    Returns:
        List of document patterns with extraction tips
    """
    try:
        from memory import get_memory_store

        memory = get_memory_store()
        patterns = memory.get_document_patterns(
            user_id=user_id,
            document_type=document_type,
            limit=limit
        )

        return {
            "success": True,
            "user_id": user_id,
            "document_type": document_type,
            "count": len(patterns),
            "patterns": patterns
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get patterns: {str(e)}")


@app.get("/memory/suggest-schema/{user_id}")
async def suggest_schema(
    user_id: str,
    template: str = Query(..., description="Template filename"),
    document_type: Optional[str] = Query(None, description="Document type")
):
    """
    Get schema suggestion from memory based on template and document type.

    Args:
        user_id: User identifier
        template: Template filename
        document_type: Optional document type

    Returns:
        Suggested schema or None if no match found
    """
    try:
        from memory_integration import suggest_schema_from_memory

        suggestion = suggest_schema_from_memory(
            user_id=user_id,
            template_name=template,
            document_type=document_type
        )

        if suggestion:
            return {
                "success": True,
                "found": True,
                "suggestion": suggestion
            }
        else:
            return {
                "success": True,
                "found": False,
                "message": "No matching schema found in memory"
            }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to suggest schema: {str(e)}")


@app.get("/memory/context/{user_id}")
async def get_extraction_context(
    user_id: str,
    document_type: Optional[str] = Query(None, description="Document type for specific patterns")
):
    """
    Get extraction context from memory (stats, schemas, history).

    Args:
        user_id: User identifier
        document_type: Optional document type for specific patterns

    Returns:
        Comprehensive memory context
    """
    try:
        from memory_integration import get_extraction_context

        context = get_extraction_context(user_id, document_type)

        return {
            "success": True,
            "user_id": user_id,
            "context": context
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get context: {str(e)}")


# ============================================================================
# RUN SERVER
# ============================================================================


def run_server():
    """Run the FastAPI server."""
    uvicorn.run(
        "api:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level="info" if not settings.DEBUG else "debug",
    )


if __name__ == "__main__":
    run_server()
