import os
from pathlib import Path
import uuid
from docx import Document
import pymupdf
from PIL import Image
import pytesseract
import re
import json
from typing import Any
from uuid import NAMESPACE_URL, uuid5
from src.config import SOURCE_CONFIG, settings
from src.logger import getLogger
from qdrant_client.models import PointStruct
from src.vectordb import collection_exists, save_points, create_collection, delete_collection
from llm import LLMManager
from typing import Any, Callable, Optional
import warnings
from src.contract_chunker import chunk_contract_pdf

logger = getLogger(__name__, "user_doc_pipeline.log")

llmManager = LLMManager()

class ContractParsingError(Exception):
    """Raised when PDF extraction or LLM parsing fails."""

def _slug(value: Any) -> str:
    value = str(value or "").strip()
    value = re.sub(r"[^A-Za-z0-9._-]+", "-", value)
    return value.strip("-") or "UNNUMBERED"

def _normalize_text(text: str) -> str:
    """Normalize whitespace for approximate source-text validation."""
    text = text.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()
        
def extract_text_from_pdf(file_path: Path):
    """Extracts text page-by-page to preserve page-level citations."""
    pages = []
    doc = pymupdf.open(str(file_path))
    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if text:
            pages.append({"page_no": page_num, "text": text})
    return pages

def extract_page_content_from_pdf(file_path: Path, page_no: int):
    """Extracts text from page."""
    doc = pymupdf.open(str(file_path))
    page_index = page_no - 1
    if 0 <= page_index < doc.page_count:
        page = doc.load_page(page_index)
        text = page.get_text("text").strip()
        text = re.sub(
            r'Page\s+\d+\s+of\s+\d+',
            '',
            text,
            flags=re.IGNORECASE
        )

        return text.strip()
        
    return ""
    
def extract_text_from_docx(file_path: Path, paragraphs_per_page: int = 15):
    """Extracts text from Word files broken down into paragraph-based pages."""
    pages = []
    doc = Document(file_path)
    clean_paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    if not clean_paragraphs:
        return pages
    page_num = 1
    for i in range(0, len(clean_paragraphs), paragraphs_per_page):
        chunk = clean_paragraphs[i:i + paragraphs_per_page]
        text = "\n".join(chunk)
        pages.append({"page_no": page_num, "text": text})
        page_num += 1
    return pages

def extract_page_content_from_docx(file_path: Path, page_no: int, paragraphs_per_page: int = 15):
    """Extracts text from page."""
    doc = Document(file_path)
    clean_paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    if not clean_paragraphs:
        return ""
    start_idx = (page_no - 1) * paragraphs_per_page
    end_idx = start_idx + paragraphs_per_page
    chunk = clean_paragraphs[start_idx:end_idx]
    return "\n".join(chunk) if chunk else ""

def extract_text_from_image(file_path: Path):
    """Extracts text from JPEG/PNG using Optical Character Recognition (OCR)."""
    image = Image.open(file_path)
    text = pytesseract.image_to_string(image).strip()
    return [{"page_no": 1, "text": text}]

def parse_user_upload(file_path: Path):
    """
    Main extraction routing hub.
    Returns a list of dicts: [{"page_no": int, "text": str}]
    """
    print('parse_user_upload.....', file_path)
    ext = file_path.suffix.lower()
    
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in [".docx", ".doc"]:
        return extract_text_from_docx(file_path)
    elif ext in [".jpg", ".jpeg", ".png"]:
        return extract_text_from_image(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}")

def _build_source_text(pages: list[dict[str, str]]):
    """Build text with explicit page markers for the LLM."""
    parts = []
    for page in pages:
        parts.append(
            f"\n[PAGE_NUMBER: {page['page_no']}]\n"
            f"{page['text']}\n"
        )
    return "\n".join(parts)
    
