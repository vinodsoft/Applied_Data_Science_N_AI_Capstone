import json
import os
import numpy as np
import re
import urllib.request
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from src.logger import getLogger
import pymupdf
from src.config import SOURCE_CONFIG, settings
from src.vectordb import collection_exists, save_points, create_collection, delete_collection, get_db_client
from src.chunker import get_chunks
from qdrant_client.models import PointStruct
from llm import LLMManager

logger = getLogger(__name__, "ingestion.log")

llmManager = LLMManager()

class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)
        
def chunk_text(text: str, type:str, source_name: str, page_no: int, chunk_size=200, overlap=50) -> list:
    words = text.split()
    chunks = []
    start = 0
    chunk_id = 1

    while start < len(words):
        end = start + chunk_size
        chunk_text = " ".join(words[start:end])
        chunks.append({
            "chunk_id": f"{source_name.lower().replace(' ', '_')}_p{page_no}_c{chunk_id}",
            "source": source_name,
            "document_type": type,
            "page_no": page_no,
            "chunk_id": chunk_id,
            "text": chunk_text,
        })
        chunk_id += 1
        start += chunk_size - overlap
    return chunks

def _slugify(value: str):
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip())
    return cleaned.strip("_").lower() or "document"

def _document_type_folder(document_type: str):
    doc_type = (document_type or "Act").lower()
    if "const" in doc_type:
        return "constitution"
    if "judg" in doc_type:
        return "judgments"
    return "acts"


def _download_source(source: dict):
    name = (source.get("name") or "").strip()
    link = (source.get("link") or "").strip()
    if not name or not link:
        logger.warning("Skipping source missing name or link: %s", source)
        return None

    folder_name = _document_type_folder(str(source.get("document_type", "Act")))
    raw_dir = settings.RAW_DIR / folder_name
    raw_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{_slugify(name)}.pdf"
    target_path = raw_dir / filename
    logger.info("Downloading source '%s' to '%s'", name, target_path)
    if target_path.exists():
        logger.info("Source '%s' already exists at '%s', skipping download", name, target_path)
        return target_path
    try:
        request = urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=60) as response, open(target_path, "wb") as file_handle:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                file_handle.write(chunk)
    except Exception as exc:
        logger.exception("Failed to download source '%s' from %s", name, link)
        return None

    logger.info("Downloaded source '%s' successfully: %s", name, target_path)
    return target_path


def collect_documents():
    """Downloads and chunks legal sources declared in source.json."""
    
    report = { "processed_files": 0, "total_chunks": 0, "sources": [] }
    
    logger.info("Starting ingestion pipeline for %d sources", len(SOURCE_CONFIG or []))

    for source in SOURCE_CONFIG or []:
        if not isinstance(source, dict):
            logger.warning("Skipping non-dictionary source entry: %r", source)
            continue

        source_name = (source.get("name") or "").strip()
        if not source_name:
            logger.warning("Skipping source entry with missing name: %r", source)
            continue

        doc_type = _document_type_folder(str(source.get("document_type", "Act")))
        logger.info("Processing source '%s' in category '%s'", source_name, doc_type)
        
        output_file = settings.PROCESSED_DIR / doc_type / f"{_slugify(source_name)}_processed.json"
        source_path = output_file
        
        if output_file.exists():
            logger.info("Processed file already exists for source '%s': %s. Reusing saved chunks.", source_name, output_file)
            with open(output_file, "r", encoding="utf-8") as f:
                all_chunks = json.load(f)
        else:
            source_path = _download_source(source)
            if source_path is None or not source_path.exists():
                logger.warning("Skipping source '%s' because download failed or file is missing", source_name)
                continue
            try:
                doc = pymupdf.open(str(source_path))
            except Exception as exc:
                logger.exception("Failed to open PDF for source '%s' at %s", source_name, source_path)
                continue

            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            all_chunks = get_chunks(source, str(source_path), source.get("start_section_no"), source.get("end_section_no"))
            
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(all_chunks, f, indent=2, ensure_ascii=False)
            
        logger.info("Completed source '%s': %d chunks written to %s", source_name, len(all_chunks), output_file)

        report["processed_files"] += 1
        report["total_chunks"] += len(all_chunks)
        report["sources"].append({
            "name": source_name,
            "document_type": doc_type,
            "file": str(source_path),
            "chunk_file": str(output_file),
            "chunks": len(all_chunks),
            "source_link": source.get("link"),
            "embedding_created": False,
            "vector_saved": False,
        })

    logger.info("Ingestion pipeline finished. Total processed files: %d, total chunks: %d", report["processed_files"], report["total_chunks"])
    return report

