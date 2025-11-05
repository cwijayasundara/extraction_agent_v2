"""
All tools for the StateGraph-based document extraction system.
Contains base tools for parsing, schema generation, and data extraction.
"""
import os
import json
import pandas as pd
from pathlib import Path
from typing import Dict, Any, List, Optional
from langchain.tools import BaseTool
from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from pydantic import Field, create_model, BaseModel

from parser import get_parse_client
from config import settings
from models import ParseResult, SchemaResult, ExtractionResult


# ============================================================================
# BASE TOOLS (For StateGraph workflow)
# ============================================================================


class ParseDocumentTool(BaseTool):
    """Tool for parsing documents and images using LlamaParse."""

    name: str = "parse_document_tool"
    description: str = "Parse a document or image file using LlamaParse. Input: file_path"

    def _run(self, file_path: str) -> Dict[str, Any]:
        """Execute document parsing."""
        try:
            if not os.path.exists(file_path):
                return ParseResult(success=False, error=f"File not found: {file_path}").model_dump()

            file_ext = Path(file_path).suffix.lower()
            if file_ext not in settings.ALLOWED_DOCUMENT_TYPES:
                return ParseResult(
                    success=False,
                    error=f"Unsupported file type: {file_ext}"
                ).model_dump()

            parser = get_parse_client()
            print(f"Parsing document: {file_path}")
            documents = parser.load_data(file_path)

            parsed_content = ""
            for doc in documents:
                parsed_content += doc.text + "\n\n"

            original_filename = Path(file_path).stem
            output_filename = f"{original_filename}.md"
            output_path = settings.PARSED_DIR / output_filename

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(parsed_content)

            print(f"Parsed content saved to: {output_path}")

            return ParseResult(
                success=True,
                parsed_content=parsed_content,
                parsed_file_path=str(output_path),
            ).model_dump()

        except Exception as e:
            error_msg = f"Error parsing document: {str(e)}"
            print(error_msg)
            return ParseResult(success=False, error=error_msg).model_dump()


