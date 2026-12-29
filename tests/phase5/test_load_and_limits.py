"""Phase 5 Group 3: concurrent simulated messages across 3 companies with zero leaks."""
from concurrent.futures import ThreadPoolExecutor

from app import db
from app.tenant_scope import TenantScope


def test_concurrent_multi_tenant_isolation(tmp_path):
    db.reconfigure(f"sqlite:///{(tmp_path / 'load.db').as_posix()}")
    db.init()
    tenants = ["co-alpha", "co-beta", "co-gamma"]

    def worker(idx: int):
        t = tenants[idx % 3]
        scope = TenantScope(t)
        scope.add_message(f"cust-{idx}", "api", "user", f"msg-from-{t}-{idx}")
        scope.create_ticket(f"cust-{idx}", "api", f"ticket-for-{t}-{idx}", "neutral")

    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(worker, range(30)))

    for t in tenants:
        tix = TenantScope(t).list_tickets(limit=100)
        assert len(tix) == 10
        assert all(row["tenant"] == t and f"ticket-for-{t}-" in row["summary"] for row in tix)
