"""
Simple test script for the document extraction workflow.
Tests the StateGraph workflow implementation.
"""
import json
import os
import time
from pathlib import Path
from typing import Optional

from config import settings

# Enable lightweight stubs when RUN_REAL_WORKFLOW is not explicitly true
_run_real = os.getenv("RUN_REAL_WORKFLOW", "").lower() in {"1", "true", "yes"}
if not _run_real:
    os.environ.setdefault("LLAMA_PARSE_USE_STUB", "1")

import workflow_stategraph as _workflow_module
from utils import read_json_file


if not _run_real:
    class _StubParseTool:
        name = "parse_document_tool"

        def _run(self, file_path: str):
            parsed_content = f"[Stub] Parsed content for {Path(file_path).name}"
            output_path = settings.PARSED_DIR / f"{Path(file_path).stem}.md"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(parsed_content, encoding="utf-8")

            return {
                "success": True,
                "parsed_content": parsed_content,
                "parsed_file_path": str(output_path),
            }


    class _StubSchemaTool:
        name = "generate_schema_tool"

        def _run(self, template_path: str):
            schema = {
                "schema_name": "StubInvoiceSchema",
                "description": "Stub schema generated for offline testing",
                "version": "1.0",
                "fields": [
                    {"name": "invoice_number", "type": "string", "required": True},
                    {"name": "total_amount", "type": "float", "required": True},
                    {"name": "issue_date", "type": "date", "required": False},
                ],
            }

            output_path = settings.SCHEMA_DIR / f"{Path(template_path).stem}.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")

            return {
                "success": True,
                "schema": schema,
                "schema_file_path": str(output_path),
            }


    class _StubExtractTool:
        name = "extract_data_tool"

        def _run(self, parsed_content: str, schema: dict):
            data = {}
            for field in schema.get("fields", []):
                field_name = field.get("name", "field")
                data[field_name] = f"stub_value_for_{field_name}"

            schema_name = schema.get("schema_name", "StubExtractedData")
            output_path = settings.EXTRACTED_DIR / f"{schema_name}.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

            return {
                "success": True,
                "extracted_data": data,
                "extracted_file_path": str(output_path),
            }


    # Inject stubs into the workflow module to avoid external dependencies during tests
    _workflow_module.ParseDocumentTool = _StubParseTool
    _workflow_module.GenerateSchemaTool = _StubSchemaTool
    _workflow_module.ExtractDataTool = _StubExtractTool

    _STUB_STATE_CACHE: dict[str, dict] = {}

    _original_run = _workflow_module.run_extraction_workflow_stategraph
    _original_continue = _workflow_module.continue_workflow_after_approval_stategraph

    def _stubbed_run(document_path: str, template_path: str, thread_id: str, extraction_prompt: Optional[str]):
        result = _original_run(document_path, template_path, thread_id, extraction_prompt)
        if result.get("requires_approval"):
            _STUB_STATE_CACHE[thread_id] = {
                "document_path": document_path,
                "template_path": template_path,
                "extraction_prompt": extraction_prompt,
                "state": result,
            }
        return result

    def _stubbed_continue(thread_id: str, feedback: str):
        cached = _STUB_STATE_CACHE.get(thread_id)
        if not cached:
            return {
                "status": _workflow_module.WorkflowStatus.FAILED,
                "thread_id": thread_id,
                "error": "Workflow not found (stub environment)",
                "updated_at": _workflow_module.get_timestamp(),
            }

        state = cached["state"]
        schema = state.get("schema")
        if not schema and state.get("schema_file_path"):
            schema = read_json_file(state["schema_file_path"])

        parsed_content = state.get("parsed_content") or "[Stub] Parsed content unavailable"

        extract_tool = _StubExtractTool()
        extract_result = extract_tool._run(parsed_content, schema or {"fields": []})
        success = extract_result.get("success", False)

        result = {
            **state,
            "approval_feedback": feedback,
            "status": _workflow_module.WorkflowStatus.COMPLETED if success else _workflow_module.WorkflowStatus.FAILED,
            "requires_approval": False,
            "error": None if success else extract_result.get("error"),
            "extracted_data": extract_result.get("extracted_data"),
            "extracted_file_path": extract_result.get("extracted_file_path"),
            "current_step": "complete" if success else "error",
            "updated_at": _workflow_module.get_timestamp(),
            "output": (
                f"Extraction complete. File saved to {extract_result.get('extracted_file_path')}"
                if success
                else f"Extraction failed: {extract_result.get('error')}"
            ),
        }

        _STUB_STATE_CACHE.pop(thread_id, None)
        return result

    _workflow_module.run_extraction_workflow_stategraph = _stubbed_run
    _workflow_module.continue_workflow_after_approval_stategraph = _stubbed_continue


