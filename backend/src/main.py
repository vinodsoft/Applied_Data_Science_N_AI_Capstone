import os
import sys
import threading
import time
import json
import asyncio
from pathlib import Path
from fastapi.staticfiles import StaticFiles
import uvicorn
from fastapi import FastAPI, BackgroundTasks, Header, Request, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

if __package__ in (None, ""):
    project_root = Path(__file__).resolve().parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

from src.config import settings
from src.pipeline import run_ingestion_pipeline
from src.db import DataManager
from src.user_doc_pipeline import run_user_document_pipeline, create_collection_name, parse_user_upload, get_document_content
from src.analyser import analyze_contract, LegalAnalyzer
from src.document_revisions import create_revised_document
from src.document_validator import validate_document
from src.logger import getLogger
from src.llm import LLMManager
from src.admin import AdminManager
from src.vectordb import getlist, scrolled_search

logger = getLogger(__name__, "main.log")

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data" / "raw"
UPLOAD_FOLDER = Path(__file__).resolve().parent.parent / "data" / "uploads"
print(f"Data folder: {DATA_FOLDER}, Upload folder: {UPLOAD_FOLDER}")
db_manager = DataManager(settings.SQL_DIR / "legal_ai_assistant.db")
admin_manager = AdminManager(db_manager)

# Initialize FastAPI App
app = FastAPI(
    title="Legal AI Assistant API", 
    version="1.0.0",
    description="Asynchronous backend parsing legal structures, acts, and contexts"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],            # Allows requests from these specific domains
    allow_credentials=True,         # Allows cookies/auth headers to be passed
    allow_methods=["*"],            # Allows all HTTP methods (GET, POST, PUT, DELETE, etc.)
    allow_headers=["*"],            # Allows all HTTP headers
)

ACTIVE_CANCEL_EVENTS: dict[str, threading.Event] = {}
KNOWLEDGEBASE_INGESTION_LOCK = threading.Lock()


def _run_knowledgebase_ingestion(
    progress_callback=None,
    selected_document_ids: list[str] | None = None,
):
    try:
        ingestion_db_manager = DataManager(
            settings.SQL_DIR / "legal_ai_assistant.db",
            initialize_schema=False,
        )
        try:
            return run_ingestion_pipeline(
                ingestion_db_manager,
                progress_callback,
                selected_document_ids,
            )
        finally:
            ingestion_db_manager.close()
    finally:
        KNOWLEDGEBASE_INGESTION_LOCK.release()

app.mount(f"{settings.API_VERSION}/files", StaticFiles(directory=DATA_FOLDER), name="files")
app.mount(f"{settings.API_VERSION}/mydocs", StaticFiles(directory=UPLOAD_FOLDER), name="mydocs")

# Base health route
@app.get("/")
def read_root():
    return {
        "status": "online", 
        "environment": settings.ENV_MODE,
        "message": "Welcome to the Legal AI Assistant Engine Gateway"
    }

@app.post(f"{settings.API_VERSION}/admin/login")
async def admin_login(request: Request):
    """Authenticate an administrator by username and password."""
    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    username = payload.get("username") if isinstance(payload, dict) else None
    password = payload.get("password") if isinstance(payload, dict) else None
    login = admin_manager.login(username, password)

    if not login:
        return {"success": False, "message": "Invalid username or password."}

    return {
        "success": True,
        "message": "Login successful.",
        "admin_id": login["admin_id"],
        "admin_name": login["admin_name"],
        "token": login["token"],
    }

@app.post(f"{settings.API_VERSION}/admin/logout")
async def admin_logout(request: Request):
    """Invalidate the admin login token supplied in the request header."""
    token = admin_manager.authenticate_request(request)
    if not token:
        return {"success": False, "message": "Unauthorized request"}

    if not admin_manager.logout(token):
        return {"success": False, "message": "Invalid or expired token."}

    return {"success": True, "message": "Logout successful."}

@app.get(f"{settings.API_VERSION}/admin/dashboard")
async def admin_dashboard(request: Request):
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    data = admin_manager.dashboard()
    return {"success": True, "message": "Dashboard data retrieved successfully", "data":data}


