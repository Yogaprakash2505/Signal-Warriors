import os
import threading

import anthropic
import openai
from dotenv import load_dotenv

load_dotenv()

# Two AI providers are supported. Put ONE key in .env (see .env.example):
#   GROQ_API_KEY       Groq, free tier (default model openai/gpt-oss-120b)
#   ANTHROPIC_API_KEY  Anthropic Claude, paid (default model claude-opus-5-5)
# If both keys are present, Groq is used unless SW_AI_PROVIDER=claude.
# Old AI_* / AIPG_* settings are ignored on purpose, so an old key is never
# sent to a different provider.
PROVIDERS = ("groq", "claude")

# --- Groq (OpenAI-compatible API, called with the openai SDK) ---
GROQ_ENDPOINT = "https://api.groq.com/openai/v1"
GROQ_DEFAULT_MODEL = "openai/gpt-oss-120b"
# gpt-oss models reason before answering; reasoning tokens count against
# max_tokens, so keep reasoning short and leave room for it.
GROQ_REASONING_HEADROOM = 2048

# --- Anthropic Claude (official anthropic SDK) ---
# The endpoint is pinned so a stray ANTHROPIC_BASE_URL from another tool never
# receives this key.
ANTHROPIC_ENDPOINT = "https://api.anthropic.com"
CLAUDE_DEFAULT_MODEL = "claude-opus-5-5"
# The AI answers here are short explanations, so "low" effort keeps them fast
# and cheap. Raise it with SW_CLAUDE_EFFORT=medium|high|xhigh|max.
CLAUDE_DEFAULT_EFFORT = "low"
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
# If Claude declines a request, the API retries it on a fallback model
# inside the same call ("default" picks the fallback by refusal category).
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Thinking is always on for Claude Opus 5.5 and counts against max_tokens.
THINKING_HEADROOM = 8192

MODEL_CALL_GATE = threading.BoundedSemaphore(2)

# Provider error classes, so callers can catch either SDK's errors.
API_ERRORS = (anthropic.APIError, openai.APIError)
STATUS_ERRORS = (anthropic.APIStatusError, openai.APIStatusError)
CONNECTION_ERRORS = (anthropic.APIConnectionError, openai.APIConnectionError)
TIMEOUT_ERRORS = (anthropic.APITimeoutError, openai.APITimeoutError)


def _env(name):
    return (os.getenv(name) or "").strip()


def get_provider():
    chosen = _env("SW_AI_PROVIDER").lower()
    if chosen in PROVIDERS:
        return chosen
    if _env("GROQ_API_KEY"):
        return "groq"
    return "claude"


def provider_label(provider=None):
    return {"groq": "Groq", "claude": "Anthropic Claude"}[provider or get_provider()]


def key_name(provider=None):
    return {"groq": "GROQ_API_KEY", "claude": "ANTHROPIC_API_KEY"}[provider or get_provider()]


def get_api_key():
    if get_provider() == "groq":
        return _env("GROQ_API_KEY") or None
    return _env("ANTHROPIC_API_KEY") or _env("ANTHROPIC_AUTH_TOKEN") or None


def get_configured_model():
    if get_provider() == "groq":
        return _env("SW_GROQ_MODEL") or GROQ_DEFAULT_MODEL
    return _env("SW_CLAUDE_MODEL") or CLAUDE_DEFAULT_MODEL


def get_model_name():
    return get_configured_model()


def get_effort():
    effort = _env("SW_CLAUDE_EFFORT").lower()
    return effort if effort in EFFORT_LEVELS else CLAUDE_DEFAULT_EFFORT


def get_client(timeout=60.0):
    if not get_api_key():
        raise RuntimeError(
            "No AI key is set. Put GROQ_API_KEY (free) or ANTHROPIC_API_KEY "
            "in the project .env file."
        )
    # max_retries: both SDKs wait and retry on rate limits (429), overload
    # and 5xx errors, honouring the provider's Retry-After header.
    if get_provider() == "groq":
        return openai.OpenAI(
            base_url=GROQ_ENDPOINT, api_key=get_api_key(), timeout=timeout, max_retries=4
        )
    return anthropic.Anthropic(base_url=ANTHROPIC_ENDPOINT, timeout=timeout, max_retries=4)


def _generate_groq(client, prompt, instructions, max_output_tokens):
    response = client.chat.completions.create(
        model=get_model_name(),
        messages=[
            {"role": "system", "content": instructions},
            {"role": "user", "content": prompt},
        ],
        max_tokens=max_output_tokens + GROQ_REASONING_HEADROOM,
        reasoning_effort="low",
    )
    if not response.choices:
        raise RuntimeError("Model response did not include any choices.")
    choice = response.choices[0]
    if choice.finish_reason in ("length", "content_filter"):
        raise RuntimeError(
            f"Model response did not complete (status: incomplete; reason: {choice.finish_reason})."
        )
    return choice.message.content or ""


def _generate_claude(client, prompt, instructions, max_output_tokens):
    response = client.beta.messages.create(
        model=get_model_name(),
        max_tokens=max_output_tokens + THINKING_HEADROOM,
        system=instructions,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": get_effort()},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None) if response.stop_details else None
        raise RuntimeError(
            "Model response did not complete (status: refused"
            + (f"; category: {category}" if category else "")
            + ")."
        )
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Model response did not complete (status: incomplete; reason: max_tokens).")
    return "".join(block.text for block in response.content if block.type == "text")


def generate_text(prompt, instructions, max_output_tokens=512, timeout=60.0):
    generate = _generate_groq if get_provider() == "groq" else _generate_claude
    with MODEL_CALL_GATE:
        with get_client(timeout=timeout) as client:
            text = generate(client, prompt, instructions, max_output_tokens)
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("Model completed without returning text output.")
    return text.strip()


def describe_status_error(status_code, message=""):
    name = provider_label()
    if "credit balance" in (message or "").lower():
        return (
            f"{name} returned HTTP {status_code}: the Anthropic Console organization "
            "for this key has no API credits. Add credits, or use a free GROQ_API_KEY."
        )
    model_setting = "SW_GROQ_MODEL" if get_provider() == "groq" else "SW_CLAUDE_MODEL"
    reasons = {
        400: f"the request was rejected. Check {model_setting} in .env.",
        401: f"the API key was rejected. Check {key_name()} in .env.",
        402: "billing problem. Add credits to the provider account.",
        403: "access denied. The API key may not be allowed to use this model.",
        404: f"the model was not found. Check {model_setting} in .env.",
        429: "rate limit or free-tier quota reached. Wait a moment or use a slower pipeline interval.",
        529: "the API is temporarily overloaded. Try again shortly.",
    }
    reason = reasons.get(status_code, "the request failed.")
    return f"{name} returned HTTP {status_code}: {reason}"