def chunk_user_document(extracted_pages: list, filename: str, doc_id: str):
    """
    Chunks text and binds hard target citations to metadata.
    'doc_id' should be a unique identifier (like a database UUID or hash)
    to separate this user's document from others.
    """
    chunks = []
    chunk_size = 200
    overlap = 50

    for page_data in extracted_pages:
        page_no = page_data["page_no"]
        words = page_data["text"].split()
        
        start = 0
        chunk_id = 1
        while start < len(words):
            end = start + chunk_size
            chunk_text = " ".join(words[start:end])            
           
            chunks.append({
                "text": chunk_text,
                "metadata": {
                    "doc_id": doc_id,
                    "filename": filename,
                    "page_no": page_no,
                    "citation": f"{filename} (Pg. {page_no})",
                    "source_type": "user_upload"
                }
            })
            chunk_id += 1
            start += chunk_size - overlap
            logger.info("Created chunk %d for page %d", chunk_id, page_no)
    return chunks

def embed_user_document_chunks(chunks: list, document_id:str):
    """
    Placeholder function for embedding user document chunks.
    Each chunk should have the structure produced by `chunk_user_document`.
    """
    embeddings = []
    for chunk in chunks:
        # Replace the following line with actual embedding logic
        metadata = {}
        metadata = {k: chunk[k] for k in chunk.keys() - {"text"}}
        metadata['document_id'] = document_id
        embeddings.append({
            "document_id" : document_id,
            "text": chunk["text"],
            "metadata": metadata,
            "embedding": llmManager.get_embedding(chunk.get("text"))            
        })
        logger.info("Embedded chunk with metadata: %s", metadata)
    return embeddings

def create_user_document_dbpoints(embeddings: list):
    """
    Transforms chunked user document data into database-ready points.
    Each chunk should have the structure produced by `chunk_user_document`.
    """
    db_points = []
    for i, chunk in enumerate(embeddings):
        db_points.append(PointStruct(
            id=uuid5(NAMESPACE_URL, f"{chunk['metadata']['chunk_id']}:{chunk['metadata']['chunk_type']}:{chunk['metadata']['page_start']}:{chunk['metadata']['page_end']}:{i}"),
            vector=chunk["embedding"],
            payload={
                "text": chunk["text"],
                "metadata": chunk["metadata"]
            }
        ))
        logger.info("Created DB point for chunk with metadata: %s", chunk["metadata"])
    return db_points

def save_user_document_dbpoints(embeddings: list, collection_name: str):
    """
    Saves database-ready points to the specified collection using the provided Qdrant client.
    """
    logger.info("Starting vectorization pipeline")
    logger.info("Vectorization pipeline sources: %s", embeddings)
    if collection_exists(collection_name):
        delete_collection(collection_name)
    create_collection(collection_name, vector_size=1024)
    if not embeddings:
        return
    
    points = create_user_document_dbpoints(embeddings)
    save_points(collection_name=collection_name, points=points) 
    
    logger.info("Finished saving points to collection: %s", collection_name)
    return True

def delete_user_document_collection(collection_name: str):
    """
    Deletes the specified collection using the provided Qdrant client.
    """
    if collection_exists(collection_name):
        delete_collection(collection_name)
        logger.info("Deleted collection: %s", collection_name)
    else:
        logger.warning("Collection does not exist: %s", collection_name)
        
def create_collection_name(filename: str, doc_id: str):
    """Create a safe Qdrant collection name derived from the uploaded document."""
    stem = Path(filename).stem
    normalized = re.sub(r"[^a-zA-Z0-9]+", "_", stem).strip("_").lower()
    if not normalized:
        normalized = "document"
    return f"user_doc_{normalized}_{doc_id[:12]}"

