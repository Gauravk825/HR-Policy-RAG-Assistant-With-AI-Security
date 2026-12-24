"""07 · embeddings — turn text into vectors.

config.EMBEDDING_PROVIDER picks the source:

  jina    Jina AI embeddings API (free tier; needs JINA_API_KEY). The default.
  local   fastembed (ONNX) running on your CPU — free, no key.
  openai  OpenAI embeddings API (paid)
  ollama  an embedding model served by local Ollama

Changing the provider or model changes the vector size, so re-run
`python ingest.py --force` afterwards.
"""

from langchain_core.embeddings import Embeddings

from hr_assistant import config


class FastEmbedLocalEmbeddings(Embeddings):
    """LangChain wrapper around fastembed's TextEmbedding. The model (~130 MB)
    downloads on first use and is cached on disk after that."""

    def __init__(self, model_name: str):
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name=model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vec.tolist() for vec in self._model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._model.query_embed(text))).tolist()


## one factory per provider — add a provider by writing one and registering it


def _jina() -> Embeddings:
    from langchain_community.embeddings import JinaEmbeddings

    return JinaEmbeddings(jina_api_key=config.JINA_API_KEY, model_name=config.EMBEDDING_MODEL_NAME)


def _local() -> Embeddings:
    return FastEmbedLocalEmbeddings(config.EMBEDDING_MODEL_NAME)


def _openai() -> Embeddings:
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=config.EMBEDDING_MODEL_NAME, api_key=config.OPENAI_API_KEY)


def _ollama() -> Embeddings:
    from langchain_ollama import OllamaEmbeddings

    return OllamaEmbeddings(model=config.EMBEDDING_MODEL_NAME, base_url=config.OLLAMA_BASE_URL)


EMBEDDING_PROVIDERS = {"jina": _jina, "local": _local, "openai": _openai, "ollama": _ollama}


def get_embeddings_model() -> Embeddings:
    factory = EMBEDDING_PROVIDERS.get(config.EMBEDDING_PROVIDER)
    if factory is None:
        raise ValueError(f"Unknown EMBEDDING_PROVIDER: {config.EMBEDDING_PROVIDER!r}")
    return factory()
