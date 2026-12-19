"""Turning text into "meaning" numbers, with a small model that runs on this computer.

Texts about similar things get similar numbers, even in different words: "What happened at
the tea party?" lands near the passage where the Hatter pours tea. No API key and no cost:
the model (about 130 MB) is downloaded once, into the folder settings.ai_models_dir names.
"""

from functools import cache

from langchain_core.embeddings import Embeddings

from backend.config import settings

# BAAI's small English model: 384 numbers per text. passage.embedding has room for 384.
MODEL = "BAAI/bge-small-en-v1.5"
DIMENSIONS = 384


class LocalEmbeddings(Embeddings):
    """The model as a LangChain Embeddings: embed_documents for passages, embed_query for
    questions."""

    def __init__(self) -> None:
        # Imported here, so the API starts quickly: the model is loaded on first use.
        from fastembed import TextEmbedding

        self.model = TextEmbedding(MODEL, cache_dir=str(settings.ai_models_dir))

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self.model.query_embed(text))).tolist()


@cache
def get_embeddings() -> Embeddings:
    """The model, loaded the first time it's needed and then shared. A FastAPI dependency,
    so tests can put a fake in its place."""
    return LocalEmbeddings()
