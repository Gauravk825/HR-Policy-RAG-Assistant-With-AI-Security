"""12 · llm — connect to the model.

get_llm() returns a LangChain chat model for whichever provider
config.LLM_PROVIDER selects:

  gemini  Google AI Studio API key (free tier, no billing)  — the default
  openai  OpenAI API key (paid)
  groq    Groq API key (free tier)
  ollama  a model running locally via Ollama (free, offline)

Provider packages are imported lazily, so you only need to install the one
you use.
"""

from hr_assistant import config


def get_llm():
    """The app's chat model, temperature 0."""
    provider = config.LLM_PROVIDER

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=config.LLM_MODEL_NAME,
            google_api_key=config.GOOGLE_API_KEY,
            temperature=0,
        )

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=config.LLM_MODEL_NAME,
            api_key=config.OPENAI_API_KEY,
            temperature=0,
        )

    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=config.LLM_MODEL_NAME,
            api_key=config.GROQ_API_KEY,
            temperature=0,
        )

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=config.LLM_MODEL_NAME,
            base_url=config.OLLAMA_BASE_URL,
            temperature=0,
        )

    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")
