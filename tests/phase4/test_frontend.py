"""Phase 4 Group 7: frontend structure, safe rendering (no dangerouslySetInnerHTML), and RTL support."""
import os


def test_frontend_structure_and_safety(p4):
    fe = os.path.join(p4["root"], "frontend")
    assert os.path.exists(os.path.join(fe, "package.json"))
    assert os.path.exists(os.path.join(fe, "tsconfig.json"))
    assert os.path.exists(os.path.join(fe, "vite.config.ts"))

    app_tsx = os.path.join(fe, "src", "App.tsx")
    with open(app_tsx, encoding="utf-8") as f:
        src = f.read()
    assert "dangerouslySetInnerHTML" not in src
    assert 'dir="auto"' in src

    client_ts = os.path.join(fe, "src", "api", "client.ts")
    with open(client_ts, encoding="utf-8") as f:
        client_src = f.read()
    assert "localStorage" not in client_src
    assert 'credentials: "include"' in client_src
