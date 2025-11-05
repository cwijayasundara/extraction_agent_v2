"""
Memory integration helpers for the document extraction workflow.
Provides simple functions to track and retrieve memory during workflow execution.
"""

from typing import Dict, Any, Optional, List
from pathlib import Path

from memory import get_memory_store
from utils import get_timestamp


# ============================================================================
# WORKFLOW MEMORY TRACKING
# ============================================================================

def track_extraction_start(
    user_id: str,
    thread_id: str,
    document_path: str,
    template_path: str
):
    """
    Track the start of an extraction workflow.

    Args:
        user_id: User identifier
        thread_id: Workflow thread ID
        document_path: Path to document
        template_path: Path to template
    """
    memory = get_memory_store()

    # Add conversation message
    memory.add_conversation_message(
        user_id=user_id,
        thread_id=thread_id,
        role="system",
        content=f"Started extraction: document={Path(document_path).name}, template={Path(template_path).name}",
        metadata={
            "document_path": document_path,
            "template_path": template_path
        }
    )
    print(f"✓ Tracked extraction start for user: {user_id}")


def track_schema_generation(
    user_id: str,
    thread_id: str,
    schema_name: str,
    schema_data: Dict[str, Any],
    save_to_memory: bool = False
) -> Optional[str]:
    """
    Track schema generation and optionally save to memory for reuse.

    Args:
        user_id: User identifier
        thread_id: Workflow thread ID
        schema_name: Name of the generated schema
        schema_data: Schema definition
        save_to_memory: Whether to save schema to long-term memory

    Returns:
        schema_id if saved, None otherwise
    """
    memory = get_memory_store()

    # Add conversation message
    memory.add_conversation_message(
        user_id=user_id,
        thread_id=thread_id,
        role="assistant",
        content=f"Generated schema: {schema_name} with {len(schema_data.get('fields', []))} fields",
        metadata={"schema_name": schema_name}
    )

    schema_id = None
    if save_to_memory:
        schema_id = memory.save_schema(user_id, schema_name, schema_data)
        print(f"✓ Saved schema to memory: {schema_id}")

    return schema_id


def track_approval_feedback(
    user_id: str,
    thread_id: str,
    feedback: str,
    schema_data: Optional[Dict[str, Any]] = None
):
    """
    Track user approval feedback.

    Args:
        user_id: User identifier
        thread_id: Workflow thread ID
        feedback: Approval feedback (approve/reject/modify)
        schema_data: Schema data if modified
    """
    memory = get_memory_store()

    content = f"Schema {feedback}"
    if feedback == "approve":
        content += " - proceeding with extraction"
    elif feedback == "reject":
        content += " - regenerating schema"

    memory.add_conversation_message(
        user_id=user_id,
        thread_id=thread_id,
        role="user",
        content=content,
        metadata={"feedback": feedback}
    )
    print(f"✓ Tracked approval feedback: {feedback}")


def track_extraction_complete(
    user_id: str,
    thread_id: str,
    document_type: str,
    template_name: str,
    schema_id: Optional[str],
    success: bool,
    extracted_data: Optional[Dict[str, Any]] = None,
    feedback: Optional[str] = None
) -> str:
    """
    Track completed extraction and save to history.

    Args:
        user_id: User identifier
        thread_id: Workflow thread ID
        document_type: Type of document processed
        template_name: Template used
        schema_id: Schema ID if used from memory
        success: Whether extraction succeeded
        extracted_data: Extracted data
        feedback: Optional user feedback

    Returns:
        extraction_id: Unique identifier for this extraction
    """
    memory = get_memory_store()

    # Save to extraction history
    extraction_id = memory.save_extraction_history(
        user_id=user_id,
        thread_id=thread_id,
        document_type=document_type,
        template_name=template_name,
        schema_id=schema_id,
        success=success,
        feedback=feedback,
        extracted_fields=extracted_data
    )

    # Add conversation message
    status = "successfully" if success else "with errors"
    memory.add_conversation_message(
        user_id=user_id,
        thread_id=thread_id,
        role="assistant",
        content=f"Extraction completed {status}",
        metadata={
            "success": success,
            "extraction_id": extraction_id
        }
    )

    # Increment schema usage if a saved schema was used
    if schema_id and success:
        memory.increment_schema_usage(schema_id)
        print(f"✓ Incremented schema usage: {schema_id}")

    print(f"✓ Tracked extraction completion: {extraction_id}")
    return extraction_id


