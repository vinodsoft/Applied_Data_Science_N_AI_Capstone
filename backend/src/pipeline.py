import json
import os
import numpy as np
import re
import time
import urllib.request
from uuid import NAMESPACE_URL, uuid5
from src.logger import getLogger
import pymupdf
from src.config import settings
from src.vectordb import (
    collection_exists,
    create_collection,
    delete_collection,
    delete_points_by_document_ids,
    get_db_client,
    save_points,
)
from src.chunker import get_chunks
from qdrant_client.models import PointStruct
from llm import LLMManager
from src.embedding_manager import embeddingManager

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


def collect_documents(sources: list[dict]):
    """Download and chunk the supplied knowledge sources."""
    
    report = { "processed_files": 0, "total_chunks": 0, "sources": [] }
    
    logger.info("Starting ingestion pipeline for %d sources", len(sources))

    for source in sources:
        if not isinstance(source, dict):
            raise ValueError(f"Knowledge source must be an object: {source!r}")

        source_name = (source.get("name") or "").strip()
        if not source_name or not source.get("document_id"):
            raise ValueError(f"Knowledge source is missing its name or document ID: {source!r}")

        doc_type = _document_type_folder(str(source.get("document_type", "Act")))
        logger.info("Processing source '%s' in category '%s'", source_name, doc_type)
        
        output_file = settings.PROCESSED_DIR / doc_type / f"{_slugify(source_name)}_processed.json"
        source_path = output_file
        
        all_chunks = None
        if output_file.exists():
            with open(output_file, "r", encoding="utf-8") as f:
                cached_chunks = json.load(f)

            if isinstance(cached_chunks, list) and all(
                isinstance(chunk, dict)
                and chunk.get("document_id") == source["document_id"]
                for chunk in cached_chunks
            ):
                logger.info(
                    "Processed file already exists for source '%s': %s. Reusing saved chunks.",
                    source_name,
                    output_file,
                )
                all_chunks = cached_chunks
            else:
                logger.warning(
                    "Processed chunks for source '%s' have a missing or mismatched "
                    "document_id; regenerating %s.",
                    source_name,
                    output_file,
                )

        if all_chunks is None:
            source_path = _download_source(source)
            if source_path is None or not source_path.exists():
                raise RuntimeError(f"Unable to download knowledge source '{source_name}'.")
            try:
                with pymupdf.open(str(source_path)):
                    pass
            except Exception as exc:
                logger.exception("Failed to open PDF for source '%s' at %s", source_name, source_path)
                raise RuntimeError(f"Unable to open knowledge source '{source_name}'.") from exc

            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            all_chunks = get_chunks(source, str(source_path), int(source.get("start_section_no")) , int(source.get("end_section_no")))
            
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(all_chunks, f, indent=2, ensure_ascii=False)
            
        logger.info("Completed source '%s': %d chunks written to %s", source_name, len(all_chunks), output_file)

        report["processed_files"] += 1
        report["total_chunks"] += len(all_chunks)
        report["sources"].append({
            "source_id": source.get("source_id"),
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

def create_embeddings(sources: list, progress_callback=None):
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
            
            chunk["embedding"] = embeddingManager.create_embedding(chunk.get("text"))
            
            logger.info("Finished encoding chunk %d/%d for source '%s' (chunk_id=%s)",index,total_chunks,data["name"],chunk_id)
            if progress_callback is not None:
                progress_callback({
                    "type": "progress",
                    "stage": "embedding",
                    "document_id": chunk.get("document_id"),
                    "message": (
                        f"Embedded chunk {index}/{total_chunks} for "
                        f"{data['name']} ({chunk_id})."
                    ),
                })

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

def save_vectors(sources: list, recreate_collection: bool = True):
    """Saves embeddings to the knowledge-base vector collection."""
    
    logger.info("Starting vectorization pipeline for %d sources", len(sources))
        
    if recreate_collection:
        if collection_exists(settings.DB_COLLECTION_NAME):
            delete_collection(settings.DB_COLLECTION_NAME)
        create_collection(settings.DB_COLLECTION_NAME, vector_size=1024)
    elif not collection_exists(settings.DB_COLLECTION_NAME):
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
        
        logger.info(
            "Saved vectors for source '%s' : %d chunks to collection '%s'",
            data["name"],
            len(chunks),
            settings.DB_COLLECTION_NAME,
        )
    logger.info("Finished vectorization pipeline. Total sources processed: %d", len(sources))
    return sources

def clear_knowledgebase_artifacts():
    """Remove generated knowledge-base JSON artifacts and its vector collection."""
    for directory, suffixes in (
        (settings.PROCESSED_DIR, ("_processed.json", "_embedding.json")),
        (settings.EMBEDDING_DIR, ("_embedding.json",)),
    ):
        for suffix in suffixes:
            for artifact in directory.rglob(f"*{suffix}"):
                artifact.unlink()

    if collection_exists(settings.DB_COLLECTION_NAME):
        delete_collection(settings.DB_COLLECTION_NAME)


def clear_knowledge_source_artifacts(sources: list[dict]):
    """Remove generated JSON artifacts for selected sources only."""
    for source in sources:
        stem = _slugify((source.get("name") or "").strip())
        processed_directory = (
            settings.PROCESSED_DIR
            / _document_type_folder(str(source.get("document_type", "Act")))
        )
        for directory in (processed_directory, settings.EMBEDDING_DIR):
            for suffix in ("_processed.json", "_embedding.json"):
                for artifact in directory.rglob(f"{stem}{suffix}"):
                    artifact.unlink()


def run_ingestion_pipeline(
    data_manager,
    progress_callback=None,
    selected_document_ids: list[str] | None = None,
):
    """Rebuild the knowledge base from source metadata stored in SQLite."""
    def report_progress(event: dict):
        if progress_callback is not None:
            progress_callback(event)

    all_sources = data_manager.get_knowledge_sources_for_ingestion()
    if selected_document_ids is None:
        sources = all_sources
        data_manager.reset_knowledge_source_ingestion()
        report_progress({
            "type": "progress",
            "stage": "metadata",
            "refresh_table": True,
            "message": "Knowledge-source statuses reset.",
        })
        report_progress({
            "type": "progress",
            "stage": "cleanup",
            "message": "Clearing existing knowledge-base artifacts and vectors.",
        })
        clear_knowledgebase_artifacts()
    else:
        selected_ids = set(selected_document_ids)
        if not selected_ids:
            raise ValueError("Select at least one knowledge source to sync.")

        available_ids = {source.get("document_id") for source in all_sources}
        unknown_ids = selected_ids - available_ids
        if unknown_ids:
            raise ValueError(
                f"Knowledge source not found: {', '.join(sorted(unknown_ids))}"
            )

        sources = [
            source for source in all_sources
            if source.get("document_id") in selected_ids
        ]
        report_progress({
            "type": "progress",
            "stage": "cleanup",
            "message": "Clearing selected knowledge-base artifacts and vectors.",
        })
        clear_knowledge_source_artifacts(sources)
        delete_points_by_document_ids(
            settings.DB_COLLECTION_NAME,
            list(selected_ids),
        )
        for source in sources:
            data_manager.update_knowledge_source_ingestion(
                source["source_id"],
                is_chunk_created=0,
                is_embedding_created=0,
                onboard_status="Inactive",
            )

    processed_count = 0
    failed_count = 0
    print(f"sources", sources)
    for source_index, source in enumerate(sources, start=1):
        source_id = source["source_id"]
        source_name = source.get("name") or source.get("document_id") or source_id
        data_manager.update_knowledge_source_ingestion(
            source_id,
            created_at=time.time(),
            onboard_status="Pending",
        )
        report_progress({
            "type": "progress",
            "stage": "metadata",
            "document_id": source.get("document_id"),
            "refresh_table": True,
            "message": f"Knowledge-source entry updated: {source_name} is Pending.",
        })
        report_progress({
            "type": "progress",
            "stage": "source",
            "document_id": source.get("document_id"),
            "message": f"Starting {source_name} ({source_index}/{len(sources)}).",
        })

        
        try:
            chunk_report = collect_documents([source])
            if not chunk_report["sources"]:
                raise RuntimeError(f"No chunks were created for '{source_name}'.")
            source_data = chunk_report["sources"][0]
            if source_data["chunks"] == 0:
                raise RuntimeError(f"No chunks were created for '{source_name}'.")

            data_manager.update_knowledge_source_ingestion(
                source_id,
                is_chunk_created=1,
            )
            report_progress({
                "type": "progress",
                "stage": "metadata",
                "document_id": source.get("document_id"),
                "refresh_table": True,
                "message": f"Knowledge-source entry updated: chunks created for {source_name}.",
            })
            report_progress({
                "type": "progress",
                "stage": "chunking",
                "document_id": source.get("document_id"),
                "message": f"Chunking complete for {source_name}: {source_data['chunks']} chunks.",
            })

            embedded_sources = create_embeddings(
                [source_data],
                progress_callback=report_progress,
            )
            source_data = embedded_sources[0]
            if not source_data.get("embedding_created"):
                raise RuntimeError(f"Embedding creation failed for '{source_name}'.")

            data_manager.update_knowledge_source_ingestion(
                source_id,
                is_embedding_created=1,
            )
            report_progress({
                "type": "progress",
                "stage": "metadata",
                "document_id": source.get("document_id"),
                "refresh_table": True,
                "message": f"Knowledge-source entry updated: embeddings created for {source_name}.",
            })
            report_progress({
                "type": "progress",
                "stage": "embedding",
                "document_id": source.get("document_id"),
                "message": f"Embedding complete for {source_name}.",
            })

            saved_sources = save_vectors([source_data], recreate_collection=False)
            source_data = saved_sources[0]
            if not source_data.get("vector_saved"):
                raise RuntimeError(f"Vectorization failed for '{source_name}'.")

            data_manager.update_knowledge_source_ingestion(
                source_id,
                onboard_status="Active",
            )
            report_progress({
                "type": "progress",
                "stage": "metadata",
                "document_id": source.get("document_id"),
                "refresh_table": True,
                "message": f"Knowledge-source entry updated: {source_name} is Active.",
            })
            processed_count += 1
            report_progress({
                "type": "progress",
                "stage": "vectorization",
                "document_id": source.get("document_id"),
                "message": f"Vectorization complete for {source_name}.",
            })
        except Exception as exc:
            data_manager.update_knowledge_source_ingestion(
                source_id,
                onboard_status="Inactive",
            )
            report_progress({
                "type": "progress",
                "stage": "metadata",
                "document_id": source.get("document_id"),
                "refresh_table": True,
                "message": f"Knowledge-source entry updated: {source_name} is Inactive.",
            })
            failed_count += 1
            logger.exception("Ingestion failed for knowledge source '%s'", source_name)
            report_progress({
                "type": "error",
                "stage": "ingestion",
                "document_id": source.get("document_id"),
                "message": f"Ingestion failed for {source_name}: {exc}",
            })

    return {
        "success": failed_count == 0,
        "processed_sources": processed_count,
        "failed_sources": failed_count,
        "total_sources": len(sources),
    }