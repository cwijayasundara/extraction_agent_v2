"""
StateGraph-based workflow for document extraction with memory integration.
Explicit, deterministic workflow with better observability and learning capabilities.
"""

from typing import TypedDict, Literal, Dict, Any, Optional
from pathlib import Path
import sqlite3

from langgraph.graph import StateGraph, END
try:  # pragma: no cover - optional dependency
    from langgraph.checkpoint.sqlite import SqliteSaver
except ImportError:  # pragma: no cover - fallback for environments without sqlite checkpointer
    SqliteSaver = None
from langchain.chat_models import init_chat_model

from config import settings
from tools import ParseDocumentTool, GenerateSchemaTool, ExtractDataTool
from models import WorkflowStatus
from utils import get_timestamp
from memory import get_memory_store


# ============================================================================
# STATE DEFINITION
# ============================================================================

class ExtractionState(TypedDict):
    """State for the extraction workflow with memory integration."""
    # Inputs
    document_path: str
    template_path: str
    extraction_prompt: Optional[str]

    # Intermediate outputs
    parsed_content: Optional[str]
    parsed_file_path: Optional[str]
    schema: Optional[Dict[str, Any]]
    schema_file_path: Optional[str]

    # Final output
    extracted_data: Optional[Dict[str, Any]]
    extracted_file_path: Optional[str]

    # Control flow
    current_step: Literal["parse", "schema", "approval", "extract", "complete", "error"]
    requires_approval: bool
    approval_feedback: Optional[str]

    # Metadata
    thread_id: str
    status: str
    error: Optional[str]
    retry_count: int
    created_at: str
    updated_at: str

    # Memory fields (new!)
    user_id: Optional[str]  # User identifier for personalized memory
    document_type: Optional[str]  # Type of document (invoice, receipt, etc.)
    schema_id: Optional[str]  # ID of schema if loaded from memory
    use_memory: bool  # Whether to use memory features


# ============================================================================
# NODE FUNCTIONS
# ============================================================================

def parse_node(state: ExtractionState) -> ExtractionState:
    """
    Parse document using ParseDocumentTool.
    No nested agent - direct tool call.
    """
    print(f"\n{'='*80}")
    print(f"PARSE NODE: Parsing document {state['document_path']}")
    print(f"{'='*80}\n")

    try:
        parse_tool = ParseDocumentTool()
        result = parse_tool._run(state["document_path"])

        if result.get("success"):
            print(f"✓ Document parsed successfully")
            print(f"  Parsed file: {result.get('parsed_file_path')}")

            return {
                **state,
                "parsed_content": result.get("parsed_content"),
                "parsed_file_path": result.get("parsed_file_path"),
                "current_step": "schema",
                "status": WorkflowStatus.PARSING,
                "error": None,
                "updated_at": get_timestamp(),
            }
        else:
            error_msg = result.get("error", "Unknown parsing error")
            print(f"✗ Parsing failed: {error_msg}")

            return {
                **state,
                "current_step": "error",
                "status": WorkflowStatus.FAILED,
                "error": f"Parse error: {error_msg}",
                "updated_at": get_timestamp(),
            }

    except Exception as e:
        error_msg = f"Parse exception: {str(e)}"
        print(f"✗ {error_msg}")
        import traceback
        traceback.print_exc()

        return {
            **state,
            "current_step": "error",
            "status": WorkflowStatus.FAILED,
            "error": error_msg,
            "updated_at": get_timestamp(),
        }


def generate_schema_node(state: ExtractionState) -> ExtractionState:
    """
    Generate schema using GenerateSchemaTool.
    No nested agent - direct tool call.
    """
    print(f"\n{'='*80}")
    print(f"SCHEMA NODE: Generating schema from {state['template_path']}")
    print(f"{'='*80}\n")

    try:
        schema_tool = GenerateSchemaTool()
        result = schema_tool._run(state["template_path"])

        if result.get("success"):
            print(f"✓ Schema generated successfully")
            print(f"  Schema file: {result.get('schema_file_path')}")

            return {
                **state,
                "schema": result.get("schema"),
                "schema_file_path": result.get("schema_file_path"),
                "current_step": "approval",
                "status": WorkflowStatus.SCHEMA_GENERATION,
                "requires_approval": True,
                "error": None,
                "updated_at": get_timestamp(),
            }
        else:
            error_msg = result.get("error", "Unknown schema generation error")
            print(f"✗ Schema generation failed: {error_msg}")

            return {
                **state,
                "current_step": "error",
                "status": WorkflowStatus.FAILED,
                "error": f"Schema error: {error_msg}",
                "updated_at": get_timestamp(),
            }

    except Exception as e:
        error_msg = f"Schema exception: {str(e)}"
        print(f"✗ {error_msg}")
        import traceback
        traceback.print_exc()

        return {
            **state,
            "current_step": "error",
            "status": WorkflowStatus.FAILED,
            "error": error_msg,
            "updated_at": get_timestamp(),
        }


