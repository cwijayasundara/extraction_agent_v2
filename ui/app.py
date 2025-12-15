"""
3-Tab Streamlit UI for document extraction workflow.
Intuitive interface with separate tabs for documents, templates, and extraction.
"""

from __future__ import annotations

import json
import time
import requests
from pathlib import Path
from typing import Any, Dict, List, Optional
import sys

import pandas as pd
import streamlit as st

# Ensure project root is importable
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import ensure_directories, settings
from utils import ensure_directory_exists, read_json_file, read_text_file

# API endpoints (assuming local FastAPI)
API_BASE_URL = f"http://{settings.API_HOST}:{settings.API_PORT}"

UPLOAD_DOC_DIR = settings.UPLOADS_DIR
UPLOAD_TEMPLATE_DIR = settings.UPLOADS_DIR / "templates"
PARSED_DIR = settings.PARSED_DIR
SCHEMA_DIR = settings.SCHEMA_DIR
EXTRACTED_DIR = settings.EXTRACTED_DIR

# Field type options for schema editing
FIELD_TYPES = [
    "string",
    "integer",
    "float",
    "boolean",
    "date",
    "array",
    "object",
    "email",
    "url",
    "phone"
]


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def save_uploaded_file(upload, destination: Path) -> Path:
    """Save an uploaded file to the specified destination."""
    ensure_directory_exists(destination)
    file_path = destination / upload.name
    with open(file_path, "wb") as fh:
        fh.write(upload.getbuffer())
    return file_path


def list_files(directory: Path, extensions: List[str]) -> List[Path]:
    """List all files in a directory with specified extensions."""
    ensure_directory_exists(directory)
    results: List[Path] = []
    for ext in extensions:
        results.extend(sorted(directory.glob(f"*{ext}")))
    return results


def get_file_size_mb(file_path: Path) -> float:
    """Get file size in MB."""
    return file_path.stat().st_size / (1024 * 1024)


def call_parse_api(document_path: str) -> Dict[str, Any]:
    """Call the parse endpoint."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/parse",
            json={"document_path": document_path},
            timeout=120
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


def call_schema_generation_api(template_path: str) -> Dict[str, Any]:
    """Call the generate-schema endpoint."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/generate-schema",
            json={"template_path": template_path},
            timeout=60
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


