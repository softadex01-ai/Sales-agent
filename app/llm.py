"""Single place that talks to Groq. Swap models / provider / paid tier here."""
import json
import logging

from groq import APIError, Groq, RateLimitError

from . import config

log = logging.getLogger("llm")
_client = None


def _get():
    global _client
    if _client is None:
        _client = Groq(api_key=config.GROQ_API_KEY)
    return _client


def _extract_usage(response) -> tuple[int, int]:
    usage = getattr(response, "usage", None)
    if not usage:
        return 0, 0
    prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
    return prompt_tokens, completion_tokens


def chat_json(
    messages: list,
    prefer: str | None = None,
    max_tokens: int = 500,
    tenant_id: str | None = None,
    customer_id: str | None = None,
    max_calls: int | None = None,
):
    """Returns parsed JSON dict, or None if every model failed (e.g. free-tier limit hit)."""
    limit = max_calls if max_calls is not None else config.MAX_LLM_CALLS_PER_MESSAGE
    if limit <= 0:
        return None

    order = [prefer or config.FAST_MODEL]
    for m in (config.FAST_MODEL, config.SMART_MODEL):
        if m not in order:
            order.append(m)

    calls = 0
    for model in order:
        if calls >= limit:
            break
        calls += 1
        try:
            r = _get().chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.2,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )
            p_tok, c_tok = _extract_usage(r)
            if tenant_id:
                try:
                    from .tenant_scope import TenantScope
                    TenantScope(tenant_id).log_usage(customer_id, model, p_tok, c_tok)
                except Exception:
                    log.warning("usage log write failed")
            return json.loads(r.choices[0].message.content)
        except RateLimitError:
            log.warning("rate limit on %s, trying next model", model)
        except (APIError, json.JSONDecodeError) as e:
            log.warning("llm error on %s: %s", model, type(e).__name__)
    return None