def test_extraction_workflow():
    """Test the complete extraction workflow with StateGraph pattern."""

    print("\n" + "="*80)
    print("DOCUMENT EXTRACTION WORKFLOW TEST (StateGraph Pattern)")
    print("="*80 + "\n")

    # Use sample documents from docs folder
    document_path = "docs/IMG_4693.JPEG"
    template_path = "docs/Invoice Template.xlsx"
    thread_id = "test_workflow_001"

    print(f"Document: {document_path}")
    print(f"Template: {template_path}")
    print(f"Thread ID: {thread_id}")

    try:
        # Step 1: Run workflow until human approval is needed
        print("\n" + "-"*80)
        print("STEP 1: Starting extraction workflow (StateGraph)")
        print("-"*80 + "\n")

        result = _workflow_module.run_extraction_workflow_stategraph(
            document_path, template_path, thread_id, None
        )

        # Check if workflow is waiting for approval
        if result.get("requires_approval"):
            print("\n" + "-"*80)
            print("STEP 2: Schema generated - Human approval required")
            print("-"*80 + "\n")

            print(f"Status: {result.get('status')}")
            print(f"Output: {result.get('output')}")

            # Try to extract schema file path from output
            output = result.get("output", "")
            if "schema/" in output:
                # Extract schema path
                import re
                schema_match = re.search(r'schema/[^\s]+\.json', output)
                if schema_match:
                    schema_path = schema_match.group(0)
                    print(f"\nSchema file: {schema_path}")

                    # Read and display schema
                    schema = read_json_file(schema_path)
                    if schema:
                        print(f"\nGenerated Schema:")
                        print(f"  Schema Name: {schema.get('schema_name')}")
                        print(f"  Number of Fields: {len(schema.get('fields', []))}")
                        print("\nFields:")
                        for field in schema.get('fields', []):
                            print(f"  - {field.get('name')} ({field.get('type')})")

            # Simulate human approval
            print("\n" + "-"*80)
            print("STEP 3: Simulating human approval (approve)")
            print("-"*80 + "\n")

            time.sleep(2)  # Simulate human review time

            # Continue workflow with approval
            final_result = _workflow_module.continue_workflow_after_approval_stategraph(
                thread_id, "approve"
            )

            # Display final results
            print("\n" + "-"*80)
            print("STEP 4: Extraction completed")
            print("-"*80 + "\n")

            if final_result.get("error"):
                print(f"❌ Extraction failed: {final_result.get('error')}")
            else:
                print("✅ Extraction successful!")
                print(f"\nStatus: {final_result.get('status')}")
                print(f"Output: {final_result.get('output')}")

                # Try to extract file paths from output
                output = final_result.get("output", "")
                if "extracted/" in output:
                    import re
                    extracted_match = re.search(r'extracted/[^\s]+\.json', output)
                    if extracted_match:
                        extracted_path = extracted_match.group(0)
                        print(f"\n Extracted file: {extracted_path}")

                        # Read and display extracted data
                        extracted_data = read_json_file(extracted_path)
                        if extracted_data:
                            print(f"\nExtracted Data:")
                            for key, value in extracted_data.items():
                                print(f"  - {key}: {value}")

        else:
            print(f"\n⚠️  Workflow did not reach approval stage")
            print(f"Status: {result.get('status')}")
            if result.get("error"):
                print(f"Error: {result.get('error')}")

        print("\n" + "="*80)
        print("TEST COMPLETED")
        print("="*80 + "\n")

    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # Ensure we're in the right directory
    import os
    import sys

    # Add project root to path
    project_root = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, project_root)

    # Run test
    test_extraction_workflow()
