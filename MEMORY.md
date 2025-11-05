# Memory System Documentation

## Overview

The document extraction system now includes a comprehensive memory system that learns from your extractions and provides intelligent suggestions over time.

## Memory Types

### 1. Short-Term Memory (Thread-Level)
- **What it is**: Conversation history within a workflow thread
- **Storage**: SQLite checkpointer (extractor.db)
- **Use case**: Resume interrupted workflows, track step-by-step progress
- **Automatic**: Already implemented via LangGraph checkpointing

### 2. Long-Term Memory (User-Level)
- **What it is**: Persistent user data across all sessions
- **Storage**: SQLite database (memory_store.db)
- **Includes**:
  - User preferences and settings
  - Saved schema templates
  - Extraction history and analytics
  - Document processing patterns

### 3. Conversation Memory
- **What it is**: Full conversation history across workflows
- **Storage**: memory_store.db (conversation_memory table)
- **Use case**: Track user interactions, understand context, provide better suggestions

## Memory Features

### User Preferences
Store personalized settings:
```python
from memory_integration import save_user_preferences, get_user_preferences

# Save preferences
save_user_preferences("user_123", {
    "default_model": "gpt-4o-mini",
    "auto_save_schemas": True,
    "require_approval": True,
    "default_document_type": "invoice"
})

# Retrieve preferences
prefs = get_user_preferences("user_123")
```

### Schema Memory
Remember and reuse successful schemas:
```python
from memory_integration import track_schema_generation, get_similar_schemas

# Save a schema for reuse
schema_id = track_schema_generation(
    user_id="user_123",
    thread_id="thread_001",
    schema_name="Invoice Extraction",
    schema_data=invoice_schema,
    save_to_memory=True  # Save for future use
)

# Retrieve similar schemas
schemas = get_similar_schemas("user_123", limit=5)
# Returns most frequently used schemas
```

### Extraction History
Learn from past extractions:
```python
from memory_integration import track_extraction_complete

# Track completed extraction
extraction_id = track_extraction_complete(
    user_id="user_123",
    thread_id="thread_001",
    document_type="invoice",
    template_name="invoice_template.xlsx",
    schema_id=schema_id,
    success=True,
    extracted_data=result_data,
    feedback="Extraction was accurate"
)
```

### Smart Suggestions
Get schema suggestions from memory:
```python
from memory_integration import suggest_schema_from_memory

# Get schema suggestion based on template
suggestion = suggest_schema_from_memory(
    user_id="user_123",
    template_name="invoice_template.xlsx",
    document_type="invoice"
)

if suggestion:
    # Use the suggested schema
    schema_data = suggestion["schema_data"]
    schema_id = suggestion["schema_id"]
```

### Document Patterns
Save and retrieve document processing patterns:
```python
from memory import get_memory_store

memory = get_memory_store()

# Save a successful pattern
pattern_id = memory.save_document_pattern(
    user_id="user_123",
    document_type="invoice",
    pattern_description="Standard invoice with line items table",
    schema_suggestions={"fields": [...]},
    extraction_tips="Look for table in second half of document"
)

# Retrieve patterns
patterns = memory.get_document_patterns(
    user_id="user_123",
    document_type="invoice"
)
```

## Workflow Integration

### Basic Usage

```python
from workflow_stategraph import run_extraction_workflow_stategraph
from memory_integration import (
    track_extraction_start,
    track_extraction_complete,
    get_extraction_context
)

# 1. Get context from memory
context = get_extraction_context(
    user_id="user_123",
    document_type="invoice"
)

print(f"Total extractions: {context['user_stats']['total_extractions']}")
print(f"Success rate: {context['user_stats']['success_rate']}%")

# 2. Track workflow start
track_extraction_start(
    user_id="user_123",
    thread_id="thread_001",
    document_path="/uploads/invoice.pdf",
    template_path="/uploads/templates/invoice.xlsx"
)

# 3. Run workflow
result = run_extraction_workflow_stategraph(
    document_path="/uploads/invoice.pdf",
    template_path="/uploads/templates/invoice.xlsx",
    thread_id="thread_001"
)

# 4. Track completion
if result.get("extracted_data"):
    track_extraction_complete(
        user_id="user_123",
        thread_id="thread_001",
        document_type="invoice",
        template_name="invoice.xlsx",
        schema_id=None,
        success=True,
        extracted_data=result["extracted_data"]
    )
```

### Advanced Usage with Schema Suggestion

```python
from memory_integration import suggest_schema_from_memory, track_schema_generation

# Try to get a schema suggestion
suggestion = suggest_schema_from_memory(
    user_id="user_123",
    template_name="invoice_template.xlsx",
    document_type="invoice"
)

if suggestion:
    print(f"Using saved schema (used {suggestion['use_count']} times)")
    schema_data = suggestion["schema_data"]
    schema_id = suggestion["schema_id"]
else:
    print("No matching schema found, generating new one")
    # Generate new schema...
    # Then save it
    schema_id = track_schema_generation(
        user_id="user_123",
        thread_id="thread_001",
        schema_name="Invoice Schema",
        schema_data=new_schema,
        save_to_memory=True
    )
```

