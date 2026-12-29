# Known Limits

- Live LLM calls depend on provider API keys configured in `.env` (currently `MISSING_KEY` in local environment; automated tests use fake/deterministic extractors).
- WhatsApp free-text replies require an open 24-hour customer service window.
- On Python 3.14 Windows in this environment, `onnxruntime` (used by `fastembed`) hits a DLL load issue; vector imports are lazy-loaded. Use Linux/Docker or compatible Python/runtime for live embeddings.
- Out of scope for this release: video understanding, voice calls, payment gateways, native mobile apps.