def build_contract_parsing_prompt(
    pages: list[dict[str, str]],
    document_id: str,
):
    """
    Build a strict prompt for structure extraction.
    The LLM must preserve source wording and must not invent numbering.
    """
    source_text = _build_source_text(pages)
    return f"""
        You are an expert legal document structure extraction system.

        Your task is to extract the structure of the supplied contract
        and return a FLAT JSON representation.

        DOCUMENT ID:
        {document_id}

        DOCUMENT TEXT:
        {source_text}

        IMPORTANT EXTRACTION RULES:

        1. Return one JSON object with document metadata, parties and chunks.

        2. The chunks array MUST be flat.
        - Do not create nested children.
        - Do not create parent objects.
        - Every chunk must be an independent object.

        3. Identify the actual document structure:
        - Preamble
        - Articles
        - Numbered clauses
        - Subclauses, where they are independently meaningful
        - Standalone article provisions
        - Definitions
        - Schedules or appendices
        - Signature or execution blocks, where relevant.

        4. Do not create a separate article chunk when its content
        consists only of a heading and its clauses.
        Instead, store the article number and title as metadata
        on its corresponding clause chunks.

        5. For an article containing a standalone provision without
        numbered clauses, create one chunk of type "article_provision".

        6. Keep related list items together with their parent clause.
        For example, the list under Clause 1.1 must remain part
        of Clause 1.1. Do not split each lettered item into a
        separate chunk unless it is independently numbered as
        a substantive clause.

        7. Preserve the complete original wording.
        - Do not summarize.
        - Do not rewrite.
        - Do not correct spelling or grammar.
        - Do not omit paragraphs.
        - Do not invent clause numbers or titles.

        8. Handle page boundaries correctly.
        A clause or article may continue on another page.
        Keep its complete content in one chunk and record
        the correct page_start and page_end.

        9. For each chunk, return:
        - chunk_type
        - article_number
        - article_title
        - clause_number
        - clause_title
        - hierarchy_path
        - content
        - page_start
        - page_end

        10. If a field is unavailable, return null.
            Do not guess missing information.

        11. Assign sequential temporary chunk IDs:
            CH-001, CH-002, CH-003, etc.

        12. Do not create duplicate chunks for the same content.

        ALLOWED CHUNK TYPES:
        - preamble
        - clause
        - subclause
        - article_provision
        - definition
        - schedule
        - appendix
        - execution

        OUTPUT FORMAT:

        {{
        "document_id": "{document_id}",
        "document_type": null,
        "document_title": null,
        "parties": [],
        "chunks": [
            {{
            "chunk_id": "CH-001",
            "chunk_type": "clause",
            "article_number": "1",
            "article_title": "CONTRACT DOCUMENTS",
            "clause_number": "1.1",
            "clause_title": "Contract Documents",
            "hierarchy_path": "Article 1 > Clause 1.1",
            "content": "Complete original clause text...",
            "page_start": 1,
            "page_end": 1
            }}
        ]
        }}

        Return ONLY valid JSON.
        Do not use Markdown code fences.
        """

