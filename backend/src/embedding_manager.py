from sentence_transformers import SentenceTransformer

from src.config import settings


class EmbeddingManager:
    _model = None
    _model_name = None

    @classmethod
    def _get_model(cls):
        model_name = settings.EMBEDDING_MODEL

        if cls._model is None or cls._model_name != model_name:
            try:
                cls._model = SentenceTransformer(model_name, local_files_only=True, device="cpu")
            except OSError:
                cls._model = SentenceTransformer(model_name, device="cpu")
            cls._model_name = model_name

        return cls._model

    @classmethod
    def create_embedding(cls, text: str):
        if not text:
            return None

        model = cls._get_model()
        embedding = model.encode(text, normalize_embeddings=True)
        return embedding.tolist()


embeddingManager = EmbeddingManager()