def await_approval_node(state: ExtractionState) -> ExtractionState:
    """
    Await human approval of schema.
    This is where the workflow pauses (interrupt).
    """
    print(f"\n{'='*80}")
    print(f"APPROVAL NODE: Awaiting human approval")
    print(f"{'='*80}\n")

    # Just mark as awaiting approval
    # The workflow will interrupt here
    return {
        **state,
        "current_step": "approval",
        "status": WorkflowStatus.AWAITING_APPROVAL,
        "requires_approval": True,
        "updated_at": get_timestamp(),
    }


def extract_node(state: ExtractionState) -> ExtractionState:
    """
    Extract data using ExtractDataTool.
    No nested agent - direct tool call with LLM structured output.
    """
    print(f"\n{'='*80}")
    print(f"EXTRACT NODE: Extracting data")
    print(f"{'='*80}\n")

    try:
        extract_tool = ExtractDataTool()

        # Use parsed content, schema, and optional custom prompt
        result = extract_tool._run(
            parsed_content=state.get("parsed_content", ""),
            schema=state.get("schema", {}),
            extraction_prompt=state.get("extraction_prompt")
        )

        if result.get("success"):
            print(f"✓ Data extracted successfully")
            print(f"  Extracted file: {result.get('extracted_file_path')}")

            return {
                **state,
                "extracted_data": result.get("extracted_data"),
                "extracted_file_path": result.get("extracted_file_path"),
                "current_step": "complete",
                "status": WorkflowStatus.COMPLETED,
                "requires_approval": False,
                "error": None,
                "updated_at": get_timestamp(),
            }
        else:
            error_msg = result.get("error", "Unknown extraction error")
            print(f"✗ Extraction failed: {error_msg}")

            return {
                **state,
                "current_step": "error",
                "status": WorkflowStatus.FAILED,
                "error": f"Extraction error: {error_msg}",
                "updated_at": get_timestamp(),
            }

    except Exception as e:
        error_msg = f"Extraction exception: {str(e)}"
        print(f"✗ {error_msg}")
        import traceback
        traceback.print_exc()

        return {
            **state,
            "current_step": "error",
            "status": WorkflowStatus.FAILED,
            "error": error_msg,
            "updated_at": get_timestamp(),
        }


# ============================================================================
# CONDITIONAL ROUTING
# ============================================================================

def should_continue_after_approval(state: ExtractionState) -> str:
    """
    Determine next step based on approval feedback.
    This is deterministic conditional routing.
    """
    approval_feedback = state.get("approval_feedback")

    if not approval_feedback:
        # Still waiting for approval - interrupt
        print("⏸ Workflow paused: waiting for human approval")
        return "waiting"

    elif "approve" in approval_feedback.lower():
        # Approved - proceed to extraction
        print("✓ Schema approved: proceeding to extraction")
        return "extract"

    else:
        # Rejected - regenerate schema
        print("✗ Schema rejected: regenerating schema")
        return "regenerate"


def should_retry_on_error(state: ExtractionState) -> str:
    """
    Determine if workflow should retry on error.
    """
    retry_count = state.get("retry_count", 0)
    max_retries = 2

    if retry_count < max_retries:
        print(f"⚠️ Retrying (attempt {retry_count + 1}/{max_retries})")
        return "retry"
    else:
        print(f"✗ Max retries reached, workflow failed")
        return "failed"


# ============================================================================
# GRAPH CONSTRUCTION
# ============================================================================

def build_extraction_workflow() -> StateGraph:
    """
    Build the explicit StateGraph workflow.
    Clear, deterministic, and easy to debug.
    """
    print("Building StateGraph workflow...")

    # Create graph
    workflow = StateGraph(ExtractionState)

    # Add nodes (direct tool calls, no nested agents!)
    workflow.add_node("parse", parse_node)
    workflow.add_node("generate_schema", generate_schema_node)
    workflow.add_node("await_approval", await_approval_node)
    workflow.add_node("extract", extract_node)

    # Add deterministic edges
    workflow.add_edge("parse", "generate_schema")
    workflow.add_edge("generate_schema", "await_approval")

    # Add conditional routing for approval
    workflow.add_conditional_edges(
        "await_approval",
        should_continue_after_approval,
        {
            "extract": "extract",
            "regenerate": "generate_schema",
            "waiting": END  # Interrupt here
        }
    )

    # Extraction leads to completion
    workflow.add_edge("extract", END)

    # Set entry point
    workflow.set_entry_point("parse")

    print("✓ StateGraph workflow built successfully")

    return workflow


def compile_workflow():
    """
    Compile the workflow with checkpointer.
    """
    workflow = build_extraction_workflow()

    compile_kwargs: Dict[str, Any] = {}

    if SqliteSaver:
        conn = sqlite3.connect(
            str(settings.DATABASE_PATH),
            check_same_thread=False
        )
        checkpointer = SqliteSaver(conn)
        compile_kwargs["checkpointer"] = checkpointer
        compile_kwargs["interrupt_before"] = ["await_approval"]

        print("✓ Workflow compiled with SQLite checkpointer")
        print(f"  Database: {settings.DATABASE_PATH}")
        print(f"  Interrupt points: ['await_approval']")
    else:
        print("⚠️ SQLite checkpointer unavailable - running without persistence")

    # Compile with interrupt before approval
    compiled = workflow.compile(**compile_kwargs)

    return compiled


