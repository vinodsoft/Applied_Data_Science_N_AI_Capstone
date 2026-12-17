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
from src.embedding_manager import embeddingManager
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
            "embedding": embeddingManager.create_embedding(chunk.get("text"))            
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