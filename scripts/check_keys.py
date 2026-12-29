"""Checks which LLM provider API keys are configured in the environment.

Makes one tiny real call per present key and prints ONLY provider, model, OK/FAILED, and error type.
Never prints any API key.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import config


def _check_groq() -> None:
    if not config.GROQ_API_KEY:
        print(f"groq | {config.FAST_MODEL} | MISSING_KEY | -")
        return
    try:
        from groq import Groq
        c = Groq(api_key=config.GROQ_API_KEY)
        c.chat.completions.create(
            model=config.FAST_MODEL,
            messages=[{"role": "user", "content": "ok"}],
            max_tokens=3,
        )
        print(f"groq | {config.FAST_MODEL} | OK | -")
    except Exception as e:
        print(f"groq | {config.FAST_MODEL} | FAILED | {type(e).__name__}")


def _check_gemini() -> None:
    if not config.GEMINI_API_KEY:
        print(f"gemini | {config.GEMINI_MODEL} | MISSING_KEY | -")
        return
    try:
        import httpx
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent"
        r = httpx.post(
            url,
            params={"key": config.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": "ok"}]}]},
            timeout=15,
        )
        if r.status_code == 200:
            print(f"gemini | {config.GEMINI_MODEL} | OK | -")
        else:
            print(f"gemini | {config.GEMINI_MODEL} | FAILED | HTTP_{r.status_code}")
    except Exception as e:
        print(f"gemini | {config.GEMINI_MODEL} | FAILED | {type(e).__name__}")


def _check_openai_compat(name: str, key: str, base_url: str, model: str) -> None:
    if not key:
        print(f"{name} | {model} | MISSING_KEY | -")
        return
    try:
        import httpx
        r = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "messages": [{"role": "user", "content": "ok"}], "max_tokens": 3},
            timeout=15,
        )
        if r.status_code == 200:
            print(f"{name} | {model} | OK | -")
        else:
            print(f"{name} | {model} | FAILED | HTTP_{r.status_code}")
    except Exception as e:
        print(f"{name} | {model} | FAILED | {type(e).__name__}")


if __name__ == "__main__":
    _check_groq()
    _check_gemini()
    _check_openai_compat("cerebras", config.CEREBRAS_API_KEY, "https://api.cerebras.ai/v1", "llama3.1-8b")
    _check_openai_compat("openrouter", config.OPENROUTER_API_KEY, "https://openrouter.ai/api/v1", "meta-llama/llama-3.1-8b-instruct:free")