# ============================================================================
# WORKFLOW EXECUTION FUNCTIONS
# ============================================================================

# Global compiled workflow instance
_workflow = None


def get_workflow():
    """Get or create the global workflow instance."""
    global _workflow
    if _workflow is None:
        _workflow = compile_workflow()
    return _workflow


def run_extraction_workflow_stategraph(
    document_path: str,
    template_path: str,
    thread_id: str,
    extraction_prompt: Optional[str] = None
) -> Dict[str, Any]:
    """
    Run extraction workflow using StateGraph.

    Args:
        document_path: Path to document file
        template_path: Path to template file
        thread_id: Unique thread ID for tracking
        extraction_prompt: Optional custom extraction prompt

    Returns:
        Dictionary with workflow results and state
    """
    print(f"\n{'#'*80}")
    print(f"# STARTING EXTRACTION WORKFLOW (StateGraph)")
    print(f"# Document: {document_path}")
    print(f"# Template: {template_path}")
    print(f"# Thread ID: {thread_id}")
    print(f"{'#'*80}\n")

    workflow = get_workflow()

    # Initial state
    initial_state: ExtractionState = {
        "document_path": document_path,
        "template_path": template_path,
        "extraction_prompt": extraction_prompt,
        "parsed_content": None,
        "parsed_file_path": None,
        "schema": None,
        "schema_file_path": None,
        "extracted_data": None,
        "extracted_file_path": None,
        "current_step": "parse",
        "requires_approval": False,
        "approval_feedback": None,
        "thread_id": thread_id,
        "status": WorkflowStatus.STARTED,
        "error": None,
        "retry_count": 0,
        "created_at": get_timestamp(),
        "updated_at": get_timestamp(),
    }

    # Configure with thread ID
    config = {"configurable": {"thread_id": thread_id}}

    try:
        # Invoke workflow
        result = workflow.invoke(initial_state, config)

        print(f"\n✓ Workflow invocation complete")
        print(f"  Current step: {result.get('current_step')}")
        print(f"  Status: {result.get('status')}")
        print(f"  Requires approval: {result.get('requires_approval')}")

        return result

    except Exception as e:
        error_msg = f"Workflow error: {str(e)}"
        print(f"\n✗ {error_msg}")
        import traceback
        traceback.print_exc()

        return {
            **initial_state,
            "current_step": "error",
            "status": WorkflowStatus.FAILED,
            "error": error_msg,
            "updated_at": get_timestamp(),
        }


def continue_workflow_after_approval_stategraph(
    thread_id: str,
    feedback: str
) -> Dict[str, Any]:
    """
    Continue workflow after human approval.

    Args:
        thread_id: Thread ID of paused workflow
        feedback: Human feedback ("approve" or "reject")

    Returns:
        Dictionary with workflow results and state
    """
    print(f"\n{'#'*80}")
    print(f"# CONTINUING WORKFLOW AFTER APPROVAL")
    print(f"# Thread ID: {thread_id}")
    print(f"# Feedback: {feedback}")
    print(f"{'#'*80}\n")

    workflow = get_workflow()
    config = {"configurable": {"thread_id": thread_id}}

    try:
        # Get current state
        current_state = workflow.get_state(config)

        if not current_state or not current_state.values:
            return {
                "status": "error",
                "error": "Workflow not found",
                "thread_id": thread_id,
            }

        # Update state with approval feedback
        updated_state = {
            **current_state.values,
            "approval_feedback": feedback,
            "updated_at": get_timestamp(),
        }

        # Continue workflow
        result = workflow.invoke(updated_state, config)

        print(f"\n✓ Workflow continuation complete")
        print(f"  Current step: {result.get('current_step')}")
        print(f"  Status: {result.get('status')}")
        print(f"  Requires approval: {result.get('requires_approval')}")

        return result

    except Exception as e:
        error_msg = f"Workflow continuation error: {str(e)}"
        print(f"\n✗ {error_msg}")
        import traceback
        traceback.print_exc()

        return {
            "status": WorkflowStatus.FAILED,
            "thread_id": thread_id,
            "error": error_msg,
            "updated_at": get_timestamp(),
        }


def get_workflow_status_stategraph(thread_id: str) -> Dict[str, Any]:
    """
    Get current workflow status.

    Args:
        thread_id: Thread ID of workflow

    Returns:
        Dictionary with workflow status
    """
    workflow = get_workflow()
    config = {"configurable": {"thread_id": thread_id}}

    try:
        state = workflow.get_state(config)

        if state and state.values:
            return {
                **state.values,
                "next_steps": state.next if hasattr(state, 'next') else [],
            }

        return {
            "status": "not_found",
            "thread_id": thread_id,
            "error": "Workflow not found",
        }

    except Exception as e:
        return {
            "status": "error",
            "thread_id": thread_id,
            "error": str(e),
        }
