# Open Questions

1. **Windows `onnxruntime` DLL load (`fastembed`)**: On Python 3.14 Windows in this environment, importing `fastembed` eagerly fails with `ImportError: DLL load failed while importing onnxruntime_pybind11_state`. `app/vectors.py` now lazy-loads `fastembed` and `qdrant_client`, so Phase 0 security tests pass without it. Before running live vector search/embeddings in Phase 2, should we install the required Visual C++ runtime / compatible `onnxruntime` wheel or switch to an alternative embedding provider (e.g. Gemini embeddings)?
2. **Legacy `tenants.json`**: Left untouched on disk (and gitignored) until the user sets `API_KEY_PEPPER` and `SECRETS_ENCRYPTION_KEY` in `.env` and runs `scripts/migrate_tenants.py`.