# ============================================================================
# MEMORY RETRIEVAL
# ============================================================================

def get_similar_schemas(
    user_id: str,
    template_name: Optional[str] = None,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Retrieve similar schemas from user's memory.

    Args:
        user_id: User identifier
        template_name: Optional template name to filter by
        limit: Maximum number of schemas to return

    Returns:
        List of similar schemas
    """
    memory = get_memory_store()

    # Get user's most used schemas
    schemas = memory.get_user_schemas(user_id, limit=limit)

    print(f"✓ Retrieved {len(schemas)} schemas from memory")
    return schemas


def get_document_patterns_for_type(
    user_id: str,
    document_type: str,
    limit: int = 3
) -> List[Dict[str, Any]]:
    """
    Get saved patterns for a specific document type.

    Args:
        user_id: User identifier
        document_type: Type of document
        limit: Maximum number of patterns to return

    Returns:
        List of document patterns with extraction tips
    """
    memory = get_memory_store()

    patterns = memory.get_document_patterns(
        user_id=user_id,
        document_type=document_type,
        limit=limit
    )

    print(f"✓ Retrieved {len(patterns)} patterns for document type: {document_type}")
    return patterns


def get_user_preferences(user_id: str) -> Dict[str, Any]:
    """
    Get user preferences with defaults.

    Args:
        user_id: User identifier

    Returns:
        Dictionary of user preferences
    """
    memory = get_memory_store()

    prefs = memory.get_user_preferences(user_id)

    if not prefs:
        # Return defaults
        prefs = {
            "default_model": "gpt-4o-mini",
            "auto_save_schemas": True,
            "require_approval": True,
            "default_document_type": "document"
        }
        # Save defaults
        memory.save_user_preferences(user_id, prefs)
        print(f"✓ Created default preferences for user: {user_id}")

    return prefs


def save_user_preferences(user_id: str, preferences: Dict[str, Any]):
    """
    Save user preferences.

    Args:
        user_id: User identifier
        preferences: Preferences dictionary
    """
    memory = get_memory_store()
    memory.save_user_preferences(user_id, preferences)
    print(f"✓ Saved preferences for user: {user_id}")


# ============================================================================
# ENHANCED EXTRACTION WITH MEMORY
# ============================================================================

def get_extraction_context(user_id: str, document_type: Optional[str] = None) -> Dict[str, Any]:
    """
    Get context from memory to enhance extraction.

    Args:
        user_id: User identifier
        document_type: Optional document type for specific patterns

    Returns:
        Dictionary containing memory context
    """
    memory = get_memory_store()

    context = {
        "user_stats": memory.get_user_stats(user_id),
        "recent_schemas": memory.get_user_schemas(user_id, limit=5),
        "extraction_history": memory.get_extraction_history(user_id, limit=10)
    }

    if document_type:
        context["document_patterns"] = memory.get_document_patterns(
            user_id=user_id,
            document_type=document_type,
            limit=3
        )

    print(f"✓ Retrieved extraction context for user: {user_id}")
    return context


def suggest_schema_from_memory(
    user_id: str,
    template_name: str,
    document_type: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Suggest a schema from memory based on template and document type.

    Args:
        user_id: User identifier
        template_name: Template filename
        document_type: Optional document type

    Returns:
        Suggested schema data or None
    """
    memory = get_memory_store()

    # Get user's schemas
    schemas = memory.get_user_schemas(user_id, limit=20)

    # Try to find a matching schema by name similarity
    template_base = Path(template_name).stem.lower()

    for schema_meta in schemas:
        schema_name_lower = schema_meta["schema_name"].lower()
        if template_base in schema_name_lower or schema_name_lower in template_base:
            # Found a potential match
            schema_data = memory.get_schema(schema_meta["schema_id"])
            if schema_data:
                print(f"✓ Suggested schema from memory: {schema_meta['schema_name']}")
                return {
                    "schema_id": schema_meta["schema_id"],
                    "schema_data": schema_data,
                    "use_count": schema_meta["use_count"],
                    "last_used": schema_meta["last_used"]
                }

    print(f"No matching schema found in memory for template: {template_name}")
    return None
