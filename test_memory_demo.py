"""
Demo script showing how to use the memory system.
Run this to see memory features in action.
"""

from memory_integration import (
    track_extraction_start,
    track_schema_generation,
    track_approval_feedback,
    track_extraction_complete,
    get_similar_schemas,
    get_user_preferences,
    save_user_preferences,
    suggest_schema_from_memory,
    get_extraction_context
)
from memory import get_memory_store


def demo_user_preferences():
    """Demo: User preferences."""
    print("\n" + "=" * 80)
    print("DEMO 1: User Preferences")
    print("=" * 80)

    user_id = "demo_user"

    # Get preferences (creates defaults if not exist)
    prefs = get_user_preferences(user_id)
    print(f"\nDefault preferences:")
    for key, value in prefs.items():
        print(f"  {key}: {value}")

    # Update preferences
    prefs["default_model"] = "gpt-4-turbo"
    prefs["auto_save_schemas"] = False
    save_user_preferences(user_id, prefs)
    print("\n✓ Preferences updated")

    # Retrieve updated preferences
    updated_prefs = get_user_preferences(user_id)
    print(f"\nUpdated preferences:")
    for key, value in updated_prefs.items():
        print(f"  {key}: {value}")


def demo_schema_memory():
    """Demo: Saving and retrieving schemas."""
    print("\n" + "=" * 80)
    print("DEMO 2: Schema Memory")
    print("=" * 80)

    user_id = "demo_user"
    thread_id = "demo_thread_001"

    # Create a sample schema
    sample_schema = {
        "schema_name": "Invoice Schema",
        "description": "Schema for invoice extraction",
        "fields": [
            {"name": "invoice_number", "type": "string", "required": True},
            {"name": "date", "type": "date", "required": True},
            {"name": "total_amount", "type": "float", "required": True},
            {"name": "vendor_name", "type": "string", "required": True}
        ]
    }

    # Save schema to memory
    print("\n1. Saving schema to memory...")
    schema_id = track_schema_generation(
        user_id=user_id,
        thread_id=thread_id,
        schema_name="Invoice Schema",
        schema_data=sample_schema,
        save_to_memory=True
    )
    print(f"   Schema saved with ID: {schema_id}")

    # Retrieve schemas
    print("\n2. Retrieving user's schemas...")
    schemas = get_similar_schemas(user_id, limit=5)
    print(f"   Found {len(schemas)} schemas")
    for schema in schemas:
        print(f"   - {schema['schema_name']} (used {schema['use_count']} times)")

    # Try to get schema suggestion
    print("\n3. Testing schema suggestion...")
    suggestion = suggest_schema_from_memory(
        user_id=user_id,
        template_name="invoice_template.xlsx",
        document_type="invoice"
    )
    if suggestion:
        print(f"   ✓ Found matching schema: {suggestion['schema_data']['schema_name']}")
        print(f"   Used {suggestion['use_count']} times")
    else:
        print("   No matching schema found")


def demo_extraction_tracking():
    """Demo: Tracking extraction workflow."""
    print("\n" + "=" * 80)
    print("DEMO 3: Extraction Tracking")
    print("=" * 80)

    user_id = "demo_user"
    thread_id = "demo_thread_002"

    # Track extraction start
    print("\n1. Starting extraction...")
    track_extraction_start(
        user_id=user_id,
        thread_id=thread_id,
        document_path="/uploads/invoice_001.pdf",
        template_path="/uploads/templates/invoice.xlsx"
    )

    # Track approval
    print("\n2. User approved schema...")
    track_approval_feedback(
        user_id=user_id,
        thread_id=thread_id,
        feedback="approve"
    )

    # Track completion
    print("\n3. Completing extraction...")
    extracted_data = {
        "invoice_number": "INV-2025-001",
        "date": "2025-01-15",
        "total_amount": 1250.00,
        "vendor_name": "Acme Corp"
    }

    extraction_id = track_extraction_complete(
        user_id=user_id,
        thread_id=thread_id,
        document_type="invoice",
        template_name="invoice.xlsx",
        schema_id=None,
        success=True,
        extracted_data=extracted_data,
        feedback="Perfect extraction!"
    )
    print(f"   Extraction tracked: {extraction_id}")