def call_extract_api(parsed_content: str, schema: Dict[str, Any], extraction_prompt: Optional[str] = None) -> Dict[str, Any]:
    """Call the extract-data endpoint with optional custom prompt."""
    try:
        payload = {
            "parsed_content": parsed_content,
            "schema": schema
        }

        # Only add extraction_prompt if provided
        if extraction_prompt:
            payload["extraction_prompt"] = extraction_prompt

        response = requests.post(
            f"{API_BASE_URL}/extract-data",
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================================
# SESSION STATE MANAGEMENT
# ============================================================================

def initialize_session():
    """Initialize session state with default values."""
    defaults = {
        # Tab 1: Documents
        "selected_document": None,
        "parsed_content": None,
        "original_parsed_content": None,  # For diff tracking
        "parsed_content_edited": False,

        # Tab 2: Templates & Schemas
        "selected_template": None,
        "schema_data": None,
        "template_preview_df": None,

        # Tab 3: Extraction
        "selected_parsed_file": None,
        "selected_schema_file": None,
        "extracted_data": None,

        # UI state
        "status_message": "",
        "error_message": None,
    }

    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


# ============================================================================
# SIMPLE TABLE CSS
# ============================================================================

def add_table_css():
    """Add simple CSS for markdown table rendering."""
    st.markdown("""
    <style>
    table {
        border-collapse: collapse;
        width: 100%;
        margin: 15px 0;
    }

    table th, table td {
        border: 1px solid #ddd;
        padding: 8px;
        text-align: left;
    }

    table th {
        background-color: #f5f5f5;
        font-weight: 600;
    }

    table tr:nth-child(even) {
        background-color: #f9f9f9;
    }
    </style>
    """, unsafe_allow_html=True)


# ============================================================================
# TAB 1: SOURCE DOCUMENT MANAGEMENT
# ============================================================================

def render_tab1_documents():
    """Render Tab 1: Source document upload, parsing, and editing."""
    st.header("📄 Source Document Management")

    # Section 1: Upload Document
    st.subheader("1. Upload Source Document")

    uploaded_doc = st.file_uploader(
        "Choose a document file",
        type=[ext.strip(".") for ext in settings.ALLOWED_DOCUMENT_TYPES],
        help="Upload PDF, DOC, DOCX, or image files (JPG, JPEG, PNG). Max 50 MB.",
        key="doc_uploader"
    )

    if uploaded_doc:
        file_path = save_uploaded_file(uploaded_doc, UPLOAD_DOC_DIR)
        st.success(f"✅ Uploaded: {uploaded_doc.name} ({uploaded_doc.size / 1024:.1f} KB)")
        st.session_state.selected_document = file_path

    # List previously uploaded documents
    st.markdown("---")
    st.caption("**Previously Uploaded Documents:**")

    doc_options = list_files(UPLOAD_DOC_DIR, settings.ALLOWED_DOCUMENT_TYPES)

    if doc_options:
        doc_df = pd.DataFrame([
            {
                "📄 File Name": f.name,
                "📊 Size (MB)": f"{get_file_size_mb(f):.2f}",
                "📅 Modified": time.ctime(f.stat().st_mtime)
            }
            for f in doc_options
        ])

        st.dataframe(doc_df, use_container_width=True, hide_index=True)

        selected_doc = st.selectbox(
            "Select a document to parse:",
            doc_options,
            format_func=lambda p: p.name,
            key="doc_selector"
        )
        st.session_state.selected_document = selected_doc
    else:
        st.info("No documents uploaded yet. Upload a document to get started!")

    # Section 2: Parse Document
    st.divider()
    st.subheader("2. Parse Document")

    if st.session_state.selected_document:
        st.write(f"**Selected:** `{st.session_state.selected_document.name}`")

        # Check if already parsed
        parsed_file_path = PARSED_DIR / f"{st.session_state.selected_document.stem}.md"
        already_parsed = parsed_file_path.exists()

        if already_parsed:
            st.info(f"✓ Parsed file already exists: `{parsed_file_path.name}`")

            col1, col2 = st.columns([1, 1])
            with col1:
                if st.button("📂 Load Existing", type="primary", use_container_width=True):
                    content = read_text_file(str(parsed_file_path))
                    if content:
                        st.session_state.parsed_content = content
                        st.session_state.original_parsed_content = content
                        st.session_state.parsed_content_edited = False
                        st.success("✅ Loaded existing parsed file!")
                        st.rerun()
                    else:
                        st.error("❌ Failed to load existing file")

            with col2:
                if st.button("🔄 Re-Parse", use_container_width=True):
                    with st.spinner("Re-parsing document with LlamaParse... This may take 30-60 seconds."):
                        result = call_parse_api(str(st.session_state.selected_document))

                        if result.get("success"):
                            parsed_path = Path(result.get("parsed_file_path"))
                            if parsed_path.exists():
                                content = read_text_file(str(parsed_path))
                                st.session_state.parsed_content = content
                                st.session_state.original_parsed_content = content
                                st.session_state.parsed_content_edited = False
                                st.success("✅ Document re-parsed successfully!")
                                st.rerun()
                        else:
                            st.error(f"❌ Parsing failed: {result.get('error')}")
        else:
            col1, col2 = st.columns([1, 3])
            with col1:
                if st.button("🔍 Parse Document", type="primary", use_container_width=True):
                    with st.spinner("Parsing document with LlamaParse... This may take 30-60 seconds."):
                        result = call_parse_api(str(st.session_state.selected_document))

                        if result.get("success"):
                            parsed_path = Path(result.get("parsed_file_path"))
                            if parsed_path.exists():
                                content = read_text_file(str(parsed_path))
                                st.session_state.parsed_content = content
                                st.session_state.original_parsed_content = content
                                st.session_state.parsed_content_edited = False
                                st.success("✅ Document parsed successfully!")
                                st.rerun()
                        else:
                            st.error(f"❌ Parsing failed: {result.get('error')}")
    else:
        st.info("Please select a document first.")

    # Section 3: Simple Editor
    if st.session_state.parsed_content:
        st.divider()
        st.subheader("3. View & Edit Parsed Content")

        # Add table CSS for markdown rendering
        add_table_css()

        # Simple side-by-side layout
        col_left, col_right = st.columns([1, 1])

        with col_left:
            st.markdown("**📖 Preview**")
            st.markdown(st.session_state.parsed_content, unsafe_allow_html=True)

        with col_right:
            st.markdown("**✏️ Edit**")
            edited_content = st.text_area(
                "Edit markdown content",
                value=st.session_state.parsed_content,
                height=400,
                key="parsed_content_editor",
                label_visibility="collapsed"
            )

            if edited_content != st.session_state.parsed_content:
                st.session_state.parsed_content = edited_content

        # Simple action buttons
        st.markdown("---")
        col1, col2 = st.columns(2)

        with col1:
            if st.button("💾 Save Changes", type="primary", use_container_width=True):
                if st.session_state.selected_document:
                    parsed_file_path = PARSED_DIR / f"{st.session_state.selected_document.stem}.md"
                    with open(parsed_file_path, "w", encoding="utf-8") as f:
                        f.write(st.session_state.parsed_content)
                    st.session_state.original_parsed_content = st.session_state.parsed_content
                    st.success("✅ Saved!")
                    time.sleep(0.5)
                    st.rerun()

        with col2:
            st.download_button(
                "📥 Download as .md",
                data=st.session_state.parsed_content,
                file_name=f"{st.session_state.selected_document.stem}.md",
                mime="text/markdown",
                use_container_width=True
            )


# ============================================================================
# TAB 2: TEMPLATE & SCHEMA MANAGEMENT
# ============================================================================

def render_schema_editor(schema: Dict[str, Any]) -> Dict[str, Any]:
    """Render interactive schema editor."""

    # Schema metadata
    schema_name = st.text_input("Schema Name", value=schema.get("schema_name", "Untitled Schema"))
    schema_desc = st.text_area("Description", value=schema.get("description", ""), height=60)

    st.markdown("---")
    st.caption("💡 **Fields** - Uncheck fields you don't want to extract")

    # Store edited fields
    edited_fields = []
    fields = schema.get("fields", [])

    for i, field in enumerate(fields):
        with st.expander(f"{'✅' if field.get('required', False) else '☐'} {field.get('name', 'Unnamed')}", expanded=False):
            col1, col2 = st.columns([3, 1])

            with col1:
                field_enabled = st.checkbox(
                    "Include this field",
                    value=True,
                    key=f"field_enabled_{i}"
                )

                if field_enabled:
                    field_name = st.text_input("Field Name", value=field.get("name", ""), key=f"field_name_{i}")
                    field_desc = st.text_area("Description", value=field.get("description", ""), height=60, key=f"field_desc_{i}")
                    field_example = st.text_input("Example", value=field.get("example", ""), key=f"field_example_{i}")

            with col2:
                if field_enabled:
                    field_type = st.selectbox(
                        "Type",
                        FIELD_TYPES,
                        index=FIELD_TYPES.index(field.get("type", "string")) if field.get("type") in FIELD_TYPES else 0,
                        key=f"field_type_{i}"
                    )

                    field_required = st.checkbox(
                        "Required",
                        value=field.get("required", False),
                        key=f"field_required_{i}"
                    )

            if field_enabled:
                edited_fields.append({
                    "name": field_name,
                    "type": field_type,
                    "description": field_desc,
                    "required": field_required,
                    "example": field_example
                })

    # Return edited schema
    return {
        "schema_name": schema_name,
        "description": schema_desc,
        "fields": edited_fields,
        "version": schema.get("version", "1.0")
    }


def render_tab2_templates():
    """Render Tab 2: Template upload, schema generation, and editing."""
    st.header("📋 Template & Schema Management")

    # Section 1: Upload Template
    st.subheader("1. Upload Template")

    uploaded_template = st.file_uploader(
        "Choose a template file",
        type=[ext.strip(".") for ext in settings.ALLOWED_TEMPLATE_TYPES],
        help="Upload CSV or Excel template files. Max 50 MB.",
        key="template_uploader"
    )

    if uploaded_template:
        file_path = save_uploaded_file(uploaded_template, UPLOAD_TEMPLATE_DIR)
        st.success(f"✅ Uploaded: {uploaded_template.name} ({uploaded_template.size / 1024:.1f} KB)")
        st.session_state.selected_template = file_path

    # List previously uploaded templates
    st.markdown("---")
    st.caption("**Previously Uploaded Templates:**")

    template_options = list_files(UPLOAD_TEMPLATE_DIR, settings.ALLOWED_TEMPLATE_TYPES)

    if template_options:
        template_df = pd.DataFrame([
            {
                "📋 File Name": f.name,
                "📊 Size (MB)": f"{get_file_size_mb(f):.2f}",
                "📅 Modified": time.ctime(f.stat().st_mtime)
            }
            for f in template_options
        ])

        st.dataframe(template_df, use_container_width=True, hide_index=True)

        selected_template = st.selectbox(
            "Select a template:",
            template_options,
            format_func=lambda p: p.name,
            key="template_selector"
        )
        st.session_state.selected_template = selected_template
    else:
        st.info("No templates uploaded yet. Upload a template to generate schema!")

    # Section 2: Generate Schema & Preview Template
    st.divider()
    st.subheader("2. Generate Schema from Template")

    if st.session_state.selected_template:
        st.write(f"**Selected:** `{st.session_state.selected_template.name}`")

        # Check if schema already exists
        schema_file_path = SCHEMA_DIR / f"{st.session_state.selected_template.stem}.json"
        schema_exists = schema_file_path.exists()

        if schema_exists:
            st.info(f"✓ Schema already exists: `{schema_file_path.name}`")

            col1, col2 = st.columns([1, 1])
            with col1:
                if st.button("📂 Load Existing Schema", type="primary", use_container_width=True):
                    schema_data = read_json_file(str(schema_file_path))
                    if schema_data:
                        st.session_state.schema_data = schema_data

                        # Load template preview
                        try:
                            if st.session_state.selected_template.suffix == ".csv":
                                st.session_state.template_preview_df = pd.read_csv(st.session_state.selected_template)
                            else:
                                st.session_state.template_preview_df = pd.read_excel(st.session_state.selected_template)
                        except:
                            pass

                        st.success("✅ Loaded existing schema!")
                        st.rerun()
                    else:
                        st.error("❌ Failed to load existing schema")

            with col2:
                if st.button("🔄 Re-Generate", use_container_width=True):
                    with st.spinner("Re-generating schema..."):
                        result = call_schema_generation_api(str(st.session_state.selected_template))

                        if result.get("success"):
                            schema_path = Path(result.get("schema_file_path"))
                            if schema_path.exists():
                                st.session_state.schema_data = read_json_file(str(schema_path))

                                # Load template preview
                                try:
                                    if st.session_state.selected_template.suffix == ".csv":
                                        st.session_state.template_preview_df = pd.read_csv(st.session_state.selected_template)
                                    else:
                                        st.session_state.template_preview_df = pd.read_excel(st.session_state.selected_template)
                                except:
                                    pass

                                st.success("✅ Schema re-generated successfully!")
                                st.rerun()
                        else:
                            st.error(f"❌ Schema generation failed: {result.get('error')}")
        else:
            col1, col2 = st.columns([1, 3])
            with col1:
                if st.button("⚙️ Generate Schema", type="primary", use_container_width=True):
                    with st.spinner("Analyzing template and generating schema..."):
                        result = call_schema_generation_api(str(st.session_state.selected_template))

                        if result.get("success"):
                            schema_path = Path(result.get("schema_file_path"))
                            if schema_path.exists():
                                st.session_state.schema_data = read_json_file(str(schema_path))

                                # Load template preview
                                try:
                                    if st.session_state.selected_template.suffix == ".csv":
                                        st.session_state.template_preview_df = pd.read_csv(st.session_state.selected_template)
                                    else:
                                        st.session_state.template_preview_df = pd.read_excel(st.session_state.selected_template)
                                except:
                                    pass

                                st.success("✅ Schema generated successfully!")
                                st.rerun()
                        else:
                            st.error(f"❌ Schema generation failed: {result.get('error')}")
    else:
        st.info("Please select a template first.")

    # Section 3: Template Preview & Schema View
    if st.session_state.schema_data:
        st.divider()
        st.subheader("3. Template Preview & Schema")

        col1, col2 = st.columns([1, 1])

        with col1:
            st.markdown("**📊 Template Preview** (first 5 rows)")
            if st.session_state.template_preview_df is not None:
                st.dataframe(
                    st.session_state.template_preview_df.head(5),
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("Template preview not available")

        with col2:
            st.markdown("**{ } JSON Schema View**")
            st.json(st.session_state.schema_data)

        # Section 4: Edit Schema
        st.divider()
        st.subheader("4. Edit Schema")

        tab1, tab2 = st.tabs(["📝 Interactive Editor", "{ } Raw JSON"])

        with tab1:
            edited_schema = render_schema_editor(st.session_state.schema_data)

            if st.button("💾 Save Schema", type="primary", use_container_width=True):
                schema_path = SCHEMA_DIR / f"{st.session_state.selected_template.stem}.json"
                with open(schema_path, "w", encoding="utf-8") as f:
                    json.dump(edited_schema, f, indent=2)
                st.session_state.schema_data = edited_schema
                st.success("✅ Schema saved successfully!")
                time.sleep(1)
                st.rerun()

        with tab2:
            json_editor = st.text_area(
                "Edit JSON directly:",
                value=json.dumps(st.session_state.schema_data, indent=2),
                height=400,
                key="json_editor"
            )

            if st.button("💾 Save JSON", type="primary", use_container_width=True):
                try:
                    edited_schema = json.loads(json_editor)
                    schema_path = SCHEMA_DIR / f"{st.session_state.selected_template.stem}.json"
                    with open(schema_path, "w", encoding="utf-8") as f:
                        json.dump(edited_schema, f, indent=2)
                    st.session_state.schema_data = edited_schema
                    st.success("✅ Schema saved successfully!")
                    time.sleep(1)
                    st.rerun()
                except json.JSONDecodeError as e:
                    st.error(f"❌ Invalid JSON: {e}")


# ============================================================================
# TAB 3: EXTRACTION & EXPORT
# ============================================================================

def render_extraction_table_view(data: Dict[str, Any]):
    """Render extracted data in table format."""
    if isinstance(data, dict):
        has_lists = any(isinstance(v, list) for v in data.values())

        if has_lists:
            for key, value in data.items():
                if isinstance(value, list) and value:
                    st.markdown(f"**{key.replace('_', ' ').title()}:**")
                    if isinstance(value[0], dict):
                        df = pd.DataFrame(value)
                        st.dataframe(df, use_container_width=True)
                    else:
                        st.write(value)
                    st.markdown("---")
                else:
                    st.write(f"**{key}:** {value}")
        else:
            # Convert all values to strings to avoid Arrow serialization errors with mixed types
            df = pd.DataFrame([{k: str(v) for k, v in data.items()}]).T
            df.columns = ["Value"]
            df.index.name = "Field"
            st.dataframe(df, use_container_width=True)

    elif isinstance(data, list):
        if data and isinstance(data[0], dict):
            df = pd.DataFrame(data)
            st.dataframe(df, use_container_width=True)
        else:
            st.write(data)


def render_tab3_extraction():
    """Render Tab 3: Extraction with file selection and export."""
    st.header("🎯 Extraction & Export")

    # Section 1: File Selection
    st.subheader("1. Select Files for Extraction")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**📄 Select Parsed Document**")
        parsed_files = list_files(PARSED_DIR, [".md"])

        if parsed_files:
            selected_parsed = st.selectbox(
                "Choose parsed document:",
                parsed_files,
                format_func=lambda p: p.name,
                key="parsed_file_selector"
            )
            st.session_state.selected_parsed_file = selected_parsed
            st.caption(f"✅ Selected: {selected_parsed.name}")
        else:
            st.warning("No parsed documents available. Go to Tab 1 to parse documents.")

    with col2:
        st.markdown("**📋 Select Schema**")
        schema_files = list_files(SCHEMA_DIR, [".json"])

        if schema_files:
            selected_schema = st.selectbox(
                "Choose schema:",
                schema_files,
                format_func=lambda p: p.name,
                key="schema_file_selector"
            )
            st.session_state.selected_schema_file = selected_schema
            st.caption(f"✅ Selected: {selected_schema.name}")
        else:
            st.warning("No schemas available. Go to Tab 2 to generate schemas.")

    # Section 2: Custom Extraction Prompt (Optional)
    st.divider()
    st.subheader("2. Customize Extraction Instructions (Optional)")

    # Define preset prompts
    PRESET_PROMPTS = {
        "Default (No customization)": "",
        "Invoice Processing": """- Extract all monetary amounts with exactly 2 decimal places
- Dates should be in YYYY-MM-DD format
- If a field is missing, use null (not empty string)
- Preserve line item order from top to bottom
- Tax rates should be expressed as percentages (e.g., 10.5 for 10.5%)""",
        "Form Data Extraction": """- Maintain exact field names as they appear in the form
- Preserve checkbox states as boolean values (true/false)
- Extract dates in the format they appear in the document
- For empty fields, use null
- Capture all signature information if present""",
        "Receipt & Expense": """- Extract all prices with 2 decimal places including currency symbol
- Preserve item descriptions exactly as shown
- Capture merchant information completely
- Extract date and time if available
- Identify tax amounts and subtotals separately""",
        "Contract & Legal": """- Preserve exact clause numbering and structure
- Extract all parties with their full legal names
- Capture all dates (effective date, expiration, etc.)
- Maintain monetary amounts with full precision
- Extract key terms and conditions verbatim""",
        "Medical & Healthcare": """- Extract patient information with high accuracy
- Preserve all medical codes (ICD, CPT, etc.) exactly
- Dates should include full timestamp if available
- Medications should include dosage and frequency
- Maintain strict HIPAA compliance - extract only necessary fields""",
    }

    with st.expander("🎨 Custom Extraction Instructions", expanded=False):
        st.markdown("""
        Provide specific instructions to guide the AI extraction process.
        These will be **appended** to the default extraction prompt.
        """)

        # Preset selection
        preset_choice = st.selectbox(
            "Choose a preset template:",
            list(PRESET_PROMPTS.keys()),
            index=0,
            help="Select a preset for common document types, or create your own custom prompt"
        )

        # Show custom text area
        preset_value = PRESET_PROMPTS[preset_choice]
        custom_prompt = st.text_area(
            "Extraction Instructions",
            value=preset_value,
            height=150,
            placeholder="""Example:
- Always preserve monetary amounts with 2 decimal places
- If a field is missing, mark as null (not empty string)
- Validate dates are in YYYY-MM-DD format
- For line items, maintain the original order""",
            help="Edit the preset or write your own custom instructions"
        )

        # Store in session state
        st.session_state.extraction_prompt = custom_prompt.strip() if custom_prompt.strip() else None

        if st.session_state.extraction_prompt:
            st.info(f"✅ Custom prompt active ({len(custom_prompt)} characters)")
        else:
            st.caption("💡 No custom instructions - using default extraction behavior")

    # Section 3: Extraction
    st.divider()
    st.subheader("3. Extract Data")

    can_extract = (
        st.session_state.selected_parsed_file is not None
        and st.session_state.selected_schema_file is not None
    )

    if can_extract:
        col1, col2 = st.columns([1, 3])

        with col1:
            if st.button("🎯 Start Extraction", type="primary", use_container_width=True):
                with st.spinner("Extracting data... This may take 10-30 seconds."):
                    # Load parsed content and schema
                    parsed_content = read_text_file(str(st.session_state.selected_parsed_file))
                    schema_data = read_json_file(str(st.session_state.selected_schema_file))

                    # Get custom extraction prompt from session state
                    extraction_prompt = st.session_state.get("extraction_prompt")

                    result = call_extract_api(parsed_content, schema_data, extraction_prompt)

                    if result.get("success"):
                        st.session_state.extracted_data = result.get("extracted_data")
                        st.success("✅ Extraction completed successfully!")
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error(f"❌ Extraction failed: {result.get('error')}")
    else:
        st.info("Please select both a parsed document and a schema to begin extraction.")

    # Section 4: Display Results
    if st.session_state.extracted_data:
        st.divider()
        st.subheader("4. Extraction Results")

        tab1, tab2, tab3 = st.tabs(["📊 Table View", "{ } JSON View", "📋 Summary"])

        with tab1:
            render_extraction_table_view(st.session_state.extracted_data)

        with tab2:
            st.json(st.session_state.extracted_data)

        with tab3:
            st.markdown("**Extraction Summary:**")
            if isinstance(st.session_state.extracted_data, dict):
                st.write(f"- Total fields extracted: {len(st.session_state.extracted_data)}")
                st.write(f"- Non-null fields: {sum(1 for v in st.session_state.extracted_data.values() if v is not None)}")

        # Section 4: Export
        st.divider()
        st.subheader("4. Export Results")

        col1, col2, col3 = st.columns(3)

        with col1:
            json_data = json.dumps(st.session_state.extracted_data, indent=2)
            st.download_button(
                "📥 Export as JSON",
                data=json_data,
                file_name=f"{st.session_state.selected_parsed_file.stem}_extracted.json",
                mime="application/json",
                use_container_width=True
            )

        with col2:
            # Convert to CSV
            if isinstance(st.session_state.extracted_data, dict):
                df = pd.json_normalize(st.session_state.extracted_data)
            elif isinstance(st.session_state.extracted_data, list):
                df = pd.DataFrame(st.session_state.extracted_data)
            else:
                df = pd.DataFrame([st.session_state.extracted_data])

            csv_data = df.to_csv(index=False)
            st.download_button(
                "📥 Export as CSV",
                data=csv_data,
                file_name=f"{st.session_state.selected_parsed_file.stem}_extracted.csv",
                mime="text/csv",
                use_container_width=True
            )

        with col3:
            # Export as Excel
            import io
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Extracted Data')
            excel_data = output.getvalue()

            st.download_button(
                "📥 Export as Excel",
                data=excel_data,
                file_name=f"{st.session_state.selected_parsed_file.stem}_extracted.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )


# ============================================================================
# MAIN APP
# ============================================================================

def main():
    """Main application entry point."""
    st.set_page_config(
        page_title="Document Extraction System",
        page_icon="📄",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Header
    st.title("📄 Document Extraction System")
    st.caption("AI-Powered Multi-Agent Document Processing")

    # Initialize
    ensure_directories()
    ensure_directory_exists(UPLOAD_DOC_DIR)
    ensure_directory_exists(UPLOAD_TEMPLATE_DIR)
    initialize_session()

    # Sidebar
    with st.sidebar:
        st.header("⚙️ System Settings")

        st.subheader("📁 Directories")
        st.caption(f"Uploads: `{UPLOAD_DOC_DIR.name}`")
        st.caption(f"Templates: `{UPLOAD_TEMPLATE_DIR.name}`")
        st.caption(f"Parsed: `{PARSED_DIR.name}`")
        st.caption(f"Schemas: `{SCHEMA_DIR.name}`")
        st.caption(f"Extracted: `{EXTRACTED_DIR.name}`")

        st.divider()

        st.subheader("🤖 Models")
        st.caption(f"LLM: `{settings.OPENAI_MODEL}`")
        st.caption(f"Parser: `{settings.LLAMA_PARSE_MODEL}`")

        st.divider()

        st.subheader("🌐 API Status")
        try:
            response = requests.get(f"{API_BASE_URL}/health", timeout=2)
            if response.status_code == 200:
                st.success("✅ API Connected")
            else:
                st.error("❌ API Error")
        except:
            st.error("❌ API Not Running")
            st.caption("Start the API with: `python api.py`")

        st.divider()

        # Quick stats
        st.subheader("📊 Quick Stats")
        st.metric("Documents", len(list_files(UPLOAD_DOC_DIR, settings.ALLOWED_DOCUMENT_TYPES)))
        st.metric("Templates", len(list_files(UPLOAD_TEMPLATE_DIR, settings.ALLOWED_TEMPLATE_TYPES)))
        st.metric("Parsed Files", len(list_files(PARSED_DIR, [".md"])))
        st.metric("Schemas", len(list_files(SCHEMA_DIR, [".json"])))

    # Main content: 3 Tabs
    tab1, tab2, tab3 = st.tabs([
        "📄 1. Documents",
        "📋 2. Templates & Schemas",
        "🎯 3. Extract & Export"
    ])

    with tab1:
        render_tab1_documents()

    with tab2:
        render_tab2_templates()

    with tab3:
        render_tab3_extraction()


if __name__ == "__main__":
    main()
