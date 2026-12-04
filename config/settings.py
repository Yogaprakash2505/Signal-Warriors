import os
import threading

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# Any OpenAI-compatible provider works. Set AI_BASE_URL, AI_API_KEY and
# AI_MODEL in .env (see .env.example). The default is Anthropic's Claude API
# (OpenAI-compatible endpoint) with Claude Opus 5.5.
# The older AIPG_* names (Capgemini) are used only when none of the new
# AI_* settings is present, so an old key is never sent to another provider.
DEFAULT_BASE_URL = "https://api.anthropic.com/v1/"
DEFAULT_MODEL = "claude-opus-5-5"
LEGACY_BASE_URL = "https://openai.generative.engine.capgemini.com/v1"
MODEL_CALL_GATE = threading.BoundedSemaphore(2)


def _legacy_setup():
    new_style = any(os.getenv(name) for name in ("AI_BASE_URL", "AI_API_KEY", "AI_MODEL"))
    return not new_style and bool(os.getenv("AIPG_API_KEY"))


def get_base_url():
    return os.getenv("AI_BASE_URL") or (LEGACY_BASE_URL if _legacy_setup() else DEFAULT_BASE_URL)


def get_api_key():
    return os.getenv("AI_API_KEY") or (os.getenv("AIPG_API_KEY") if _legacy_setup() else None)


def get_configured_model():
    return os.getenv("AI_MODEL") or (os.getenv("AIPG_MODEL") if _legacy_setup() else DEFAULT_MODEL)


def get_openai_client(timeout=60.0):
    api_key = get_api_key()
    if not api_key:
        raise RuntimeError(
            "AI_API_KEY is required for the AI workflow. "
            "Set it in the project .env file or your environment."
        )
    # max_retries: the SDK waits and retries on HTTP 429 (rate limit) and 5xx,
    # honouring the provider's Retry-After header. Free tiers need this.
    return OpenAI(base_url=get_base_url(), api_key=api_key, timeout=timeout, max_retries=4)


def get_reasoning_effort(model):
    """Reasoning models (e.g. openai/gpt-oss-*) think before answering.
    Keep that short so the answer fits and arrives quickly. Override with
    AI_REASONING_EFFORT=low|medium|high, or 'none' to send nothing."""
    effort = (os.getenv("AI_REASONING_EFFORT") or "").strip().lower()
    if effort == "none":
        return None
    if effort:
        return effort
    return "low" if "gpt-oss" in model.lower() else None


def get_model_name():
    model = get_configured_model()
    if not model:
        raise RuntimeError(
            "AI_MODEL is required. Run `python -m config.list_models` "
            "and set it in the project .env file."
        )
    return model


def generate_text(prompt, instructions, max_output_tokens=512, timeout=60.0):
    # Chat Completions is supported by every OpenAI-compatible provider
    # (OpenAI, Groq, Gemini, OpenRouter, Ollama, Capgemini).
    model = get_model_name()
    effort = get_reasoning_effort(model)
    extra = {}
    if effort:
        # Reasoning tokens count against max_tokens, so leave room for them.
        extra["reasoning_effort"] = effort
        max_output_tokens += 2048
    with MODEL_CALL_GATE:
        with get_openai_client(timeout=timeout) as client:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=max_output_tokens,
                **extra,
            )
    if not response.choices:
        raise RuntimeError("Model response did not include any choices.")
    choice = response.choices[0]
    if choice.finish_reason in ("length", "content_filter"):
        raise RuntimeError(
            f"Model response did not complete (status: incomplete; reason: {choice.finish_reason})."
        )
    text = choice.message.content
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("Model completed without returning text output.")
    return text.strip()


def describe_status_error(status_code):
    reasons = {
        401: "the API key was rejected. Check AI_API_KEY in .env.",
        403: "access denied. The API key may be out of credit, disabled, or not allowed to use this model.",
        404: "the model or endpoint was not found. Check AI_MODEL and AI_BASE_URL.",
        429: "rate limit or quota exceeded. Wait a moment or use a slower pipeline interval.",
    }
    reason = reasons.get(status_code, "the request failed.")
    return f"AI provider returned HTTP {status_code}: {reason}"
