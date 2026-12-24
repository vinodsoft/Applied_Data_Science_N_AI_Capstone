import json
import re
from collections import defaultdict
import time
import ollama 
from openai import OpenAI
from typing import Dict, Any, List
from src.config import settings
from src.db import DataManager
from src.logger import getLogger

logger = getLogger(__name__, "llm.log")

class LLMManager:
    def __init__(self):
        db_manager = DataManager(settings.SQL_DIR / "legal_ai_assistant.db")
        try:
            active_provider = db_manager.get_active_llm_provider()
        finally:
            db_manager.close()

        self.provider = str(active_provider["name"]).lower()
        self.embedding_model = settings.EMBEDDING_MODEL
        self.max_tokens = 400

        ollama_db_provider = DataManager(settings.SQL_DIR / "legal_ai_assistant.db")
        try:
            ollama_provider = next(
                (
                    provider
                    for provider in ollama_db_provider.get_llm_providers()
                    if provider["name"].lower() == "ollama"
                ),
                None,
            )
        finally:
            ollama_db_provider.close()

        ollama_provider = ollama_provider or {
            "base_url": settings.OLLAMA_BASE_URL,
            "api_key": settings.OLLAMA_API_KEY or "ollama",
        }
        self.ollama_client = OpenAI(
            base_url=ollama_provider["base_url"],
            api_key=ollama_provider["api_key"] or "ollama",
        )

        self.client = OpenAI(
            base_url=active_provider["base_url"],
            api_key=active_provider["api_key"] or "ollama",
        )
        self.model = active_provider["default_model"]
        if self.provider == "groq":
            self.max_tokens = 16384
        else:
            self.max_tokens = 400
            

    @staticmethod
    def _coerce_json_candidate(raw_response: Any) -> str:
        if raw_response is None:
            raise ValueError("OpenAI returned no content.")

        if isinstance(raw_response, dict):
            return json.dumps(raw_response, ensure_ascii=False)

        text = str(raw_response).strip()
        if not text:
            raise ValueError("OpenAI returned an empty response.")

        text = re.sub(r"^\s*```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```\s*$", "", text, flags=re.IGNORECASE)

        if text.startswith("{") or text.startswith("["):
            return text

        for symbol in ("{", "["):
            start = text.find(symbol)
            if start >= 0:
                end = text.rfind(symbol.replace("{", "}").replace("[", "]")) if symbol == "{" else text.rfind("]")
                if end > start:
                    return text[start:end + 1]

        return text

    @staticmethod
    def _parse_json_response(raw_response: Any) -> Any:
        if isinstance(raw_response, (dict, list)):
            return raw_response

        text = LLMManager._coerce_json_candidate(raw_response)
        candidates = [text]

        if text.startswith("{"):
            start = text.find("{")
            end = text.rfind("}")
            if start >= 0 and end > start:
                candidates.append(text[start:end + 1])

        if text.startswith("["):
            start = text.find("[")
            end = text.rfind("]")
            if start >= 0 and end > start:
                candidates.append(text[start:end + 1])

        last_exc = None
        for candidate in candidates:
            try:
                return json.loads(candidate)
            except json.JSONDecodeError as exc:
                last_exc = exc

        raise ValueError(f"LLM response could not be parsed as JSON: {last_exc}")

    def refresh_active_llm_provider(self):
        db_manager = DataManager(
            settings.SQL_DIR / "legal_ai_assistant.db",
            initialize_schema=False,
        )
        try:
            active_provider = db_manager.get_active_llm_provider()
        finally:
            db_manager.close()

        self.provider = str(active_provider["name"]).lower()
        self.model = active_provider["default_model"]
        self.client = OpenAI(
            base_url=active_provider["base_url"],
            api_key=active_provider["api_key"] or "ollama",
        )
        self.max_tokens = 16384 if self.provider == "groq" else 400
        
    def generate_streaming_text(self, prompt: str, history):
        self.refresh_active_llm_provider()
        response_stream = self.client.chat.completions.create(
            model=self.model,
            messages=[
                *history,
                {
                    "role": "user", 
                    "content": prompt
                }
            ],
            temperature=0.5,
            stream=True
        )
        return response_stream

    def get_embedding(self, text):
        em_model = self.embedding_model
        return self.ollama_client.embeddings.create(
            model=em_model,
            input=text
        ).data[0].embedding 
    
    def check_ollama_model(self, model) -> Dict[str, Any]:
        info = ollama.show(model.id)
        required_local = {"completion", "tools", "thinking"}
        capabilities = set(info.capabilities if info else [])

        # The configured model is allowed through even if Ollama reports a
        # capability variant differently; it remains the model used for calls.
        db_manager = DataManager(settings.SQL_DIR / "legal_ai_assistant.db")
        try:
            ollama_provider = next(
                (
                    provider
                    for provider in db_manager.get_llm_providers()
                    if provider["name"].lower() == "ollama"
                ),
                None,
            )
        finally:
            db_manager.close()

        is_configured_model = model.id == (
            ollama_provider["default_model"] if ollama_provider else settings.OLLAMA_DEFAULT_MODEL
        )
        if not is_configured_model and not required_local.issubset(capabilities):
            return { "status": False, "message": f"Model {model.id} does not meet the required capabilities for local use." }

        provider = info.details.family if info.details else "unknown"
        return { "status": True, "provider": provider, "name": model.id, "id": model.id }

    def check_groq_model(self, model) -> Dict[str, Any]: 
        data = model.model_dump()
        required_groq = {"reasoning", "tools"}
        features = set(data.get("supported_features") or [])
        if required_groq.issubset(features) == False:
            return { "status": False, "message": f"Model {model.id} does not meet the required capabilities for Groq use." }
        provider = model.owned_by or model.details.family or "unknown"
        
        return { "status": True, "provider": provider, "name": model.name, "id": model.id }
    
    def get_available_models(self) -> Dict[str, Any]: 
        print(f"Fetching available models for provider: {self.provider}")
        
        grouped: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        
        if self.provider == "groq":
            models = self.client.models.list()
        elif self.provider == "ollama":
            models = self.client.models.list() 
        else:
            logger.warning("No LLM client available to fetch models.")
            return []
       
        for model in models: 
            self.provider == "groq" 
            model_info = None
            if self.provider == "groq":
                model_info = self.check_groq_model(model)
                if not model_info["status"]:
                    # logger.warning(f"Groq Model {model.id} does not meet the required capabilities: {model_info['message']}")
                    continue
            elif self.provider == "ollama":
                model_info = self.check_ollama_model(model)
                if not model_info["status"]:
                    # logger.warning(f"Ollama Model {model.id} does not meet the required capabilities: {model_info['message']}")
                    continue
                    
            if model_info and model_info["status"]:
                grouped[model_info["provider"]].append({
                    "id": model_info["id"],
                    "name": model_info["name"],
                })
            
        return [
            {"name": provider, "models": models}
            for provider, models in grouped.items()
        ]
    
    def generate_json_response(
        self,
        system_prompt: dict,
        prompt: str,
        temperature: float = 0.9,
        max_tokens: int = 3000,
        history: list | None = None,
        timeout: float | None = None,
        ai_model: str | None = None,
        cancel_event=None 
    ):
        def is_cancelled() -> bool:
            return bool(cancel_event and cancel_event.is_set())
        
        if is_cancelled():
            return {"status": "cancelled", "message": "Request cancelled by user."}

        self.refresh_active_llm_provider()
        
        is_local = self.provider.lower() == "ollama"

        timeout = 180.0 if is_local else 300.0
            
        if is_local:
            max_tokens = max(min(max_tokens, 1500), 1024) 
            if len(prompt) > 12000:
                logger.warning("Prompt exceeds safe working size (12000) for local LLM.")
                return "Prompt exceeds the safe size for the configured local model."

        history = (history or [])[-6:]
        
        request_kwargs = {
            "model": ai_model if ai_model is not None else self.model,
            "messages": [system_prompt, *history, {"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "timeout": timeout,
            "response_format": {"type": "json_object"},
        }

        
        if is_local:
            if "qwen3" in str(self.model).lower():
                request_kwargs["extra_body"] = {"think": False}
                request_kwargs["reasoning_effort"] = "none"
        else:
            request_kwargs["response_format"] = {"type": "json_object"}
            if any(k in self.model.lower() for k in ("qwen3", "gpt-oss", "deepseek-r1")):
                request_kwargs["reasoning_effort"] = "low"
        
        
        for attempt in range(3):
            if is_cancelled():
                logger.info("LLM call aborted before attempt %d due to cancellation.", attempt + 1)
                return {"status": "cancelled", "message": "Request cancelled by user."}
            try:
                logger.info(f"Sending request to LLM provider: {self.provider}, model: {self.model}, prompt length: {len(prompt)}, temperature: {temperature}, max_tokens: {max_tokens}, timeout: {timeout}")
                response = self.client.chat.completions.create(**request_kwargs)
                raw_text = response.choices[0].message.content
                logger.info(f"Raw response from LLM: {raw_text}")
                return self._parse_json_response(raw_text)

            except (json.JSONDecodeError, ValueError) as exc:
                if is_cancelled():
                    return {"status": "cancelled", "message": "Request cancelled by user."}
                logger.warning(f"JSON parse failed on attempt {attempt + 1}: {exc}")
                if attempt == 2:
                    return "LLM failed to generate a parseable JSON block."

            except Exception as e:
                if is_cancelled():
                    return {"status": "cancelled", "message": "Request cancelled by user."}
                logger.warning(f"API Provider Failure on attempt {attempt + 1}: {str(e)}")
                if attempt == 2:
                    return f"API Provider Failure: {str(e)}"
                
                if cancel_event:
                    if cancel_event.wait(timeout=2 ** attempt):
                        return {"status": "cancelled", "message": "Request cancelled by user."}
                else:
                    time.sleep(2 ** attempt)
    
        return "LLM request did not complete successfully."