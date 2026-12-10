import json
import os
from pathlib import Path
from dotenv import load_dotenv
# from sentence_transformers import SentenceTransformer

load_dotenv()

SOURCE_CONFIG_PATH = Path(__file__).resolve().with_name("source.json")
with SOURCE_CONFIG_PATH.open("r", encoding="utf-8") as f:
    SOURCE_CONFIG = json.load(f)

class Settings:
    
    API_VERSION = f"/api/v{os.getenv('APP_VERSION', '1')}"
    PORT: int = int(os.getenv("PORT", 8000))
    HOST: str = os.getenv("HOST", "localhost")
    ENV_MODE: str = os.getenv("ENV_MODE", "development")
    BASE_URL: str = os.getenv("BASE_URL", f"http://localhost:8000{API_VERSION}")
    OLLAMA_BASE_URL: str =  os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    OLLAMA_API_KEY : str = os.getenv("OLLAMA_API_KEY", "ollama")
    OLLAMA_DEFAULT_MODEL = os.getenv("OLLAMA_DEFAULT_MODEL")
    OLLAMA_EMBEDDING_MODEL = os.getenv("OLLAMA_EMBEDDING_MODEL", "bge-m3:latest")
    GROQ_BASE_URL = os.getenv("GROQ_BASE_URL")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_DEFAULT_MODEL = os.getenv("GROQ_DEFAULT_MODEL")
    GROQ_EMBEDDING_MODEL = os.getenv("GROQ_EMBEDDING_MODEL", "openai/bge-20b")

    MAX_CONVERSATION_HISTORY = os.getenv("MAX_CONVERSATION_HISTORY", 6)
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "hybrid") 
    # Directory Mapping
    BASE_DIR = Path(__file__).resolve().parent.parent
    LOG_DIR = BASE_DIR / "logs"
    RAW_DIR: Path = BASE_DIR / "data" / "raw"
    PROCESSED_DIR: Path = BASE_DIR / "data" / "processed"
    VECTOR_DIR: Path = BASE_DIR / "data" / "vectordb"
    EMBEDDING_DIR: Path = BASE_DIR / "data" / "embedding"
    SQL_DIR: Path = BASE_DIR / "data" / "sqlitedb"
    UPLOAD_DIR: Path = BASE_DIR / "data" / "uploads"
    LOG_DIR: Path = LOG_DIR
    SOURCE_CONFIG: list = SOURCE_CONFIG
    DB_COLLECTION_NAME : str = os.getenv("DB_COLLECTION_NAME", "legal_knowledgebase")
    
    ALLOWED_CHUNK_TYPES:set = { "document", "preamble", "recital", "part", "chapter",
        "article", "section", "clause", "subclause", "paragraph", "paragraph_segment",
        "definition", "schedule", "annexure", "appendix", "exhibit", "execution_block",
        "other",
    }
    DEFAULT_MAX_INPUT_CHARS = 60_000
    
settings = Settings()

# Auto-ensure directories exist on startup
for sub in ["acts", "judgments", "constitution"]:
    (settings.RAW_DIR / sub).mkdir(parents=True, exist_ok=True)
    (settings.PROCESSED_DIR / sub).mkdir(parents=True, exist_ok=True)
    (settings.EMBEDDING_DIR / sub).mkdir(parents=True, exist_ok=True)

settings.LOG_DIR.mkdir(parents=True, exist_ok=True)
settings.VECTOR_DIR.mkdir(parents=True, exist_ok=True)
settings.SQL_DIR.mkdir(parents=True, exist_ok=True)
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)