@app.post(f"{settings.API_VERSION}/admin/knowledgebase/ingest")
async def trigger_ingestion(request: Request, background_tasks: BackgroundTasks):
    """
    Triggers the system automation indexing pipeline asynchronously 
    so the API doesn't hang or timeout while processing heavy files.
    """
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    request_body = await request.body()
    if request_body:
        try:
            payload = json.loads(request_body)
        except json.JSONDecodeError:
            return JSONResponse(
                status_code=400,
                content={"success": False, "message": "Request body must be valid JSON."},
            )
    else:
        payload = {}

    if not isinstance(payload, dict):
        return JSONResponse(
            status_code=400,
            content={"success": False, "message": "Request body must be a JSON object."},
        )

    selected_document_ids = None
    if "document_ids" in payload:
        document_ids = payload["document_ids"]
        if (
            not isinstance(document_ids, list)
            or not document_ids
            or any(
                not isinstance(document_id, str) or not document_id.strip()
                for document_id in document_ids
            )
        ):
            return JSONResponse(
                status_code=400,
                content={"success": False, "message": "Select at least one valid document ID to sync."},
            )
        selected_document_ids = list(dict.fromkeys(document_ids))
        available_ids = {
            source["document_id"]
            for source in db_manager.get_knowledge_sources_for_ingestion()
        }
        unknown_ids = set(selected_document_ids) - available_ids
        if unknown_ids:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": f"Knowledge source not found: {', '.join(sorted(unknown_ids))}",
                },
            )

    if not KNOWLEDGEBASE_INGESTION_LOCK.acquire(blocking=False):
        return JSONResponse(
            status_code=409,
            content={"success": False, "message": "Knowledge-base ingestion is already running."},
        )

    if "text/event-stream" not in request.headers.get("accept", "").lower():
        background_tasks.add_task(
            _run_knowledgebase_ingestion,
            None,
            selected_document_ids,
        )
        return {"status": "accepted", "message": "Pipeline processing execution initialized in the background."}

    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()

    def progress_callback(event):
        loop.call_soon_threadsafe(queue.put_nowait, event)

    def run_pipeline():
        try:
            result = _run_knowledgebase_ingestion(
                progress_callback,
                selected_document_ids,
            )
        except Exception as exc:
            logger.exception("Knowledge-base ingestion failed")
            progress_callback({"type": "error", "message": f"Ingestion failed: {exc}"})
            progress_callback({
                "type": "complete",
                "success": False,
                "message": "Knowledge-base ingestion failed.",
            })
        else:
            progress_callback({
                "type": "complete",
                "success": result["success"],
                "message": (
                    "Knowledge-base ingestion completed."
                    if result["success"]
                    else "Knowledge-base ingestion completed with failures."
                ),
                "report": result,
            })

    async def event_stream():
        task = asyncio.create_task(asyncio.to_thread(run_pipeline))
        try:
            while True:
                if await request.is_disconnected():
                    return
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=0.5)
                except asyncio.TimeoutError:
                    if task.done():
                        await task
                        break
                    continue
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") == "complete":
                    break
            await task
        except Exception as exc:
            logger.exception("Failed while streaming knowledge-base ingestion")
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
            yield f"data: {json.dumps({'type': 'complete', 'success': False, 'message': 'Knowledge-base ingestion failed.'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post(f"{settings.API_VERSION}/admin/knowledgebase")
