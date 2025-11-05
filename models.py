"""
Pydantic models for the StateGraph-based document extraction system.
"""
from typing import Optional, Dict, Any, List

try:  # Pydantic v2
    from pydantic import BaseModel, Field, ConfigDict
    _PYDANTIC_V2 = True
except ImportError:  # pragma: no cover - Pydantic v1 fallback
    from pydantic import BaseModel, Field  # type: ignore
    ConfigDict = None  # type: ignore
    _PYDANTIC_V2 = False


# Tool Result Models


if _PYDANTIC_V2:

    class ModelBase(BaseModel):
        """Base model with relaxed namespace protection to allow `schema` fields."""

        model_config = ConfigDict(protected_namespaces=(), populate_by_name=True)

        def model_dump(self, *args, **kwargs):  # type: ignore[override]
            """Default to using aliases when dumping."""
            kwargs.setdefault("by_alias", True)
            return super().model_dump(*args, **kwargs)

else:  # pragma: no cover - Pydantic v1

    class ModelBase(BaseModel):
        """Base model with relaxed namespace protection to allow `schema` fields."""

        class Config:
            protected_namespaces = ()
            allow_population_by_field_name = True

        def dict(self, *args, **kwargs):  # type: ignore[override]
            kwargs.setdefault("by_alias", True)
            return super().dict(*args, **kwargs)


class ParseResult(ModelBase):
    """Result from document parsing."""

    success: bool = Field(..., description="Whether parsing was successful")
    parsed_content: Optional[str] = Field(None, description="Parsed markdown content")
    parsed_file_path: Optional[str] = Field(None, description="Path to saved .md file")
    error: Optional[str] = Field(None, description="Error message if parsing failed")


class SchemaResult(ModelBase):
    """Result from schema generation."""

    success: bool = Field(..., description="Whether schema generation was successful")
    schema_data: Optional[Dict[str, Any]] = Field(
        None,
        alias="schema",
        description="Generated JSON schema",
    )
    schema_file_path: Optional[str] = Field(
        None, description="Path to saved schema.json file"
    )
    error: Optional[str] = Field(
        None, description="Error message if schema generation failed"
    )

    @property
    def schema(self) -> Optional[Dict[str, Any]]:
        return self.schema_data

    @schema.setter
    def schema(self, value: Optional[Dict[str, Any]]) -> None:
        self.schema_data = value


class ExtractionResult(ModelBase):
    """Result from data extraction."""

    success: bool = Field(..., description="Whether extraction was successful")
    extracted_data: Optional[Dict[str, Any]] = Field(
        None, description="Extracted structured data"
    )
    extracted_file_path: Optional[str] = Field(
        None, description="Path to saved extracted data JSON file"
    )
    error: Optional[str] = Field(
        None, description="Error message if extraction failed"
    )


# Workflow State Models


class WorkflowState(ModelBase):
    """Lightweight state tracker for API and workflow monitoring."""

    thread_id: str = Field(..., description="Unique thread identifier")
    status: str = Field(
        ...,
        description="Current status: started, parsing, schema_generation, awaiting_approval, extracting, completed, failed",
    )
    document_path: Optional[str] = Field(None, description="Input document path")
    template_path: Optional[str] = Field(None, description="Input template path")
    parsed_file_path: Optional[str] = Field(None, description="Output parsed file path")
    schema_file_path: Optional[str] = Field(None, description="Output schema file path")
    schema_data: Optional[Dict[str, Any]] = Field(
        None,
        alias="schema",
        description="Generated schema",
    )
    extracted_file_path: Optional[str] = Field(
        None, description="Output extracted data file path"
    )
    extracted_data: Optional[Dict[str, Any]] = Field(None, description="Extracted data")
    requires_approval: bool = Field(
        default=False, description="Whether workflow is waiting for approval"
    )
    error: Optional[str] = Field(None, description="Error message if any")
    created_at: Optional[str] = Field(None, description="Workflow start time")
    updated_at: Optional[str] = Field(None, description="Last update time")

    @property
    def schema(self) -> Optional[Dict[str, Any]]:
        return self.schema_data

    @schema.setter
    def schema(self, value: Optional[Dict[str, Any]]) -> None:
        self.schema_data = value


# Schema Models


class FieldDefinition(ModelBase):
    """Definition of a field in the extraction schema."""

    name: str = Field(..., description="Field name")
    type: str = Field(
        ..., description="Field type: string, integer, float, boolean, date, array"
    )
    description: Optional[str] = Field(None, description="Field description")
    required: bool = Field(default=False, description="Whether field is required")
    example: Optional[str] = Field(None, description="Example value")


class ExtractionSchema(ModelBase):
    """Schema for data extraction."""

    schema_name: str = Field(..., description="Name of the schema")
    description: Optional[str] = Field(
        None, description="Description of what this schema extracts"
    )
    fields: List[FieldDefinition] = Field(..., description="List of fields to extract")
    version: str = Field(default="1.0", description="Schema version")


# Constants


class WorkflowStatus:
    """Constants for workflow status."""

    STARTED = "started"
    PARSING = "parsing"
    SCHEMA_GENERATION = "schema_generation"
    AWAITING_APPROVAL = "awaiting_approval"
    EXTRACTING = "extracting"
    COMPLETED = "completed"
    FAILED = "failed"
