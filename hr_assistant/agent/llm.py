"""12 · llm — connect to the model.

get_llm() returns a LangChain chat model for whichever provider
config.LLM_PROVIDER selects:

  gemini  Google AI Studio API key (free tier, no billing)  — the default
  openai  OpenAI API key (paid)
  groq    Groq API key (free tier)
  ollama  a model running locally via Ollama (free, offline)
  litellm Gemini first, then each of config.FALLBACK_MODELS in order if it
          keeps failing (rate limit, timeout, outage) — see _litellm_router()

Provider packages are imported lazily, so you only need to install the one
you use.
"""

import logging
import os

from hr_assistant import config

# Use the model price list bundled with litellm instead of downloading it from
# GitHub at start-up (on a slow network that delays the first answer by ~20s).
# Must be set before litellm is first imported.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

logger = logging.getLogger(__name__)

_PRIMARY_GROUP = "hr-llm"
_router = None  # one Router per process — it keeps retry/cooldown state

_FALLBACK_KEYS = {  # provider prefix -> where its key lives
    "groq": lambda: config.GROQ_API_KEY,
    "openai": lambda: config.OPENAI_API_KEY,
    "gemini": lambda: config.GOOGLE_API_KEY,
    "ollama": lambda: "not-needed",  # local, no key
}


def _litellm_router():
    """LiteLLM Router (the SDK running in-process, no separate proxy):
    Gemini primary with 2 retries, then config.FALLBACK_MODELS in order.
    A fallback whose key is missing or whose provider is unknown is skipped
    with a warning, so the primary still works with no extra keys."""
    global _router
    if _router is not None:
        return _router

    import litellm
    from litellm import Router

    # Gemini accepts params that Groq/OpenAI reject; drop them rather than 400.
    litellm.drop_params = True

    model_list = [{
        "model_name": _PRIMARY_GROUP,
        "litellm_params": {"model": f"gemini/{config.LLM_MODEL_NAME}", "api_key": config.GOOGLE_API_KEY},
    }]
    fallback_groups = []
    for i, model in enumerate(config.FALLBACK_MODELS):
        provider = model.split("/", 1)[0]
        key_for = _FALLBACK_KEYS.get(provider)
        if key_for is None:
            logger.warning("Fallback %r skipped: unknown provider %r.", model, provider)
            continue
        key = key_for()
        if config._is_missing(key):
            logger.warning("Fallback %r skipped: no API key set for %s.", model, provider)
            continue
        params = {"model": model, "api_key": key}
        if provider == "ollama":
            params = {"model": model, "api_base": config.OLLAMA_BASE_URL}
        group = f"hr-llm-fallback-{i}"
        model_list.append({"model_name": group, "litellm_params": params})
        fallback_groups.append(group)

    kwargs = {"model_list": model_list, "num_retries": 2}
    if fallback_groups:
        kwargs["fallbacks"] = [{_PRIMARY_GROUP: fallback_groups}]
    logger.info("LLM router: gemini/%s -> %s", config.LLM_MODEL_NAME, config.FALLBACK_MODELS if fallback_groups else "(no fallbacks)")
    _router = Router(**kwargs)
    return _router


## one factory per provider — add a provider by writing one and registering it


def _litellm():
    from langchain_litellm import ChatLiteLLMRouter

    return ChatLiteLLMRouter(router=_litellm_router(), model_name=_PRIMARY_GROUP, temperature=0)


def _gemini():
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(model=config.LLM_MODEL_NAME, google_api_key=config.GOOGLE_API_KEY, temperature=0)


def _openai():
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=config.LLM_MODEL_NAME, api_key=config.OPENAI_API_KEY, temperature=0)


def _groq():
    from langchain_groq import ChatGroq

    return ChatGroq(model=config.LLM_MODEL_NAME, api_key=config.GROQ_API_KEY, temperature=0)


def _ollama():
    from langchain_ollama import ChatOllama

    return ChatOllama(model=config.LLM_MODEL_NAME, base_url=config.OLLAMA_BASE_URL, temperature=0)


LLM_PROVIDERS = {
    "litellm": _litellm,
    "gemini": _gemini,
    "openai": _openai,
    "groq": _groq,
    "ollama": _ollama,
}


def get_llm():
    """The app's chat model, temperature 0."""
    factory = LLM_PROVIDERS.get(config.LLM_PROVIDER)
    if factory is None:
        raise ValueError(f"Unknown LLM_PROVIDER: {config.LLM_PROVIDER!r}")
    return factory()