async def get_knowledge_source_metadata(request: Request):
    """Return paginated metadata for configured knowledge sources."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    page_number = payload.get("page_number", 1)
    limit = payload.get("limit", 20)
    if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
        return {"success": False, "message": "page_number must be an integer greater than or equal to 1."}
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        return {"success": False, "message": "limit must be an integer between 1 and 1000."}

    try:
        result = db_manager.get_knowledge_source_metadata(
            page_number=page_number,
            limit=limit,
        )
    except Exception as exc:
        logger.exception("Failed to retrieve knowledge-source metadata")
        return {
            "success": False,
            "message": "Failed to retrieve knowledge-source metadata",
            "error": str(exc),
        }

    total = result["total"]
    return {
        "success": True,
        "page_number": page_number,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
        "rows": result["rows"],
    }


@app.post(f"{settings.API_VERSION}/admin/knowledgebase/chunks")
async def get_knowledgebase_list(request: Request):
    """Return paginated chunks for one knowledge-base document."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    document_id = payload.get("document_id")
    if not isinstance(document_id, str) or not document_id.strip():
        return {"success": False, "message": "document_id is required."}

    document_id = document_id.strip()
    page_number = payload.get("page_number", 1)
    limit = payload.get("limit", 20)

    if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
        return {"success": False, "message": "page_number must be an integer greater than or equal to 1."}
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        return {"success": False, "message": "limit must be an integer between 1 and 1000."}

    try:
        result = getlist(
            collection_name=settings.DB_COLLECTION_NAME,
            document_id=document_id,
            page_number=page_number,
            limit=limit,
        )
    except Exception as exc:
        logger.exception("Failed to retrieve knowledge-base list")
        return {"success": False, "message": "Failed to retrieve knowledge-base list", "error": str(exc)}

    fields = (
        "chunk_id", "parent_chunk_id", "document_id", "document_name",
        "document_year", "document_type", "chapter_number", "chapter_title",
        "section_number", "section_title", "page_start", "page_end", "text",
    )
    rows = []
    for point in result["points"]:
        payload = point.payload or {}
        row = {field: payload.get(field) for field in fields}
        text = payload.get("text")
        if text is not None:
            text = str(text)
            row["text"] = text[:100] + "..." if len(text) > 100 else text
        rows.append(row)

    total = result["total"]
    return {
        "success": True,
        "page_number": page_number,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
        "rows": rows,
    }


@app.post(f"{settings.API_VERSION}/admin/usersessions")
async def get_user_sessions(request: Request):
    """Return paginated user-session rows."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    page_number = payload.get("page_number", 1)
    limit = payload.get("limit", 20)

    if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
        return {"success": False, "message": "page_number must be an integer greater than or equal to 1."}
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        return {"success": False, "message": "limit must be an integer between 1 and 100."}

    try:
        result = db_manager.get_user_sessions(page_number=page_number, limit=limit)
    except Exception as exc:
        logger.exception("Failed to retrieve user-session list")
        return {"success": False, "message": "Failed to retrieve user-session list", "error": str(exc)}

    total = result["total"]
    return {
        "success": True,
        "page_number": page_number,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
        "rows": result["rows"],
    }


@app.post(f"{settings.API_VERSION}/admin/contracts")
async def get_admin_contracts(request: Request):
    """Return paginated contract/document metadata for contract documents."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    page_number = payload.get("page_number", 1)
    limit = payload.get("limit", 20)

    if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
        return {"success": False, "message": "page_number must be an integer greater than or equal to 1."}
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        return {"success": False, "message": "limit must be an integer between 1 and 100."}

    try:
        result = db_manager.get_contracts(page_number=page_number, limit=limit)
    except Exception as exc:
        logger.exception("Failed to retrieve contract list")
        return {"success": False, "message": "Failed to retrieve contract list", "error": str(exc)}

    base_url = settings.BASE_URL.rstrip("/")
    rows = []
    for row in result["rows"]:
        file_size_bytes = row.pop("file_size_bytes")
        file_name = row.get("file_name")

        if file_size_bytes is None:
            file_size = None
        elif file_size_bytes >= 1024 * 1024:
            file_size = f"{file_size_bytes / (1024 * 1024):.2f} MB"
        else:
            file_size = f"{file_size_bytes / 1024:.2f} KB" if file_size_bytes >= 1024 else f"{file_size_bytes} B"

        row["file_size"] = file_size
        row["file_link"] = f"{base_url}/mydocs/{file_name}" if file_name else None 
        rows.append(row)

    total = result["total"]
    return {
        "success": True,
        "page_number": page_number,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
        "rows": rows,
    }


