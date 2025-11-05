"""
Memory system for the StateGraph document extraction workflow.

Implements three types of memory:
1. Short-term memory: Thread-level conversation history (SQLite checkpoint)
2. Long-term memory: User preferences, schemas, and extraction patterns
3. Semantic memory: Vector-based similarity search for past extractions
"""

import json
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from datetime import datetime
import sqlite3

from config import settings
from utils import get_timestamp


# ============================================================================
# MEMORY STORE IMPLEMENTATION
# ============================================================================

class DocumentMemoryStore:
    """
    Long-term memory store for user preferences and extraction patterns.
    Stores user-specific data that persists across sessions.
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize memory store with SQLite database.

        Args:
            db_path: Path to SQLite database. Defaults to memory_store.db
        """
        self.db_path = db_path or (settings.BASE_DIR / "memory_store.db")
        self._init_database()

    def _init_database(self):
        """Initialize database tables for memory storage."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        # User preferences table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id TEXT PRIMARY KEY,
                preferences TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # Schema templates table (remember frequently used schemas)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_memory (
                schema_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                schema_name TEXT NOT NULL,
                schema_data TEXT NOT NULL,
                use_count INTEGER DEFAULT 1,
                last_used TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES user_preferences(user_id)
            )
        """)

        # Extraction history (learn from past extractions)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS extraction_history (
                extraction_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                document_type TEXT,
                template_name TEXT,
                schema_id TEXT,
                success BOOLEAN NOT NULL,
                feedback TEXT,
                extracted_fields TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES user_preferences(user_id),
                FOREIGN KEY (schema_id) REFERENCES schema_memory(schema_id)
            )
        """)

        # Conversation memory (track interactions)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversation_memory (
                conversation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                thread_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES user_preferences(user_id)
            )
        """)

        # Document patterns (remember successful extraction patterns)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS document_patterns (
                pattern_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                document_type TEXT NOT NULL,
                pattern_description TEXT NOT NULL,
                schema_suggestions TEXT,
                extraction_tips TEXT,
                success_rate REAL DEFAULT 1.0,
                use_count INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES user_preferences(user_id)
            )
        """)

        conn.commit()
        conn.close()
        print(f"✓ Memory store initialized: {self.db_path}")

    # ========================================================================
    # USER PREFERENCES
    # ========================================================================

    def save_user_preferences(self, user_id: str, preferences: Dict[str, Any]):
        """
        Save user preferences (default models, extraction settings, etc.).

        Args:
            user_id: Unique user identifier
            preferences: Dictionary of user preferences
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        timestamp = get_timestamp()
        prefs_json = json.dumps(preferences)

        cursor.execute("""
            INSERT OR REPLACE INTO user_preferences (user_id, preferences, created_at, updated_at)
            VALUES (?, ?, ?, ?)
        """, (user_id, prefs_json, timestamp, timestamp))

        conn.commit()
        conn.close()
        print(f"✓ Saved preferences for user: {user_id}")

    def get_user_preferences(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve user preferences.

        Args:
            user_id: Unique user identifier

        Returns:
            Dictionary of preferences or None if not found
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            SELECT preferences FROM user_preferences WHERE user_id = ?
        """, (user_id,))

        result = cursor.fetchone()
        conn.close()

        if result:
            return json.loads(result[0])
        return None

    # ========================================================================
    # SCHEMA MEMORY
    # ========================================================================

    def save_schema(self, user_id: str, schema_name: str, schema_data: Dict[str, Any]) -> str:
        """
        Save a schema to memory for reuse.

        Args:
            user_id: Unique user identifier
            schema_name: Name of the schema
            schema_data: Schema definition

        Returns:
            schema_id: Unique identifier for the saved schema
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        timestamp = get_timestamp()
        schema_id = f"schema_{user_id}_{timestamp.replace(':', '').replace('-', '')}"
        schema_json = json.dumps(schema_data)

        cursor.execute("""
            INSERT OR REPLACE INTO schema_memory
            (schema_id, user_id, schema_name, schema_data, use_count, last_used, created_at)
            VALUES (?, ?, ?, ?, 1, ?, ?)
        """, (schema_id, user_id, schema_name, schema_json, timestamp, timestamp))

        conn.commit()
        conn.close()
        print(f"✓ Saved schema: {schema_name} (ID: {schema_id})")
        return schema_id

    def get_schema(self, schema_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a saved schema.

        Args:
            schema_id: Schema identifier

        Returns:
            Schema data or None if not found
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            SELECT schema_data FROM schema_memory WHERE schema_id = ?
        """, (schema_id,))

        result = cursor.fetchone()
        conn.close()

        if result:
            return json.loads(result[0])
        return None

    def get_user_schemas(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get user's most frequently used schemas.

        Args:
            user_id: Unique user identifier
            limit: Maximum number of schemas to return

        Returns:
            List of schema metadata dictionaries
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            SELECT schema_id, schema_name, use_count, last_used, created_at
            FROM schema_memory
            WHERE user_id = ?
            ORDER BY use_count DESC, last_used DESC
            LIMIT ?
        """, (user_id, limit))

        results = cursor.fetchall()
        conn.close()

        schemas = []
        for row in results:
            schemas.append({
                "schema_id": row[0],
                "schema_name": row[1],
                "use_count": row[2],
                "last_used": row[3],
                "created_at": row[4]
            })

        return schemas

    def increment_schema_usage(self, schema_id: str):
        """
        Increment usage counter when a schema is reused.

        Args:
            schema_id: Schema identifier
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        timestamp = get_timestamp()

        cursor.execute("""
            UPDATE schema_memory
            SET use_count = use_count + 1, last_used = ?
            WHERE schema_id = ?
        """, (timestamp, schema_id))

        conn.commit()
        conn.close()

    # ========================================================================
    # EXTRACTION HISTORY
    # ========================================================================

    def save_extraction_history(
        self,
        user_id: str,
        thread_id: str,
        document_type: str,
        template_name: str,
        schema_id: Optional[str],
        success: bool,
        feedback: Optional[str] = None,
        extracted_fields: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Save extraction history for learning and analytics.

        Args:
            user_id: Unique user identifier
            thread_id: Workflow thread ID
            document_type: Type of document (invoice, receipt, etc.)
            template_name: Template used for extraction
            schema_id: Schema used (if any)
            success: Whether extraction was successful
            feedback: Optional user feedback
            extracted_fields: Fields that were extracted

        Returns:
            extraction_id: Unique identifier for this extraction
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        timestamp = get_timestamp()
        extraction_id = thread_id
        fields_json = json.dumps(extracted_fields) if extracted_fields else None

        cursor.execute("""
            INSERT INTO extraction_history
            (extraction_id, user_id, document_type, template_name, schema_id,
             success, feedback, extracted_fields, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (extraction_id, user_id, document_type, template_name, schema_id,
              success, feedback, fields_json, timestamp))

        conn.commit()
        conn.close()
        print(f"✓ Saved extraction history: {extraction_id}")
        return extraction_id

    def get_extraction_history(
        self,
        user_id: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Get user's extraction history.

        Args:
            user_id: Unique user identifier
            limit: Maximum number of records to return

        Returns:
            List of extraction history records
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            SELECT extraction_id, document_type, template_name, schema_id,
                   success, feedback, created_at
            FROM extraction_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (user_id, limit))

        results = cursor.fetchall()
        conn.close()

        history = []
        for row in results:
            history.append({
                "extraction_id": row[0],
                "document_type": row[1],
                "template_name": row[2],
                "schema_id": row[3],
                "success": bool(row[4]),
                "feedback": row[5],
                "created_at": row[6]
            })

        return history

    # ========================================================================
    # CONVERSATION MEMORY
    # ========================================================================

    def add_conversation_message(
        self,
        user_id: str,
        thread_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Add a message to conversation memory.

        Args:
            user_id: Unique user identifier
            thread_id: Workflow thread ID
            role: Message role (user, assistant, system)
            content: Message content
            metadata: Optional metadata dictionary
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        timestamp = get_timestamp()
        metadata_json = json.dumps(metadata) if metadata else None

        cursor.execute("""
            INSERT INTO conversation_memory
            (user_id, thread_id, role, content, metadata, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, thread_id, role, content, metadata_json, timestamp))

        conn.commit()
        conn.close()

    def get_conversation_history(
        self,
        thread_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get conversation history for a thread.

        Args:
            thread_id: Workflow thread ID
            limit: Maximum number of messages to return

        Returns:
            List of conversation messages
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            SELECT role, content, metadata, created_at
            FROM conversation_memory
            WHERE thread_id = ?
            ORDER BY created_at ASC
            LIMIT ?
        """, (thread_id, limit))

        results = cursor.fetchall()
        conn.close()

        messages = []
        for row in results:
            message = {
                "role": row[0],
                "content": row[1],
                "created_at": row[3]
            }
            if row[2]:
                message["metadata"] = json.loads(row[2])
            messages.append(message)

        return messages

    # ========================================================================
    # DOCUMENT PATTERNS
    # ========================================================================

    def save_document_pattern(
        self,
        user_id: str,
        document_type: str,
        pattern_description: str,
        schema_suggestions: Optional[Dict[str, Any]] = None,
        extraction_tips: Optional[str] = None
    ) -> str:
        """
        Save a successful document extraction pattern.

        Args:
            user_id: Unique user identifier
            document_type: Type of document
            pattern_description: Description of the pattern
            schema_suggestions: Suggested schema for this pattern
            extraction_tips: Tips for extracting from this pattern

        Returns:
            pattern_id: Unique identifier for the pattern
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        timestamp = get_timestamp()
        pattern_id = f"pattern_{document_type}_{timestamp.replace(':', '').replace('-', '')}"
        schema_json = json.dumps(schema_suggestions) if schema_suggestions else None

        cursor.execute("""
            INSERT INTO document_patterns
            (pattern_id, user_id, document_type, pattern_description,
             schema_suggestions, extraction_tips, success_rate, use_count, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1.0, 1, ?, ?)
        """, (pattern_id, user_id, document_type, pattern_description,
              schema_json, extraction_tips, timestamp, timestamp))

        conn.commit()
        conn.close()
        print(f"✓ Saved document pattern: {pattern_id}")
        return pattern_id

    def get_document_patterns(
        self,
        user_id: str,
        document_type: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get saved document patterns.

        Args:
            user_id: Unique user identifier
            document_type: Filter by document type (optional)
            limit: Maximum number of patterns to return

        Returns:
            List of document patterns
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        if document_type:
            cursor.execute("""
                SELECT pattern_id, document_type, pattern_description,
                       schema_suggestions, extraction_tips, success_rate, use_count
                FROM document_patterns
                WHERE user_id = ? AND document_type = ?
                ORDER BY success_rate DESC, use_count DESC
                LIMIT ?
            """, (user_id, document_type, limit))
        else:
            cursor.execute("""
                SELECT pattern_id, document_type, pattern_description,
                       schema_suggestions, extraction_tips, success_rate, use_count
                FROM document_patterns
                WHERE user_id = ?
                ORDER BY success_rate DESC, use_count DESC
                LIMIT ?
            """, (user_id, limit))

        results = cursor.fetchall()
        conn.close()

        patterns = []
        for row in results:
            pattern = {
                "pattern_id": row[0],
                "document_type": row[1],
                "pattern_description": row[2],
                "extraction_tips": row[4],
                "success_rate": row[5],
                "use_count": row[6]
            }
            if row[3]:
                pattern["schema_suggestions"] = json.loads(row[3])
            patterns.append(pattern)

        return patterns

    # ========================================================================
    # ANALYTICS & INSIGHTS
    # ========================================================================

    def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        """
        Get user statistics and insights.

        Args:
            user_id: Unique user identifier

        Returns:
            Dictionary of user statistics
        """
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        # Total extractions
        cursor.execute("""
            SELECT COUNT(*) FROM extraction_history WHERE user_id = ?
        """, (user_id,))
        total_extractions = cursor.fetchone()[0]

        # Successful extractions
        cursor.execute("""
            SELECT COUNT(*) FROM extraction_history WHERE user_id = ? AND success = 1
        """, (user_id,))
        successful_extractions = cursor.fetchone()[0]

        # Most used schema
        cursor.execute("""
            SELECT schema_name, use_count FROM schema_memory
            WHERE user_id = ?
            ORDER BY use_count DESC
            LIMIT 1
        """, (user_id,))
        most_used_schema = cursor.fetchone()

        # Saved schemas count
        cursor.execute("""
            SELECT COUNT(*) FROM schema_memory WHERE user_id = ?
        """, (user_id,))
        total_schemas = cursor.fetchone()[0]

        conn.close()

        success_rate = (successful_extractions / total_extractions * 100) if total_extractions > 0 else 0

        return {
            "total_extractions": total_extractions,
            "successful_extractions": successful_extractions,
            "success_rate": round(success_rate, 2),
            "total_schemas": total_schemas,
            "most_used_schema": {
                "name": most_used_schema[0] if most_used_schema else None,
                "use_count": most_used_schema[1] if most_used_schema else 0
            }
        }


# ============================================================================
# GLOBAL MEMORY STORE INSTANCE
# ============================================================================

_memory_store: Optional[DocumentMemoryStore] = None


def get_memory_store() -> DocumentMemoryStore:
    """Get or create the global memory store instance."""
    global _memory_store
    if _memory_store is None:
        _memory_store = DocumentMemoryStore()
    return _memory_store
