"""Local embeddings via fastembed (ONNX runtime).

Chosen so the whole stack needs a single API key (Anthropic) and no embedding
service dependency. bge-small-en-v1.5 is a strong, small (384-dim) retrieval
model. Queries get the model's recommended instruction prefix; passages do not
(asymmetric retrieval).

The model is loaded once and reused — instantiating fastembed is expensive.
"""

from fastembed import TextEmbedding


class Embedder:
    def __init__(self, model_name: str, cache_dir: str, query_prefix: str) -> None:
        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)
        self._query_prefix = query_prefix

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed passages (documents)."""
        return [vec.tolist() for vec in self._model.embed(texts)]

    def embed_query(self, query: str) -> list[float]:
        """Embed a single search query, with the retrieval instruction prefix."""
        vec = next(iter(self._model.embed([self._query_prefix + query])))
        return vec.tolist()
