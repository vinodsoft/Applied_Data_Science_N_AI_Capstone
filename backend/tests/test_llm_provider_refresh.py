from unittest import TestCase
from unittest.mock import MagicMock, patch

from src.config import settings
from src.llm import LLMManager


class LLMProviderRefreshTests(TestCase):
    def _manager_with_provider(self, provider):
        manager = object.__new__(LLMManager)
        manager.provider = "ollama"
        manager.model = "old-model"
        manager.client = MagicMock()

        data_manager = MagicMock()
        data_manager.get_active_llm_provider.return_value = provider
        return manager, data_manager

    def test_streaming_uses_provider_active_in_database(self):
        provider = {
            "name": "groq",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key": "groq-key",
            "default_model": "new-model",
        }
        manager, data_manager = self._manager_with_provider(provider)
        response_stream = MagicMock()

        with (
            patch("src.llm.DataManager", return_value=data_manager) as data_manager_class,
            patch("src.llm.OpenAI") as openai_class,
        ):
            openai_class.return_value.chat.completions.create.return_value = response_stream

            result = manager.generate_streaming_text("prompt", [])

        self.assertIs(result, response_stream)
        self.assertEqual(manager.provider, "groq")
        self.assertEqual(manager.model, "new-model")
        data_manager_class.assert_called_once_with(
            settings.SQL_DIR / "legal_ai_assistant.db",
            initialize_schema=False,
        )
        openai_class.assert_called_once_with(
            base_url=provider["base_url"],
            api_key=provider["api_key"],
        )
        openai_class.return_value.chat.completions.create.assert_called_once()
        self.assertEqual(
            openai_class.return_value.chat.completions.create.call_args.kwargs["model"],
            "new-model",
        )
        data_manager.close.assert_called_once()

    def test_json_completion_uses_provider_active_in_database(self):
        provider = {
            "name": "groq",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key": "groq-key",
            "default_model": "new-model",
        }
        manager, data_manager = self._manager_with_provider(provider)

        with (
            patch("src.llm.DataManager", return_value=data_manager),
            patch("src.llm.OpenAI") as openai_class,
        ):
            response = openai_class.return_value.chat.completions.create.return_value
            response.choices[0].message.content = '{"ok": true}'

            result = manager.generate_json_response(
                {"role": "system", "content": "system"},
                "prompt",
            )

        self.assertEqual(result, {"ok": True})
        self.assertEqual(manager.provider, "groq")
        self.assertEqual(manager.model, "new-model")
        openai_class.return_value.chat.completions.create.assert_called_once()
        self.assertEqual(
            openai_class.return_value.chat.completions.create.call_args.kwargs["model"],
            "new-model",
        )
        data_manager.close.assert_called_once()