class GenerateSchemaTool(BaseTool):
    """Tool for generating JSON schemas from template files."""

    name: str = "generate_schema_tool"
    description: str = "Generate a JSON schema from a template file (CSV or XLSX). Input: template_path"

    def _run(self, template_path: str) -> Dict[str, Any]:
        """Execute schema generation."""
        try:
            if not os.path.exists(template_path):
                return SchemaResult(success=False, error=f"File not found: {template_path}").model_dump()

            file_ext = Path(template_path).suffix.lower()
            if file_ext not in settings.ALLOWED_TEMPLATE_TYPES:
                return SchemaResult(
                    success=False,
                    error=f"Unsupported template type: {file_ext}"
                ).model_dump()

            print(f"Reading template file: {template_path}")
            if file_ext == ".csv":
                df = pd.read_csv(template_path)
            else:
                df = pd.read_excel(template_path)

            schema_fields = self._analyze_template(df)
            enhanced_schema = self._enhance_schema_with_llm(schema_fields, df)

            original_filename = Path(template_path).stem
            output_filename = f"{original_filename}.json"
            output_path = settings.SCHEMA_DIR / output_filename

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(enhanced_schema, f, indent=2)

            print(f"Schema saved to: {output_path}")

            return SchemaResult(
                success=True, schema=enhanced_schema, schema_file_path=str(output_path)
            ).model_dump()

        except Exception as e:
            error_msg = f"Error generating schema: {str(e)}"
            print(error_msg)
            return SchemaResult(success=False, error=error_msg).model_dump()

    def _analyze_template(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Analyze template to extract field definitions."""
        fields = []
        for column in df.columns:
            field_type = self._infer_field_type(column, df[column])
            example = str(df[column].iloc[0]) if len(df) > 0 else None
            required = self._is_required_field(column)

            field = {
                "name": column,
                "type": field_type,
                "description": f"Field for {column}",
                "required": required,
                "example": example,
            }
            fields.append(field)
        return fields

    def _infer_field_type(self, column_name: str, values: pd.Series) -> str:
        """Infer field type from column name and values."""
        column_lower = column_name.lower()

        if any(kw in column_lower for kw in ["date", "time", "created", "updated"]):
            return "date"
        elif any(kw in column_lower for kw in ["amount", "price", "total", "cost", "rate"]):
            return "float"
        elif any(kw in column_lower for kw in ["quantity", "count", "number", "qty", "id"]):
            return "integer"
        elif any(kw in column_lower for kw in ["is_", "has_", "active", "enabled"]):
            return "boolean"
        elif "list" in column_lower or "items" in column_lower:
            return "array"

        return "string"

    def _is_required_field(self, column_name: str) -> bool:
        """Determine if field should be required. All fields are required by default."""
        # Make all template headers mandatory
        return True

    def _enhance_schema_with_llm(self, fields: List[Dict[str, Any]], df: pd.DataFrame) -> Dict[str, Any]:
        """Use LLM to enhance schema with better descriptions."""
        try:
            print(f"Initializing LLM ({settings.OPENAI_MODEL}) for schema enhancement...")
            llm = init_chat_model(
                settings.OPENAI_MODEL,
                model_provider="openai",
                temperature=settings.OPENAI_TEMPERATURE
            )
            print("✓ LLM initialized successfully")

            prompt = ChatPromptTemplate.from_messages([
                ("system", "You are a data schema expert. Enhance field descriptions to be clear and professional."),
                ("human", "Template columns: {columns}\nSample data: {sample_data}\nCurrent fields: {fields}\n\nEnhance the descriptions.")
            ])

            chain = prompt | llm
            sample_data = df.iloc[0].to_dict() if len(df) > 0 else {}

            print("Calling LLM to enhance schema descriptions...")
            response = chain.invoke({
                "columns": list(df.columns),
                "sample_data": json.dumps(sample_data, default=str),
                "fields": json.dumps(fields, indent=2),
            })
            print("✓ LLM response received")

            content = response.content
            if "```json" in content:
                json_start = content.find("```json") + 7
                json_end = content.find("```", json_start)
                content = content[json_start:json_end].strip()

            try:
                enhanced_fields = json.loads(content)
                if isinstance(enhanced_fields, list):
                    fields = enhanced_fields
                elif isinstance(enhanced_fields, dict) and "fields" in enhanced_fields:
                    fields = enhanced_fields["fields"]
                print("✓ Schema enhanced successfully")
            except json.JSONDecodeError:
                print("Warning: Could not parse LLM response, using original fields")

        except Exception as e:
            print(f"Warning: Could not enhance schema with LLM: {str(e)}")
            import traceback
            traceback.print_exc()

        return {
            "schema_name": "ExtractedData",
            "description": "Schema for data extraction from documents",
            "version": "1.0",
            "fields": fields,
        }


class ExtractDataTool(BaseTool):
    """Tool for extracting structured data from parsed documents."""

    name: str = "extract_data_tool"
    description: str = "Extract structured data from parsed markdown content according to a JSON schema. Input: parsed_content, schema"

    def _run(self, parsed_content: str, schema: Dict[str, Any], extraction_prompt: Optional[str] = None) -> Dict[str, Any]:
        """Execute data extraction with optional custom prompt."""
        try:
            if not parsed_content:
                return ExtractionResult(success=False, error="Parsed content is empty").model_dump()

            if not schema or "fields" not in schema:
                return ExtractionResult(success=False, error="Invalid schema").model_dump()

            print(f"Extracting data according to schema: {schema.get('schema_name')}")

            pydantic_model = self._create_pydantic_model(schema)

            llm = init_chat_model(
                settings.OPENAI_MODEL,
                model_provider="openai",
                temperature=settings.OPENAI_TEMPERATURE
            )
            structured_llm = llm.with_structured_output(pydantic_model)

            # Build system prompt: default + custom (if provided)
            default_prompt = "You are a data extraction expert. Extract structured data according to the schema."
            if extraction_prompt:
                system_prompt = f"{default_prompt}\n\nAdditional Instructions:\n{extraction_prompt}"
            else:
                system_prompt = default_prompt

            prompt = ChatPromptTemplate.from_messages([
                ("system", system_prompt),
                ("human", "Document content:\n{content}\n\nSchema: {schema_description}\n\nFields:\n{fields_description}")
            ])

            fields_description = self._build_fields_description(schema["fields"])
            chain = prompt | structured_llm

            extracted_data = chain.invoke({
                "content": parsed_content,
                "schema_description": schema.get("description", "Data extraction schema"),
                "fields_description": fields_description,
            })

            extracted_dict = extracted_data.model_dump()

            schema_name = schema.get("schema_name", "extracted_data")
            output_filename = f"{schema_name}.json"
            output_path = settings.EXTRACTED_DIR / output_filename

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(extracted_dict, f, indent=2)

            print(f"Extracted data saved to: {output_path}")

            return ExtractionResult(
                success=True,
                extracted_data=extracted_dict,
                extracted_file_path=str(output_path),
            ).model_dump()

        except Exception as e:
            error_msg = f"Error extracting data: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            return ExtractionResult(success=False, error=error_msg).model_dump()

    def _create_pydantic_model(self, schema: Dict[str, Any]) -> type[BaseModel]:
        """Create a Pydantic model from JSON schema."""
        fields = schema["fields"]
        field_definitions = {}

        for field in fields:
            field_name = field["name"]
            field_type = field["type"]
            field_description = field.get("description", "")
            is_required = field.get("required", False)

            python_type = self._map_type(field_type)

            if is_required:
                field_definitions[field_name] = (python_type, Field(..., description=field_description))
            else:
                field_definitions[field_name] = (python_type | None, Field(None, description=field_description))

        model_name = schema.get("schema_name", "ExtractedData")
        return create_model(model_name, **field_definitions)

    def _map_type(self, schema_type: str) -> type:
        """Map schema type to Python type."""
        type_mapping = {
            "string": str,
            "integer": int,
            "float": float,
            "boolean": bool,
            "date": str,
            "array": List[str],
        }
        return type_mapping.get(schema_type.lower(), str)

    def _build_fields_description(self, fields: List[Dict[str, Any]]) -> str:
        """Build human-readable field descriptions."""
        descriptions = []
        for field in fields:
            name = field["name"]
            field_type = field["type"]
            description = field.get("description", "")
            required = field.get("required", False)
            example = field.get("example", "")

            field_desc = f"- {name} ({field_type})"
            if required:
                field_desc += " [REQUIRED]"
            if description:
                field_desc += f": {description}"
            if example:
                field_desc += f" (example: {example})"

            descriptions.append(field_desc)

        return "\n".join(descriptions)


# Create tool instances
parse_document_tool = ParseDocumentTool()
generate_schema_tool = GenerateSchemaTool()
extract_data_tool = ExtractDataTool()
