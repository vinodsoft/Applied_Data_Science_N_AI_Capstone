from typing import Optional
from src.config import SOURCE_CONFIG, settings

class AdminManager:
    """Admin authentication and admin-only operations."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def authenticate(self, username: str, password: str) -> Optional[dict]:
        if not username or not password:
            return None
        return self.db_manager.authenticate_admin(username.strip(), password)

    def login(self, username: str, password: str) -> Optional[dict]:
        admin = self.authenticate(username, password)
        if not admin:
            return None

        token, expires_at = self.db_manager.create_admin_login_token(admin["id"])
        return {
            "admin_id": admin["id"],
            "admin_name": admin["name"],
            "token": token,
            "token_expire_at": expires_at,
        }

    def logout(self, token: str) -> bool:
        return self.db_manager.logout_admin(token)

    def create_user(self, name: str, username: str, password: str):
        """Create an admin user with a securely hashed password."""
        return self.db_manager.create_admin_user(name, username, password)

    def update_user(self, admin_id: int, name: str, username: str, password: str = None):
        """Update an admin user and its optional password."""
        return self.db_manager.update_admin_user(admin_id, name, username, password)

    def update_llm_provider_api_key(self, provider_id: int = None, name: str = None, api_key: str = None):
        """Update an LLM provider API key."""
        return self.db_manager.update_llm_provider_api_key(provider_id, name, api_key)

    def activate_llm_provider(self, provider_id: int = None, name: str = None):
        """Activate one LLM provider and deactivate all others."""
        return self.db_manager.activate_llm_provider(provider_id, name)

    def authenticate_request(self, request) -> Optional[str]:
        """Extract and validate an admin token from a FastAPI request."""
        token = request.headers.get("token")
        if not token:
            authorization = request.headers.get("authorization")
            if authorization:
                scheme, _, value = authorization.partition(" ")
                if scheme.lower() == "bearer" and value:
                    token = value.strip()

        if not token:
            return None

        admin = self.db_manager.get_admin_by_token(token)
        return token if admin is not None else None

    def dashboard(self):
        knowledgebase = len(SOURCE_CONFIG or [])
        session_count = self.db_manager.get_user_session_count()
        upload_count  = self.db_manager.get_user_upload_count()
        users_count   = self.db_manager.get_admin_user_count()
        
        providers = self.db_manager.get_llm_providers()
        active_provider = self.db_manager.get_active_llm_provider()

        return {
            "knowledgebase_count":knowledgebase,
            "session_count" : session_count,
            "upload_count" : upload_count,
            "users_count" : users_count,
            "llm" : [
                {
                    "provider": provider["name"].title(),
                    "base_url": provider["base_url"],
                    "api_key": provider["api_key"],
                    "default_model": provider["default_model"],
                    "status": provider["status"],
                }
                for provider in providers
            ],
            "active_llm_provider": active_provider["name"],
            "active_embedding_model": settings.EMBEDDING_MODEL
        }
        