def create_embeddings(sources: list):
    """Creates embeddings for all processed chunks."""
    
    logger.info("Received %d sources for embedding", len(sources))
    
    logger.info("Starting embedding")

    for data in sources:
        processed_file = data["chunk_file"]
        
        logger.info("Processing source '%s' for embedding", data["name"])
        
        with open(processed_file, "r", encoding="utf-8") as f:
            chunks = json.load(f)

        embedding_file = processed_file.replace("_processed.json", "_embedding.json")
        
        if os.path.exists(embedding_file):
            
            logger.info("Embedding file already exists for source '%s': %s. Reusing saved embeddings.", data["name"], embedding_file)
            
            with open(embedding_file, "r", encoding="utf-8") as f:
                chunks = json.load(f)
                
            data["embedding_file"] = str(embedding_file)
            data["embedding_created"] = True
            continue

        total_chunks = len(chunks)
        
        logger.info("Starting chunk embeddings for source '%s': %d chunks", data["name"], total_chunks)

        for index, chunk in enumerate(chunks, start=1):
            chunk_id = chunk.get("chunk_id", f"chunk_{index}")
            
            logger.info("Encoding chunk %d/%d for source '%s' (chunk_id=%s)", index, total_chunks, data["name"], chunk_id)
            
            chunk["embedding"] = llmManager.get_embedding(chunk.get("text"))
            
            logger.info("Finished encoding chunk %d/%d for source '%s' (chunk_id=%s)",index,total_chunks,data["name"],chunk_id)

        with open(embedding_file, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False, cls=NumpyEncoder)
            
        data["embedding_file"] = str(embedding_file)
        data["embedding_created"] = True
        
        logger.info("Created embeddings for source '%s': %d chunks written to %s",data["name"],len(chunks), embedding_file)
    
    logger.info("Embedding creation finished.")
    return sources

def create_points(chunks: list, source_name: str = ""):
    """Creates points for the vector database from embeddings."""
    
    logger.info("Starting point creation pipeline")

    points = []
    for i, chunk in enumerate(chunks):
        source = chunk.get("source_file") or source_name
        chunk_id = chunk.get("chunk_id", f"chunk_{i}")
        payload = {
            "chunk_id": chunk.get("chunk_id", None),
            "parent_chunk_id": chunk.get("parent_chunk_id", None),
            "chunk_type": chunk.get("chunk_type", None),
            "document_id": chunk.get("document_id", None),
            "document_name": chunk.get("document_name", None),
            "document_year": chunk.get("document_year", None),
            "document_type":chunk.get("document_type", None),
            "chapter_number": chunk.get("chapter_number", None),
            "chapter_title": chunk.get("chapter_title", None),
            "section_number": chunk.get("section_number", None),
            "section_title": chunk.get("section_title", None),            
            "page_start": chunk.get("page_start", None),
            "page_end": chunk.get("page_end", None),
            "text": chunk.get("text", None),
            "source_link": chunk.get("source_link", None),
        }
        
        points.append(PointStruct(
            id=uuid5(NAMESPACE_URL, f"{source}:{chunk_id}:{i}"),
            vector=chunk["embedding"],
            payload=payload
        ))

    logger.info("Point creation finished. Total points created: %d", len(points))
    return points

def save_vectors(sources: list):
    """Saves all embeddings to the vector database."""
    
    logger.info("Starting vectorization pipeline for %d sources", len(sources))
        
    if collection_exists(settings.DB_COLLECTION_NAME):
        delete_collection(settings.DB_COLLECTION_NAME)
    create_collection(settings.DB_COLLECTION_NAME, vector_size=1024) 
    
    for data in sources:
        embedding_file = data.get("embedding_file")
        
        if not embedding_file or not os.path.exists(embedding_file):
            logger.warning("Embedding file not found for source '%s'", data["name"])
            continue

        with open(embedding_file, "r", encoding="utf-8") as f:
            chunks = json.load(f)

        points = create_points(chunks, source_name=data["name"])
        
        save_points(collection_name=settings.DB_COLLECTION_NAME, points=points)
        data["vector_saved"] = True
        
        logger.info("Saved vectors for source '%s' : %d chunks", data["name"], len(chunks), "to collection '%s'", settings.DB_COLLECTION_NAME)

    logger.info("Finished vectorization pipeline. Total sources processed: %d", len(sources))
    return sources

def run_ingestion_pipeline():    
    report  = collect_documents()
    sources = create_embeddings(report['sources'])    
    sources = save_vectors(sources)
    return sources