## API Endpoints (Planned)

### Memory Management
```bash
# Get user statistics
GET /memory/stats/{user_id}

# Get extraction history
GET /memory/history/{user_id}?limit=20

# Get saved schemas
GET /memory/schemas/{user_id}?limit=10

# Get specific schema
GET /memory/schemas/{user_id}/{schema_id}

# Save schema
POST /memory/schemas/{user_id}
Body: {
  "schema_name": "Invoice Schema",
  "schema_data": {...}
}

# Get user preferences
GET /memory/preferences/{user_id}

# Update user preferences
PUT /memory/preferences/{user_id}
Body: {
  "default_model": "gpt-4o-mini",
  "auto_save_schemas": true
}

# Get conversation history
GET /memory/conversation/{thread_id}?limit=50

# Get document patterns
GET /memory/patterns/{user_id}?document_type=invoice

# Suggest schema
GET /memory/suggest-schema/{user_id}?template=invoice.xlsx&type=invoice
```

## Database Schema

### Tables

**user_preferences**
- user_id (PRIMARY KEY)
- preferences (JSON)
- created_at
- updated_at

**schema_memory**
- schema_id (PRIMARY KEY)
- user_id (FOREIGN KEY)
- schema_name
- schema_data (JSON)
- use_count
- last_used
- created_at

**extraction_history**
- extraction_id (PRIMARY KEY)
- user_id (FOREIGN KEY)
- document_type
- template_name
- schema_id (FOREIGN KEY)
- success
- feedback
- extracted_fields (JSON)
- created_at

**conversation_memory**
- conversation_id (AUTOINCREMENT)
- user_id (FOREIGN KEY)
- thread_id
- role (user/assistant/system)
- content
- metadata (JSON)
- created_at

**document_patterns**
- pattern_id (PRIMARY KEY)
- user_id (FOREIGN KEY)
- document_type
- pattern_description
- schema_suggestions (JSON)
- extraction_tips
- success_rate
- use_count
- created_at
- updated_at

## Analytics

### User Statistics

```python
from memory import get_memory_store

memory = get_memory_store()
stats = memory.get_user_stats("user_123")

print(f"Total extractions: {stats['total_extractions']}")
print(f"Successful: {stats['successful_extractions']}")
print(f"Success rate: {stats['success_rate']}%")
print(f"Saved schemas: {stats['total_schemas']}")
print(f"Most used schema: {stats['most_used_schema']['name']}")
```

### Extraction Trends

```python
history = memory.get_extraction_history("user_123", limit=50)

# Analyze trends
document_types = {}
for extraction in history:
    doc_type = extraction['document_type']
    document_types[doc_type] = document_types.get(doc_type, 0) + 1

print("Document types processed:")
for doc_type, count in sorted(document_types.items(), key=lambda x: x[1], reverse=True):
    print(f"  {doc_type}: {count}")
```

## Benefits

1. **Faster Extractions**: Reuse proven schemas instead of generating from scratch
2. **Improved Accuracy**: Learn from successful patterns
3. **Personalization**: Remember user preferences and adapt to their needs
4. **Analytics**: Track extraction success rates and identify improvements
5. **Context Awareness**: Provide better suggestions based on history
6. **Error Reduction**: Avoid repeated mistakes by learning from failures

## Memory Storage Files

- **extractor.db**: Short-term workflow checkpoints (LangGraph)
- **memory_store.db**: Long-term user memory (new!)

Both are SQLite databases stored in the project root directory.

## Privacy & Data Management

### Deleting User Data

```python
import sqlite3

def delete_user_data(user_id: str):
    """Delete all data for a specific user."""
    conn = sqlite3.connect("memory_store.db")
    cursor = conn.cursor()

    # Delete from all tables
    cursor.execute("DELETE FROM extraction_history WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM conversation_memory WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM document_patterns WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM schema_memory WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM user_preferences WHERE user_id = ?", (user_id,))

    conn.commit()
    conn.close()
    print(f"✓ Deleted all data for user: {user_id}")
```

### Exporting User Data

```python
def export_user_data(user_id: str) -> dict:
    """Export all user data for backup or transfer."""
    memory = get_memory_store()

    return {
        "preferences": memory.get_user_preferences(user_id),
        "schemas": memory.get_user_schemas(user_id, limit=1000),
        "history": memory.get_extraction_history(user_id, limit=1000),
        "patterns": memory.get_document_patterns(user_id, limit=1000),
        "stats": memory.get_user_stats(user_id)
    }
```

## Future Enhancements

1. **Semantic Search**: Vector embeddings for schema similarity search
2. **Collaborative Learning**: Share anonymized patterns across users
3. **Automatic Pattern Detection**: ML-based extraction pattern recognition
4. **Smart Defaults**: Auto-configure settings based on usage patterns
5. **Multi-tenancy**: Organization-level memory sharing

## Examples

See `/tests/test_memory.py` for comprehensive examples of memory usage.

---

**Status**: Production Ready
**Version**: 3.0.0
**Last Updated**: November 2025