def demo_analytics():
    """Demo: User statistics and analytics."""
    print("\n" + "=" * 80)
    print("DEMO 4: Analytics & Statistics")
    print("=" * 80)

    user_id = "demo_user"

    # Get user stats
    memory = get_memory_store()
    stats = memory.get_user_stats(user_id)

    print("\nUser Statistics:")
    print(f"  Total extractions: {stats['total_extractions']}")
    print(f"  Successful: {stats['successful_extractions']}")
    print(f"  Success rate: {stats['success_rate']}%")
    print(f"  Saved schemas: {stats['total_schemas']}")
    if stats['most_used_schema']['name']:
        print(f"  Most used schema: {stats['most_used_schema']['name']} ({stats['most_used_schema']['use_count']} times)")

    # Get extraction history
    print("\nRecent Extractions:")
    history = memory.get_extraction_history(user_id, limit=5)
    for i, extraction in enumerate(history, 1):
        status = "✓" if extraction['success'] else "✗"
        print(f"  {i}. {status} {extraction['document_type']} - {extraction['created_at']}")


def demo_conversation_memory():
    """Demo: Conversation history."""
    print("\n" + "=" * 80)
    print("DEMO 5: Conversation Memory")
    print("=" * 80)

    thread_id = "demo_thread_002"

    # Get conversation history
    memory = get_memory_store()
    messages = memory.get_conversation_history(thread_id, limit=10)

    print(f"\nConversation history for thread: {thread_id}")
    print(f"Total messages: {len(messages)}\n")

    for msg in messages:
        role_icon = "🔹" if msg['role'] == "system" else "💬" if msg['role'] == "user" else "🤖"
        print(f"{role_icon} [{msg['role']}] {msg['content']}")
        print(f"   Time: {msg['created_at']}")
        print()


def demo_extraction_context():
    """Demo: Get full extraction context."""
    print("\n" + "=" * 80)
    print("DEMO 6: Extraction Context")
    print("=" * 80)

    user_id = "demo_user"

    # Get comprehensive context
    context = get_extraction_context(user_id, document_type="invoice")

    print("\nExtraction Context:")
    print(f"\nUser Stats:")
    print(f"  Total extractions: {context['user_stats']['total_extractions']}")
    print(f"  Success rate: {context['user_stats']['success_rate']}%")

    print(f"\nRecent Schemas: {len(context['recent_schemas'])}")
    for schema in context['recent_schemas'][:3]:
        print(f"  - {schema['schema_name']}")

    print(f"\nRecent Extractions: {len(context['extraction_history'])}")
    for extraction in context['extraction_history'][:3]:
        print(f"  - {extraction['document_type']} ({extraction['created_at']})")


def main():
    """Run all demos."""
    print("\n" + "#" * 80)
    print("#" + " " * 78 + "#")
    print("#" + "  MEMORY SYSTEM DEMONSTRATION".center(78) + "#")
    print("#" + " " * 78 + "#")
    print("#" * 80)

    try:
        # Run all demos
        demo_user_preferences()
        demo_schema_memory()
        demo_extraction_tracking()
        demo_analytics()
        demo_conversation_memory()
        demo_extraction_context()

        print("\n" + "=" * 80)
        print("✓ All demos completed successfully!")
        print("=" * 80)
        print("\nMemory databases created:")
        print("  - memory_store.db (long-term memory)")
        print("  - extractor.db (workflow checkpoints)")
        print("\nYou can now use the memory API endpoints at:")
        print("  http://localhost:8000/docs (after starting the API)")
        print("=" * 80 + "\n")

    except Exception as e:
        print(f"\n✗ Error during demo: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