def _extract_json_object(response: str | dict[str, Any]) -> dict[str, Any]:
    """Parse an LLM response that may contain JSON fences or extra text."""
    if isinstance(response, dict):
        return response

    if not isinstance(response, str):
        raise ContractParsingError(
            f"LLM response must be str or dict, got {type(response).__name__}"
        )

    text = response.strip()

    # Remove common Markdown JSON fences.
    text = re.sub(r"^\s*```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)

    try:
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ContractParsingError("LLM JSON root must be an object.")
        return parsed
    except json.JSONDecodeError:
        # Recover the outermost JSON object if the model added surrounding text.
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ContractParsingError("LLM response does not contain a JSON object.")

        try:
            parsed = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            raise ContractParsingError(
                f"Could not parse LLM JSON response: {exc}"
            ) from exc

        if not isinstance(parsed, dict):
            raise ContractParsingError("LLM JSON root must be an object.")
        return parsed

def _normalize_chunk_tree(
    chunks: list[dict[str, Any]],
    document_id: str,
) -> list[dict[str, Any]]:
    """
    Normalize nested chunks, enforce unique IDs and parent IDs,
    and add consistent fields.
    """
    seen_ids: set[str] = set()

    def visit(
        nodes: list[dict[str, Any]],
        parent_id: Optional[str],
        path: list[str],
    ) -> list[dict[str, Any]]:
        normalized_nodes = []

        for index, raw in enumerate(nodes, start=1):
            if not isinstance(raw, dict):
                warnings.warn("Ignoring a non-object chunk returned by the LLM.")
                continue

            chunk_type = str(raw.get("chunk_type") or "other").lower().strip()
            if chunk_type not in settings.ALLOWED_CHUNK_TYPES:
                chunk_type = "other"

            number = raw.get("number")
            title = raw.get("title")
            content = str(raw.get("content") or "").strip()

            supplied_id = str(raw.get("chunk_id") or "").strip()
            if supplied_id:
                chunk_id = _slug(supplied_id)
            else:
                label = number if number is not None else (title or index)
                parent_prefix = parent_id or "DOC"
                chunk_id = f"{parent_prefix}-{chunk_type.upper()}-{_slug(label)}"

            # Ensure uniqueness if the LLM accidentally repeats an ID.
            base_id = chunk_id
            suffix = 2
            while chunk_id in seen_ids:
                chunk_id = f"{base_id}-{suffix}"
                suffix += 1
            seen_ids.add(chunk_id)

            page_start = raw.get("page_start")
            page_end = raw.get("page_end")

            # Keep page values only when they are valid positive integers.
            page_start = (
                int(page_start)
                if isinstance(page_start, (int, float)) and int(page_start) > 0
                else None
            )
            page_end = (
                int(page_end)
                if isinstance(page_end, (int, float)) and int(page_end) > 0
                else None
            )

            if page_start and page_end and page_end < page_start:
                page_start, page_end = page_end, page_start

            current_path = path + [
                chunk_type if number is None else f"{chunk_type}:{number}"
            ]

            child_input = raw.get("children") or []
            if not isinstance(child_input, list):
                child_input = []

            normalized = {
                "chunk_id": chunk_id,
                "document_id": document_id,
                "parent_chunk_id": parent_id,
                "chunk_type": chunk_type,
                "number": number,
                "title": title,
                "content": content,
                "page_start": page_start,
                "page_end": page_end,
                "hierarchy_path": current_path,
                "children": [],
            }

            normalized["children"] = visit(
                child_input,
                chunk_id,
                current_path,
            )
            normalized_nodes.append(normalized)

        return normalized_nodes

    return visit(chunks, None, [])

def flatten_chunks(
    chunks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Flatten nested chunks for relational DB insertion or vector ingestion.
    The returned records do not contain the nested children field.
    """
    flattened: list[dict[str, Any]] = []

    def walk(nodes: list[dict[str, Any]]) -> None:
        for node in nodes:
            record = {
                key: value
                for key, value in node.items()
                if key != "children"
            }
            flattened.append(record)
            walk(node.get("children", []))

    walk(chunks)
    return flattened

def validate_parsed_contract(
    parsed: dict[str, Any],
    pages: list[dict[str, Any]],
    *,
    check_source_text: bool = True,
) -> dict[str, Any]:
    """
    Validate IDs, parent references, page ranges, and source-text presence.

    This is a quality-control check, not proof that extraction is complete.
    Parent and child content can overlap, so coverage is checked per chunk
    rather than by summing chunk lengths.
    """
    flat = flatten_chunks(parsed.get("chunks", []))
    ids = [item["chunk_id"] for item in flat]
    id_set = set(ids)

    errors: list[str] = []
    warnings_list: list[str] = []

    if len(ids) != len(id_set):
        errors.append("Duplicate chunk IDs detected.")

    page_count = len(pages)

    for item in flat:
        parent_id = item.get("parent_chunk_id")
        if parent_id is not None and parent_id not in id_set:
            errors.append(
                f"{item['chunk_id']}: parent_chunk_id {parent_id!r} does not exist."
            )

        start = item.get("page_start")
        end = item.get("page_end")

        if start is not None and start > page_count:
            errors.append(f"{item['chunk_id']}: page_start exceeds page count.")
        if end is not None and end > page_count:
            errors.append(f"{item['chunk_id']}: page_end exceeds page count.")
        if start is not None and end is not None and end < start:
            errors.append(f"{item['chunk_id']}: page_end is before page_start.")

        if not item.get("content", "").strip():
            warnings_list.append(f"{item['chunk_id']}: empty content.")

    if check_source_text:
        source = _normalize_text(
            "\n".join(page["text"] for page in pages)
        )
        for item in flat:
            content = _normalize_text(item.get("content", ""))
            if content and content not in source:
                warnings_list.append(
                    f"{item['chunk_id']}: content was not found as an exact "
                    "whitespace-normalized substring of extracted PDF text. "
                    "Check for OCR/layout changes or LLM alteration."
                )

    if not flat:
        errors.append("No chunks were returned.")

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings_list,
        "total_chunks": len(flat),
    }
    
# def parse_contract_pages(
#     pages: list[dict[str, str]],
#     document_id:str,
#     check_source_text: bool = True
# ):
#     if not pages:
#         raise ContractParsingError("No page text supplied.")
#     prompt = build_contract_parsing_prompt(pages, document_id)   
#     logger.info("Created prompt for chunking %s ", prompt)
#     try:
#         llm_response = llmManager.get_contract_document_chunk(prompt)
#         logger.info("Chunks result received by LLM", llm_response)
#     except Exception as exc:
#         raise ContractParsingError(f"LLM call failed: {exc}") from exc
#     parsed = _extract_json_object(llm_response)
#     logger.info("LLM responsed parsed for chunks")
#     raw_chunks = parsed.get("chunks")
#     if not isinstance(raw_chunks, list):
#         raise ContractParsingError("LLM JSON must contain a 'chunks' array.")

#     normalized_chunks = _normalize_chunk_tree(raw_chunks, document_id)

#     result = {
#         "document_id": document_id,
#         "document_type": parsed.get("document_type"),
#         "document_title": parsed.get("document_title"),
#         "parties": parsed.get("parties") or [],
#         "chunks": normalized_chunks,
#         "flat_chunks": flatten_chunks(normalized_chunks),
#         "parsing_notes": parsed.get("parsing_notes") or [],
#     }

#     result["validation"] = validate_parsed_contract(
#         result,
#         pages,
#         check_source_text=check_source_text,
#     )
#     print('parse_contract_pages....', result)
#     return result
          
def run_user_document_pipeline(file_path: str, collection_name: str, document_id:str): 
    try:
        result = chunk_contract_pdf(file_path, document_id)        
        print("Total pages:", result["total_pages"])
        print("Total chunks:", result["total_chunks"])

        for chunk in result["chunks"]:
            print(chunk["chunk_id"], chunk["hierarchy_path"], chunk["page_start"], chunk["page_end"])
        
        # Save JSON for inspection
        output_file = os.path.join(settings.UPLOAD_DIR, "contract_chunks.json")
        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(result, file, indent=4, ensure_ascii=False)
            
        # file_path = Path(file_path)
        # extracted_pages = parse_user_upload(file_path)
        # source_text = _build_source_text(extracted_pages)
        
        
        # if len(source_text) > settings.DEFAULT_MAX_INPUT_CHARS:
        #     raise ContractParsingError(
        #     f"Document text is {len(source_text):,} characters, exceeding "
        #     f"max_input_chars={settings.DEFAULT_MAX_INPUT_CHARS:,}. Do not truncate it. "
        #     "Use article-aware/page-aware batching for this contract."
        # )
            
        
        # chunks = parse_contract_pages(extracted_pages, document_id, True)
        # print('chunks', len(chunks))
        
        logger.info("Created chunk %s ", json.dumps(result["chunks"]))
        embeddings = embed_user_document_chunks(result["chunks"], document_id)
        logger.info("Chunk embedding done for uploaded contract")
        save_user_document_dbpoints(embeddings, collection_name)
        logger.info("vectorization done for uploaded contract")        
        return True
    except ContractParsingError as e:
        print(f"Contract parsing failed: {e}")
        return False
    except Exception as e:
        logger.error("Error running user document pipeline: %s", e)
        return False

def get_document_content(target_file_path:str, page_no:int):
    try:
        file_path = Path(target_file_path)
        ext = file_path.suffix.lower()
        page_text = ""
        if ext == ".pdf":
            page_text = extract_page_content_from_pdf(file_path, page_no)
        elif ext in [".docx", ".doc"]:
            page_text = extract_page_content_from_docx(file_path, page_no)
        elif ext in [".jpg", ".jpeg", ".png"]:
            data = extract_text_from_image(file_path)
            page_text = data['text']
        return page_text  
        
    except Exception as e:
        logger.error("Error running get document content by page : %s", e)
        return False