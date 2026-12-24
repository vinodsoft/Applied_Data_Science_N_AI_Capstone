from contextlib import contextmanager
import datetime
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import threading
from typing import Dict, Any, List
from uuid import NAMESPACE_URL, uuid5
from src.config import SOURCE_CONFIG

class DataManager:
    def __init__(self, DB_PATH, initialize_schema: bool = True): 
        self._lock = threading.RLock()
        self.sql_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.sql_conn.row_factory = sqlite3.Row
        # self.cursor = self.sql_conn.cursor()
        with self._lock:
            self.sql_conn.execute("PRAGMA journal_mode=WAL;")
            self.sql_conn.execute("PRAGMA busy_timeout=5000;")
            
        if initialize_schema:
            self._init_sqlite_tables()

    @contextmanager
    def _cursor(self):
        """Thread-safe context manager providing an isolated cursor per operation."""
        with self._lock:
            cur = self.sql_conn.cursor()
            try:
                yield cur
            finally:
                cur.close()
                
    def close(self):
        with self._lock:
            self.sql_conn.close()
        
    def _init_sqlite_tables(self):
        """Creates the session and metadata schema if they do not exist."""
        with self._cursor() as cur:
            cur.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    session_id TEXT PRIMARY KEY,
                    ip_address TEXT,
                    browser_agent TEXT,
                    ai_model VARCHAR(255),
                    created_at REAL
                )
            ''')
        
            cur.execute('''
                CREATE TABLE IF NOT EXISTS doc_metadata (
                    document_id TEXT PRIMARY KEY,
                    session_id TEXT,
                    original_name TEXT,
                    file_name TEXT,
                    file_size_bytes INTEGER,
                    file_path TEXT,
                    collection_name TEXT,
                    pages_count INTEGER,
                    timestamp REAL,
                    FOREIGN KEY (session_id) REFERENCES user_sessions(session_id)
                )
            ''')
            cur.execute('''
                CREATE TABLE IF NOT EXISTS knowledge_source_metadata (
                    source_id TEXT PRIMARY KEY,
                    document_type TEXT,
                    document_id TEXT,
                    name TEXT,
                    year TEXT,
                    link TEXT,
                    start_page INTEGER,
                    end_page INTEGER DEFAULT NULL,
                    skip_pages TEXT,
                    start_section_no TEXT DEFAULT NULL,
                    end_section_no TEXT DEFAULT NULL,
                    created_at REAL,
                    is_chunk_created INTEGER NOT NULL DEFAULT 0,
                    is_embedding_created INTEGER NOT NULL DEFAULT 0,
                    onboard_status TEXT NOT NULL DEFAULT 'Inactive' CHECK (onboard_status IN ('Inactive', 'Pending', 'Active'))
                )
            ''')
            
            for source in SOURCE_CONFIG: 
                document_id = source.get("document_id")
                cur.execute(
                    "SELECT 1 FROM knowledge_source_metadata WHERE document_id = ? LIMIT 1",
                (document_id,),
                )
                if cur.fetchone() is None:
                    skip_pages = source.get("skip_pages")
                    if skip_pages is not None and not isinstance(skip_pages, str):
                        skip_pages = json.dumps(skip_pages)
                    cur.execute(
                        """
                        INSERT INTO knowledge_source_metadata (
                            source_id, document_type, document_id, name, year, link,
                            start_page, end_page, skip_pages, start_section_no,
                            end_section_no, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid5(NAMESPACE_URL, source["document_id"])),
                            source.get("document_type"),
                            source.get("document_id"),
                            source.get("name"),
                            source.get("year"),
                            source.get("link"),
                            source.get("start_page"),
                            source.get("end_page"),
                            skip_pages,
                            source.get("start_section_no"),
                            source.get("end_section_no"),
                            time.time(),
                        ),
                    )
            
            cur.execute('''
                CREATE TABLE IF NOT EXISTS admin_users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    name TEXT,
                    token TEXT DEFAULT NULL,
                    token_expire_at TEXT DEFAULT NULL,
                    created_at REAL NOT NULL
                )
            ''')

            cur.execute("PRAGMA table_info(admin_users)")
            existing_columns = {row["name"] for row in cur.fetchall()}
            for column, definition in (
                ("name", "TEXT"),
                ("token", "TEXT DEFAULT NULL"),
                ("token_expire_at", "TEXT DEFAULT NULL"),
            ):
                if column not in existing_columns:
                    cur.execute(
                        f"ALTER TABLE admin_users ADD COLUMN {column} {definition}"
                    )

            cur.execute(
                "SELECT id FROM admin_users WHERE username = ?",
                ("admin",)
            )
            if cur.fetchone() is None:
                password_hash = self.hash_password("Admin@123")
                cur.execute(
                    "INSERT INTO admin_users (username, password_hash, name, token, token_expire_at, created_at) VALUES (?, ?, ?, NULL, NULL, ?)",
                    ("admin", password_hash, "Admin", time.time())
                )
            else:
                cur.execute(
                    "UPDATE admin_users SET name = 'Admin' WHERE username = 'admin' AND (name IS NULL OR name = '')"
                )

            cur.execute('''
                CREATE TABLE IF NOT EXISTS llm_provider (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    base_url TEXT,
                    api_key TEXT,
                    default_model TEXT,
                    status INTEGER NOT NULL DEFAULT 0 CHECK (status IN (0, 1))
                )
            ''')

            ollama_provider = {
                "name": "ollama",
                "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
                "api_key": os.getenv("OLLAMA_API_KEY", "ollama"),
                "default_model": os.getenv("OLLAMA_DEFAULT_MODEL"),
                "status": 1,
            }
            groq_provider = {
                "name": "groq",
                "base_url": os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
                "api_key": os.getenv("GROQ_API_KEY"),
                "default_model": os.getenv("GROQ_DEFAULT_MODEL"),
                "status": 0,
            }

            for provider in (ollama_provider, groq_provider):
                cur.execute(
                    "SELECT id FROM llm_provider WHERE name = ?",
                    (provider["name"],),
                )
                if cur.fetchone() is None:
                    cur.execute(
                        """
                        INSERT INTO llm_provider (
                            name, base_url, api_key, default_model, status
                        ) VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            provider["name"],
                            provider["base_url"],
                            provider["api_key"],
                            provider["default_model"],
                            provider["status"],
                        ),
                    )

            cur.execute('''
                CREATE TABLE IF NOT EXISTS contract_chunks (
                    document_id TEXT NOT NULL,
                    chunk_id TEXT NOT NULL,
                    parent_chunk_id TEXT,
                    chunk_type TEXT NOT NULL,
                    number TEXT,
                    title TEXT,
                    content TEXT NOT NULL,
                    page_start INTEGER,
                    page_end INTEGER,
                    hierarchy_path TEXT,
                    PRIMARY KEY (document_id, chunk_id),
                    FOREIGN KEY (document_id, parent_chunk_id)
                        REFERENCES contract_chunks(document_id, chunk_id)
                )
            ''')
            
            self.sql_conn.commit()

    def get_active_llm_provider(self):
        """Return the provider marked active, or Ollama as a safe fallback."""
        with self._cursor() as cur:
            cur.execute(
                """
                SELECT id, name, base_url, api_key, default_model, status
                FROM llm_provider
                WHERE status = 1
                ORDER BY id ASC
                LIMIT 1
                """
            )
            row = cur.fetchone()
            if row is not None:
                return dict(row)

            cur.execute(
                """
                SELECT id, name, base_url, api_key, default_model, status
                FROM llm_provider
                WHERE name = 'ollama'
                LIMIT 1
                """
            )
            row = cur.fetchone()
            if row is not None:
                return dict(row)

        return {
            "id": None,
            "name": "ollama",
            "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            "api_key": os.getenv("OLLAMA_API_KEY", "ollama"),
            "default_model": os.getenv("OLLAMA_DEFAULT_MODEL"),
            "status": 1,
        }

    def get_llm_providers(self):
        """Return all configured LLM providers."""
        with self._cursor() as cur:
            cur.execute(
                """
                SELECT id, name, base_url, api_key, default_model, status
                FROM llm_provider
                ORDER BY id ASC
                """
            )
            return [dict(row) for row in cur.fetchall()]

    def update_llm_provider_api_key(self, provider_id: int = None, name: str = None, api_key: str = None):
        """Update a provider API key and return the provider record."""
        if provider_id is not None:
            lookup_sql = "SELECT id, name, base_url, api_key, default_model, status FROM llm_provider WHERE id = ?"
            lookup_value = provider_id
        elif name:
            lookup_sql = "SELECT id, name, base_url, api_key, default_model, status FROM llm_provider WHERE name = ? COLLATE NOCASE"
            lookup_value = name.strip()
        else:
            return None

        with self._cursor() as cur:
            cur.execute(lookup_sql, (lookup_value,))
            row = cur.fetchone()
            if row is None:
                return None

            cur.execute(
                "UPDATE llm_provider SET api_key = ? WHERE id = ?",
                (api_key, row["id"]),
            )
            self.sql_conn.commit()

            cur.execute(
                "SELECT id, name, base_url, api_key, default_model, status FROM llm_provider WHERE id = ?",
                (row["id"],),
            )
            return dict(cur.fetchone())

    def activate_llm_provider(self, provider_id: int = None, name: str = None):
        """Activate exactly one provider and deactivate every other provider."""
        if provider_id is not None:
            lookup_sql = "SELECT id, name, base_url, api_key, default_model, status FROM llm_provider WHERE id = ?"
            lookup_value = provider_id
        elif name:
            lookup_sql = "SELECT id, name, base_url, api_key, default_model, status FROM llm_provider WHERE name = ? COLLATE NOCASE"
            lookup_value = name.strip()
        else:
            return None

        with self._cursor() as cur:
            cur.execute(lookup_sql, (lookup_value,))
            row = cur.fetchone()
            if row is None:
                return None

            cur.execute("UPDATE llm_provider SET status = 0")
            cur.execute("UPDATE llm_provider SET status = 1 WHERE id = ?", (row["id"],))
            self.sql_conn.commit()

            cur.execute(
                "SELECT id, name, base_url, api_key, default_model, status FROM llm_provider WHERE id = ?",
                (row["id"],),
            )
            return dict(cur.fetchone())

    @staticmethod
    def hash_password(password: str) -> str:
        """Hashes a password using PBKDF2-SHA256 with a random salt."""
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600_000)
        return f"pbkdf2_sha256$600000${salt.hex()}${digest.hex()}"

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        """Verifies a password against a stored PBKDF2-SHA256 hash."""
        try:
            algorithm, iterations, salt_hex, digest_hex = password_hash.split("$", 3)
            if algorithm != "pbkdf2_sha256":
                return False
            digest = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                bytes.fromhex(salt_hex),
                int(iterations),
            )
            return hmac.compare_digest(digest.hex(), digest_hex)
        except (ValueError, TypeError):
            return False

    def authenticate_admin(self, username: str, password: str):
        """Authenticates an admin and returns a public user record on success.""" 
        with self._cursor() as cur:
            cur.execute(
                "SELECT id, username, password_hash, name, created_at FROM admin_users WHERE username = ?",
                (username,),
            )
            row = cur.fetchone()
        if row is None or not self.verify_password(password, row["password_hash"]):
            return None
        return {
            "id": row["id"],
            "username": row["username"],
            "name": row["name"] if row["name"] else "Admin",
            "created_at": row["created_at"],
        }

    def create_admin_login_token(self, admin_id: int):
        """Creates a one-hour login token and updates the admin record."""
        token = secrets.token_urlsafe(48)
        expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
        expires_at_text = expires_at.isoformat() 
        with self._cursor() as cur:
            cur.execute(
                "UPDATE admin_users SET token = ?, token_expire_at = ? WHERE id = ?",
                (token, expires_at_text, admin_id),
            )
            self.sql_conn.commit()
        return token, expires_at_text

    def logout_admin(self, token: str) -> bool:
        """Clears the login token and expiry for the matching admin."""
        if not token:
            return False 
        with self._cursor() as cur:
            cur.execute(
                "UPDATE admin_users SET token = NULL, token_expire_at = NULL WHERE token = ?",
                (token,),
            )
            self.sql_conn.commit()
            return cur.rowcount > 0

    def get_admin_by_token(self, token: str):
        """Return an active admin for a valid, unexpired login token."""
        if not token:
            return None 
        with self._cursor() as cur:
            cur.execute(
                """
                SELECT id, username, name
                FROM admin_users
                WHERE token = ? AND token_expire_at IS NOT NULL
                AND datetime(token_expire_at) > datetime('now')
                """,
                (token,),
            )
            row = cur.fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "username": row["username"],
            "name": row["name"],
        }

    def get_or_create_session(self, ip_address: str, user_agent: str):
        """Generates or retrieves a unique SHA-256 session hash based on client fingerprint."""
        
        raw_str = f"{ip_address}-{user_agent}"
        session_id = hashlib.sha256(raw_str.encode('utf-8')).hexdigest()
        with self._cursor() as cur:
            cur.execute(
                "INSERT OR IGNORE INTO user_sessions (session_id, ip_address, browser_agent, created_at) VALUES (?, ?, ?, ?)",
                (session_id, ip_address, user_agent, time.time())
            )
            self.sql_conn.commit()
        return session_id
    
    def get_session_model(self, session_id: str):
        """Retrieves the AI model associated with a session."""
        with self._cursor() as cur:
            cur.execute(
                "SELECT ai_model FROM user_sessions WHERE session_id = ?",
                (session_id,)
            )
            row = cur.fetchone()
        return row["ai_model"] if row is not None else None
    
    def update_session_model(self, session_id: str, ai_model: str):
        """Updates the AI model associated with a session."""
        with self._cursor() as cur:
            cur.execute(
                "UPDATE user_sessions SET ai_model = ? WHERE session_id = ?",
                (ai_model, session_id)
            )
            self.sql_conn.commit()
        
    def generate_document_id(self, filename: str):
        """Generates a unique document ID based on the filename and current timestamp."""
        return str(uuid5(NAMESPACE_URL, f"{filename}-{time.time()}"))
    
    def register_document(self, session_id: str, document_id:str, original_name: str, file_size: int, file_path: str, file_name: str, collection_name: str, pages_count:int):
        """Logs file metadata to SQLite and returns a tracking document_id."""       
        with self._cursor() as cur:
            cur.execute('''
                INSERT INTO doc_metadata (document_id, session_id, original_name, file_size_bytes, file_path, file_name, collection_name, pages_count, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (document_id, session_id, original_name, file_size, file_path, file_name, collection_name, pages_count, time.time()))
            self.sql_conn.commit()        
        return document_id

    def get_documents_by_session(self, session_id: str, collection_name: str = None): # -> List[Dict[str, Any]]
        """Retrieves all tracked document files for an isolated session, optionally filtered by collection name."""
        with self._cursor() as cur:
            if collection_name:
                cur.execute("SELECT * FROM doc_metadata WHERE session_id = ? AND collection_name = ?", (session_id, collection_name))
            else:
                cur.execute("SELECT * FROM doc_metadata WHERE session_id = ?", (session_id,))
            rows = cur.fetchall()
        return [dict(row) for row in rows] if rows is not None else []

    def get_document(self, document_id:str):
        """Retrieves document by document_id."""
        with self._cursor() as cur:
            cur.execute("SELECT * FROM doc_metadata WHERE document_id = ?", (document_id,))
            rows = cur.fetchone()
        return dict(rows) if rows is not None else None
    
    def get_user_session_count(self) : 
        """Retrieves count of visitors""" 
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total_sessions  FROM user_sessions")
            rows = cur.fetchone()
            dicr = dict(rows)
        
        return dicr.get('total_sessions') if dicr is not None else 0

    def get_user_sessions(self, page_number: int, limit: int):
        """Returns a paginated list of user sessions ordered by creation time."""
        offset = (page_number - 1) * limit 
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total_sessions FROM user_sessions")
            total = dict(cur.fetchone()).get("total_sessions", 0)
            cur.execute(
                """
                SELECT session_id, ip_address, browser_agent, ai_model,
                    strftime('%d-%m-%Y %H:%M:%S', created_at, 'unixepoch', 'localtime') AS created_at
                FROM user_sessions
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )
            rows = [dict(row) for row in cur.fetchall()]
        return {"total": total, "rows": rows} if rows is not None else {"total": 0, "rows": []}
    
    def get_user_upload_count(self) : 
        """Retrieves count of uploaded documents"""
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total_uploads  FROM doc_metadata")
            rows = cur.fetchone()
            dicr = dict(rows)
        return dicr.get('total_uploads') if dicr is not None else 0
    
    def get_admin_user_count(self) : 
        """Retrieves count of admin users""" 
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total_users  FROM admin_users")
            rows = cur.fetchone()
            dicr = dict(rows) 
        return dicr.get('total_users') if dicr is not None else 0;

    def get_contracts(self, page_number: int, limit: int):
        """Returns paginated document metadata without internal file paths."""
        offset = (page_number - 1) * limit 
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total_contracts FROM doc_metadata")
            total = dict(cur.fetchone()).get("total_contracts", 0)
            cur.execute(
                """
                SELECT document_id, session_id, original_name, file_size_bytes,
                    file_name, collection_name, pages_count,
                    strftime('%d-%m-%Y %H:%M:%S', timestamp, 'unixepoch', 'localtime') AS timestamp
                FROM doc_metadata
                ORDER BY timestamp DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )
            rows = [dict(row) for row in cur.fetchall()]
        return {"total": total, "rows": rows} if rows is not None else {"total": 0, "rows": 0}

    def get_knowledge_source_metadata(self, page_number: int, limit: int):
        """Returns a formatted, paginated list of configured knowledge sources."""
        offset = (page_number - 1) * limit 
        with self._cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total FROM knowledge_source_metadata"
            )
            total = cur.fetchone()["total"]
            cur.execute(
                """
                SELECT source_id, document_type, document_id, name, year, link,
                    start_page, end_page, skip_pages, start_section_no,
                    end_section_no,
                    strftime(
                        '%d-%m-%Y %H:%M:%S',
                        created_at,
                        'unixepoch',
                        'localtime'
                    ) AS created_at,
                    CASE WHEN is_chunk_created = 1 THEN 'Yes' ELSE 'No' END
                        AS is_chunk_created,
                    CASE WHEN is_embedding_created = 1 THEN 'Yes' ELSE 'No' END
                        AS is_embedding_created,
                    onboard_status
                FROM knowledge_source_metadata
                ORDER BY knowledge_source_metadata.created_at DESC, source_id
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )
            rows = [dict(row) for row in cur.fetchall()]
        return {"total": total, "rows": rows} if rows is not None else {"total" : 0, "rows" : []}

    def get_knowledge_sources_for_ingestion(self):
        """Returns configured sources in the shape expected by the ingestion pipeline.""" 
        with self._cursor() as cur:
            cur.execute(
                """
                SELECT source_id, document_type, document_id, name, year,
                    link, start_page, end_page, skip_pages, start_section_no,
                    end_section_no
                FROM knowledge_source_metadata
                ORDER BY source_id
                """
            )
            sources = [dict(row) for row in cur.fetchall()]
            for source in sources:
                skip_pages = source["skip_pages"]
                if isinstance(skip_pages, str):
                    source["skip_pages"] = json.loads(skip_pages)
            
        return sources if sources is not None else []

    def reset_knowledge_source_ingestion(self):
        """Reset ingestion progress for all knowledge sources before a full rebuild.""" 
        with self._cursor() as cur:
            cur.execute(
                """
                UPDATE knowledge_source_metadata
                SET created_at = NULL,
                    is_chunk_created = 0,
                    is_embedding_created = 0,
                    onboard_status = 'Inactive'
                """
            )
            self.sql_conn.commit()

    def update_knowledge_source_ingestion(
        self,
        source_id: str,
        *,
        created_at: float | None = None,
        is_chunk_created: int | None = None,
        is_embedding_created: int | None = None,
        onboard_status: str | None = None,
    ):
        """Update supplied ingestion-state fields for one knowledge source."""
        updates = []
        values = []
        if created_at is not None:
            updates.append("created_at = ?")
            values.append(created_at)
        if is_chunk_created is not None:
            updates.append("is_chunk_created = ?")
            values.append(is_chunk_created)
        if is_embedding_created is not None:
            updates.append("is_embedding_created = ?")
            values.append(is_embedding_created)
        if onboard_status is not None:
            if onboard_status not in {"Inactive", "Pending", "Active"}:
                raise ValueError(f"Invalid knowledge-source status: {onboard_status}")
            updates.append("onboard_status = ?")
            values.append(onboard_status)

        if not updates:
            return

        values.append(source_id)
        with self._cursor() as cur:
            cur.execute(
                f"""
                UPDATE knowledge_source_metadata
                SET {", ".join(updates)}
                WHERE source_id = ?
                """,
                values,
            )
            if cur.rowcount == 0:
                raise LookupError(f"Knowledge source not found: {source_id}")
            self.sql_conn.commit()

    def create_admin_user(self, name: str, username: str, password: str):
        """Creates an admin user and returns its public record."""
        password_hash = self.hash_password(password)
        with self._cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO admin_users
                        (username, password_hash, name, token, token_expire_at, created_at)
                    VALUES (?, ?, ?, NULL, NULL, ?)
                    """,
                    (username, password_hash, name, time.time()),
                )
                self.sql_conn.commit()
            except sqlite3.IntegrityError:
                self.sql_conn.rollback()
                return None

            admin_id = cur.lastrowid
            cur.execute(
                """
                SELECT id, username, name,
                    strftime('%d-%m-%Y %H:%M:%S', created_at, 'unixepoch', 'localtime') AS created_at
                FROM admin_users
                WHERE id = ?
                """,
                (admin_id,),
            )
            row = cur.fetchone()
        return dict(row) if row is not None else None

    def update_admin_user(self, admin_id: int, name: str, username: str, password: str = None):
        """Updates an admin user, optionally replacing its password.""" 
        with self._cursor() as cur:
            cur.execute(
                "SELECT id, password_hash FROM admin_users WHERE id = ?",
                (admin_id,),
            )
            existing = cur.fetchone()
            if existing is None:
                return "not_found"

            existing_password_hash = existing["password_hash"]
            if not existing_password_hash:
                if not isinstance(password, str) or not password.strip():
                    return "password_required"

            try:
                if isinstance(password, str) and password.strip():
                    password_hash = self.hash_password(password)
                    cur.execute(
                        "UPDATE admin_users SET name = ?, username = ?, password_hash = ? WHERE id = ?",
                        (name, username, password_hash, admin_id),
                    )
                else:
                    cur.execute(
                        "UPDATE admin_users SET name = ?, username = ? WHERE id = ?",
                        (name, username, admin_id),
                    )
                self.sql_conn.commit()
            except sqlite3.IntegrityError:
                self.sql_conn.rollback()
                return "username_exists"

            cur.execute(
                """
                SELECT id, username, name,
                    strftime('%d-%m-%Y %H:%M:%S', created_at, 'unixepoch', 'localtime') AS created_at
                FROM admin_users
                WHERE id = ?
                """,
                (admin_id,),
            )
            row = cur.fetchone()
        return dict(row) if row is not None else None

    def get_admin_users(self, page_number: int, limit: int):
        """Returns paginated admin records without authentication secrets."""
        offset = (page_number - 1) * limit 
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total_users FROM admin_users")
            total = dict(cur.fetchone()).get("total_users", 0)
            cur.execute(
                """
                SELECT id, username, name,
                    strftime('%d-%m-%Y %H:%M:%S', created_at, 'unixepoch', 'localtime') AS created_at
                FROM admin_users
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )
            rows = [dict(row) for row in cur.fetchall()]
        return {"total": total, "rows": rows} if rows is not None else {"total": 0, "rows": 0}
        