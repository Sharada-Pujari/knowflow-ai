"""OpenAI-compatible chat client. Works with OpenAI, a gateway, or Ollama."""


class LLMNotConfigured(RuntimeError):
    pass


def llm_is_configured() -> bool:
    from app.core.config import get_settings

    settings = get_settings()
    return bool(settings.llm_base_url and settings.llm_model)


def openai_complete(messages: list[dict]) -> tuple[str, dict | None]:
    from openai import OpenAI

    from app.core.config import get_settings

    settings = get_settings()
    if not llm_is_configured():
        raise LLMNotConfigured("Language model is not configured")
    client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key or "not-needed")
    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        temperature=0,
    )
    content = response.choices[0].message.content or ""
    usage = None
    if response.usage is not None:
        usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
        }
    return content, usage


def get_completer():
    if not llm_is_configured():
        return None
    return openai_complete