@app.post(f"{settings.API_VERSION}/admin/contracts/vectors")
async def get_admin_contract_vectors(request: Request):
    """Return paginated vector payloads for an uploaded contract document."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    document_id = payload.get("document_id")
    page_number = payload.get("page_number", 1)
    limit = payload.get("limit", 20)

    if not document_id:
        return {"success": False, "message": "document_id is required."}
    if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
        return {"success": False, "message": "page_number must be an integer greater than or equal to 1."}
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        return {"success": False, "message": "limit must be an integer between 1 and 100."}

    try:
        doc_record = db_manager.get_document(str(document_id))
    except Exception:
        doc_record = None

    if not doc_record:
        return {"success": False, "message": "Document not found"}

    collection_name = doc_record.get("collection_name")
    if not collection_name:
        return {"success": False, "message": "Document collection not found"}

    try:
        result = getlist(
            collection_name=collection_name,
            page_number=page_number,
            limit=limit,
        )
    except Exception as exc:
        logger.exception("Failed to retrieve contract vectors")
        return {"success": False, "message": "Failed to retrieve contract vectors", "error": str(exc)}

    fields = (
        "chunk_id", "document_id", "page_start", "page_end",
    )
    rows = []
    for point in result["points"]:
        point_payload = point.payload or {}
        metadata = point_payload.get("metadata") or {}

        row = {field: metadata.get(field, point_payload.get(field)) for field in fields}
        text = point_payload.get("text")
        if text is not None:
            text = str(text)
            row["text"] = text[:200] + "..." if len(text) > 200 else text
        else:
            row["text"] = None
        rows.append(row)

    total = result["total"]
    return {
        "success": True,
        "document_id": str(document_id),
        "collection_name": collection_name,
        "page_number": page_number,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
        "rows": rows,
    }


@app.post(f"{settings.API_VERSION}/admin/llm-provider/api-key")
async def update_llm_provider_api_key(request: Request):
    """Update the API key for an Ollama or Groq provider."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    provider_id = payload.get("id")
    provider_name = payload.get("name")
    api_key = payload.get("api_key")

    if isinstance(provider_id, bool) or (provider_id is not None and (not isinstance(provider_id, int) or provider_id < 1)):
        return {"success": False, "message": "id must be a positive integer when provided."}
    if provider_id is None:
        if not isinstance(provider_name, str) or not provider_name.strip():
            return {"success": False, "message": "id or name is required."}
        provider_name = provider_name.strip()
    if not isinstance(api_key, str):
        return {"success": False, "message": "api_key is required and must be a string."}

    try:
        provider = admin_manager.update_llm_provider_api_key(
            provider_id=provider_id,
            name=provider_name,
            api_key=api_key,
        )
    except Exception as exc:
        logger.exception("Failed to update LLM provider API key")
        return {"success": False, "message": "Failed to update LLM provider API key", "error": str(exc)}

    if provider is None:
        return {"success": False, "message": "LLM provider not found."}

    return {
        "success": True,
        "message": "LLM provider API key updated successfully.",
        "data": provider,
    }


@app.post(f"{settings.API_VERSION}/admin/llm-provider/activate")
async def activate_llm_provider(request: Request):
    """Activate exactly one LLM provider and deactivate all others."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    provider_id = payload.get("id")
    provider_name = payload.get("name")

    if isinstance(provider_id, bool) or (provider_id is not None and (not isinstance(provider_id, int) or provider_id < 1)):
        return {"success": False, "message": "id must be a positive integer when provided."}
    if provider_id is None:
        if not isinstance(provider_name, str) or not provider_name.strip():
            return {"success": False, "message": "id or name is required."}
        provider_name = provider_name.strip()

    try:
        provider = admin_manager.activate_llm_provider(
            provider_id=provider_id,
            name=provider_name,
        )
    except Exception as exc:
        logger.exception("Failed to activate LLM provider")
        return {"success": False, "message": "Failed to activate LLM provider", "error": str(exc)}

    if provider is None:
        return {"success": False, "message": "LLM provider not found."}

    return {
        "success": True,
        "message": f"LLM provider '{provider['name']}' activated successfully.",
        "data": provider,
    }


@app.post(f"{settings.API_VERSION}/admin/users/add")
async def add_admin_user(request: Request):
    """Create a new admin user."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    name = payload.get("name")
    username = payload.get("username")
    password = payload.get("password")

    if not isinstance(name, str) or not name.strip():
        return {"success": False, "message": "name is required and must be a non-empty string."}
    if not isinstance(username, str) or not username.strip():
        return {"success": False, "message": "username is required and must be a non-empty string."}
    if not isinstance(password, str) or not password:
        return {"success": False, "message": "password is required and must be a non-empty string."}

    name = name.strip()
    username = username.strip()

    try:
        admin_user = admin_manager.create_user(name, username, password)
    except Exception as exc:
        logger.exception("Failed to create admin user")
        return {"success": False, "message": "Failed to create admin user", "error": str(exc)}

    if admin_user is None:
        return {"success": False, "message": "Username already exists."}

    return {
        "success": True,
        "message": "Admin user created successfully.",
        "data": admin_user,
    }


@app.post(f"{settings.API_VERSION}/admin/users/update")
async def edit_admin_user(request: Request):
    """Edit an existing admin user by id."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    admin_id = payload.get("id")
    name = payload.get("name")
    username = payload.get("username")
    password = payload.get("password")

    if isinstance(admin_id, bool) or not isinstance(admin_id, int) or admin_id < 1:
        return {"success": False, "message": "id is required and must be a positive integer."}
    if not isinstance(name, str) or not name.strip():
        return {"success": False, "message": "name is required and must be a non-empty string."}
    if not isinstance(username, str) or not username.strip():
        return {"success": False, "message": "username is required and must be a non-empty string."}
    if password is not None and not isinstance(password, str):
        return {"success": False, "message": "password must be a string when provided."}

    name = name.strip()
    username = username.strip()

    try:
        result = admin_manager.update_user(admin_id, name, username, password)
    except Exception as exc:
        logger.exception("Failed to update admin user")
        return {"success": False, "message": "Failed to update admin user", "error": str(exc)}

    if result == "not_found":
        return {"success": False, "message": "Admin user not found."}
    if result == "password_required":
        return {"success": False, "message": "password is required because the existing password is empty."}
    if result == "username_exists":
        return {"success": False, "message": "Username already exists."}

    return {
        "success": True,
        "message": "Admin user updated successfully.",
        "data": result,
    }


@app.post(f"{settings.API_VERSION}/admin/users")
async def get_admin_users(request: Request):
    """Return paginated admin-user records without secrets."""
    if not admin_manager.authenticate_request(request):
        return {"success": False, "message": "Unauthorized request"}

    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    if not isinstance(payload, dict):
        return {"success": False, "message": "Request body must be a JSON object."}

    page_number = payload.get("page_number", 1)
    limit = payload.get("limit", 20)

    if isinstance(page_number, bool) or not isinstance(page_number, int) or page_number < 1:
        return {"success": False, "message": "page_number must be an integer greater than or equal to 1."}
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1000:
        return {"success": False, "message": "limit must be an integer between 1 and 100."}

    try:
        result = db_manager.get_admin_users(page_number=page_number, limit=limit)
    except Exception as exc:
        logger.exception("Failed to retrieve admin-user list")
        return {"success": False, "message": "Failed to retrieve admin-user list", "error": str(exc)}

    total = result["total"]
    return {
        "success": True,
        "page_number": page_number,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
        "rows": result["rows"],
    }


@app.get(f"{settings.API_VERSION}/doclist")
def get_file_list(
        request: Request,
        user_agent: str = Header(None)
    ):
    """Return uploaded document list to choose for analysing."""
    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    doc_list = db_manager.get_documents_by_session(session_id) 
    existing_docs = []
    if doc_list:
        for item in doc_list:
            if not os.path.exists(item.get("file_path")):
                logger.warning(f"Document file path does not exist for document_id: {item.get('document_id')}")
                continue
            else:
                logger.info(f"Document file path exists for document_id: {item.get('document_id')}")
                existing_docs.append({
                    "document_id": item.get("document_id"),
                    "session_id": item.get("session_id"),
                    "doc_name": item.get("collection_name"),    
                    "page_count" : item.get("pages_count"),
                    "original_name" : item.get("original_name"),
                    "file_name" : item.get("file_name"),
                })  
    
    return {
        "success": True,
        "session_id": session_id,
        "doc_list": existing_docs
    }


@app.get(f"{settings.API_VERSION}/doc-content/{{document_id}}")
def get_doc_content(
        request: Request,
        document_id:str,
        page: int = Query(1, ge=1),
        user_agent: str = Header(None),
    ):
    """Return the content for asked document by document ID."""
    doc_record = db_manager.get_document(document_id)
    if not doc_record:
        return {"success":False, "message": "Document not found"}
    print(doc_record);
    total_pages = doc_record['pages_count'] 
    filename = doc_record['collection_name']
    
    if page > total_pages:
        return {"success":False, "message": f"Invalid page number. This document only has {total_pages} pages."}
    
    page_text = get_document_content(doc_record['file_path'], page)
    
    return {"success":True, "document_id": document_id, "content": page_text, "message": "Content fetched successfully"}
    

@app.post(f"{settings.API_VERSION}/upload")
async def upload_document(
        request: Request,
        background_tasks: BackgroundTasks,
        document: UploadFile = File(...),
        user_agent: str = Header(None),
    ):
    """Uploads the new contract document and save metadata and chunks for it."""
    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    timestamp_prefix = str(int(time.time()))
    unique_filename = f"{timestamp_prefix}_{document.filename}"
    target_file_path = os.path.join(settings.UPLOAD_DIR, unique_filename)
    
    contents = await document.read()
    file_size = len(contents)
    with open(target_file_path, "wb") as buffer:
        buffer.write(contents)
    
    doc_meta = parse_user_upload(file_path=Path(target_file_path))
    if len(doc_meta) == 0:
        os.remove(target_file_path)
        return {"success": False, "error": "Uploaded document has no readable content"}

    doc_validation_result = validate_document(doc_meta=doc_meta)
    if not doc_validation_result.is_contract:
        os.remove(target_file_path)
        return {
            "success": False,
            "error": doc_validation_result.rejection_reason
        }

    document_id = db_manager.generate_document_id(document.filename)
    collection_name = create_collection_name(document.filename, document_id)
    page_count = len(doc_meta)
    db_manager.register_document(session_id, document_id, document.filename, file_size, target_file_path, unique_filename, collection_name, page_count)
    background_tasks.add_task(run_user_document_pipeline, target_file_path, collection_name, document_id)
    return {
        "success": True,
        "session_id": session_id,
        "document_id": document_id,
        "collection_name": collection_name,
        "filename": document.filename,
        "file_path": target_file_path
    }


@app.post(f"{settings.API_VERSION}/analyze")
async def get_my_docs(
    request: Request,
    user_agent: str = Header(None),
    stream: bool = Query(False, description="Enable Server-Sent Events output for browser clients."),
):
    """Analyze contract document against knowledgebase. Return citation in streamed response"""
    try:
        payload = await request.json()
    except Exception:
        payload = {}

    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    document_id = payload.get("document_id")
    if not document_id:
        return {"success": False, "message": "document_id is required in request body."}

    doc_record = db_manager.get_document(document_id)
    if not doc_record:
        return {"success": False, "message": "Document not found"}

    accept_header = request.headers.get("accept", "")
    ai_model = request.headers.get("ai-model", "")
    
    job_id = f"{session_id}_analyse_{document_id}"
    
    if old_event := ACTIVE_CANCEL_EVENTS.get(job_id):
        old_event.set()

    cancel_event = threading.Event()
    ACTIVE_CANCEL_EVENTS[job_id] = cancel_event
   
    if not stream and "text/event-stream" not in accept_header.lower():        
        # Run for those request that doesn't support SSE (like Postman or curl)        
        try :
            report = await asyncio.to_thread(
                analyze_contract,
                doc_record['collection_name'],
                doc_record['document_id'],
                doc_record['original_name'],
                None,
                ai_model,
                cancel_event=cancel_event
            )
            return {
                "success": True,
                "session_id": session_id,
                "document_id": document_id,
                "report": report,
                "message": "Analysis completed."
            }
        except Exception as err:
            logger.error(err)
            return {
                "success": False,
                "session_id": session_id,
                "document_id": document_id,
                "message": f"Analysis failed: {str(err)}"
            }
        finally:
            ACTIVE_CANCEL_EVENTS.pop(job_id, None)
    
    # Run for those request that support SSE (like browser clients)         
    report = []
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()

    def progress_callback(event):
        loop.call_soon_threadsafe(queue.put_nowait, event)

    def run_pipeline():        
        
        return analyze_contract(
            doc_record['collection_name'],
            doc_record['document_id'],
            doc_record['original_name'],
            progress_callback,
            ai_model,
            cancel_event=cancel_event
        )

    async def event_stream():
        task = asyncio.create_task(asyncio.to_thread(run_pipeline))

        try:
            while not task.done():    
                try:
                    if await request.is_disconnected():
                        cancel_event.set()
                        break
                    event = await asyncio.wait_for(queue.get(), timeout=0.5)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    continue
                
            if cancel_event.is_set():
                yield f"data: {json.dumps({'type': 'cancelled', 'message': 'Analysis stopped by user.'})}\n\n"
                return
            report_content = await task
            yield f"data: {json.dumps({'type': 'complete', 'report': report_content})}\n\n"
        except Exception as err:
            logger.error(err)
            yield f"data: {json.dumps({'type': 'error', 'message': str(err)})}\n\n" 
        finally:
            cancel_event.set()
            ACTIVE_CANCEL_EVENTS.pop(job_id, None)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post(f"{settings.API_VERSION}/apply_remidiation")
async def apply_recommended_remidiations(
    request: Request,
    user_agent: str = Header(None),
):
    """Apply recommended remediations to the document and return a report"""
    payload = await request.json()
    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    ai_model = request.headers.get("ai-model", "")
    document_id = payload.get("document_id")
    patches = payload.get("patches")
    if not document_id:
        return {"success": False, "message": "document_id is required in request body."}
    if not patches:
            return {"success": False, "message": "Patches are required in request body."}
    doc_record = db_manager.get_document(document_id)
    if not doc_record:
        return {"success": False, "message": "Document not found"}
    
    job_id = f"{session_id}_apply_remidiation_{document_id}"
        
    if old_event := ACTIVE_CANCEL_EVENTS.get(job_id):
        old_event.set()

    cancel_event = threading.Event()
    ACTIVE_CANCEL_EVENTS[job_id] = cancel_event    
    try:        
        remediation_results = await LegalAnalyzer().apply_remediation(patches, ai_model)
    except ValueError as err:
        return {"success": False, "message": str(err)}
    finally:
        ACTIVE_CANCEL_EVENTS.pop(job_id, None)
        
    successful = [item for item in remediation_results if item.get("success")]
    failed = [item for item in remediation_results if not item.get("success")]

    final_report = {
        "document_id": document_id,
        "remediations": remediation_results,
        "successful_count": len(successful),
        "failed_count": len(failed),
    }
    return {
        "success": len(failed) == 0,
        "message": "Remediation applied successfully" if len(failed) == 0 else "Some remediations failed",
        "data": final_report,
    }

@app.post(f"{settings.API_VERSION}/apply_download")
async def download_with_applied_remediations(
    request: Request,
    user_agent: str = Header(None),
):
    """Regenerate the contract document by applying suggestion provided by LLM"""
    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    document_id = payload.get("document_id")
    patches = payload.get("patches")
    
    if not document_id:
        return {"success": False, "message": "document_id is required in request body."}
    if not isinstance(patches, list) or not patches:
        return {"success": False, "message": "Patches must be a non-empty array."}

    doc_record = db_manager.get_document(document_id)
    if not doc_record:
        return {"success": False, "message": "Document not found"}

    job_id = f"{session_id}_apply_download_{document_id}"
            
    if old_event := ACTIVE_CANCEL_EVENTS.get(job_id):
        old_event.set()

    cancel_event = threading.Event()
    ACTIVE_CANCEL_EVENTS[job_id] = cancel_event    
        
    try:
        revised_path, details = await asyncio.to_thread(
            create_revised_document,
            doc_record["file_path"],
            patches,
            cancel_event=cancel_event
        )
    except (FileNotFoundError, ValueError) as err:
        return {"success": False, "message": str(err)}
    except Exception as err:
        logger.exception("Failed to create revised document")
        return {"success": False, "message": f"Failed to revise document: {err}"}
    finally:
        ACTIVE_CANCEL_EVENTS.pop(job_id, None)
    
    media_type = (
        "application/pdf"
        if revised_path.suffix.lower() == ".pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(
        path=revised_path,
        media_type=media_type,
        filename=revised_path.name,
        content_disposition_type="attachment",
        headers={
            "X-Replaced-Patch-Count": str(details["replaced_count"]),
            "X-Revised-Document-Type": revised_path.suffix.lower().lstrip("."),
        },
    )

@app.post(f"{settings.API_VERSION}/stop")
async def cancel_activity(
    request: Request,
    user_agent: str = Header(None),
):
    """Stops the analysing process of contract document in API /analyze"""
    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}

    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    document_id = payload.get("document_id")
    activity = payload.get("activity")
    if not document_id:
        return {"success": False, "message": "document_id is required in request body."}

    if not activity :
        return {"success": False, "message": "activity is required in request body."}
    
    job_id = f"{session_id}_{activity}_{document_id}"
    cancel_event = ACTIVE_CANCEL_EVENTS.get(job_id)

    if cancel_event:
        cancel_event.set()
        return {"success": True, "message": f"{activity} for document {document_id} has been cancelled."}
    else:
        return {"success": False, "message": f"No active {activity} found for document {document_id}."}   

    
@app.get(f"{settings.API_VERSION}/aimodels")
async def get_models(
    request: Request,
    user_agent: str = Header(None),
):
    """Returns the list of AI models that are available in current active LLM provider"""
    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    selected_model = db_manager.get_session_model(session_id)
    llm_manager = LLMManager()
    available_models = llm_manager.get_available_models() 
    if not available_models or len(available_models) == 0:
        return {
            "success": False,
            "available_models": {},
            "selected_model_id": '',
            "session_id": '',
            "message": "No available models found for the configured provider."
        }
    if selected_model and not any(selected_model == model["id"] for provider in available_models for model in provider["models"]):
        selected_model = ''
        db_manager.update_session_model(session_id, selected_model)           
    return {
        "success": True,
        "available_models": available_models, 
        "selected_model_id": selected_model,
        "session_id": session_id,
        "message": "Available models fetched successfully."
    }
    
@app.post(f"{settings.API_VERSION}/set_model")
async def set_model(
    request: Request,
    user_agent: str = Header(None),
):
    """Update/Set the current active AI model that is being used by current active LLM provider"""
    session_id = db_manager.get_or_create_session(request.headers.get("x-forwarded-for", request.client.host), user_agent)
    try:
        payload = await request.json()
    except Exception:
        return {"success": False, "message": "Request body must be valid JSON."}
    
    if not payload or "model_id" not in payload:
        return {"success": False, "message": "model_id is required in request body."}
    
    model_id = payload["model_id"]
    db_manager.update_session_model(session_id, model_id)
    
    return {
        "success": True,
        "session_id": session_id,
        "message": f"Model {model_id} has been set for the current session."
    }
    
# Entry block to start development server (Like app.listen(port))
if __name__ == "__main__":
    print(f"Starting Engine Server on http://{settings.HOST}:{settings.PORT}")
    uvicorn.run(
        "src.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
        workers=1,
        timeout_keep_alive=75
    )
