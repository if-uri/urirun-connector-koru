# The koru:// surface: routes exposed, envelope never raises, CLI mocked (no real koru run).
from urirun_connector_koru import core


def test_bindings_expose_koru_routes():
    text = str(core.urirun_bindings())
    for route in ("doctor/query/report", "catalog/query/list", "queue/command/next", "cycle/command/run"):
        assert route in text


def test_queue_next_never_raises_without_koru(monkeypatch):
    monkeypatch.setattr(core, "_koru_bin", lambda: None)
    r = core.queue_next(project="/tmp/x")
    assert r["ok"] is False and "koru not found" in str(r).lower()


def test_queue_next_parses_cli_json(monkeypatch):
    monkeypatch.setattr(core, "_koru_bin", lambda: "/bin/true")
    import subprocess
    class CP: returncode=0; stdout='{"ticket":"T-1","status":"done"}'; stderr=""
    monkeypatch.setattr(core.subprocess, "run", lambda *a, **k: CP())
    r = core.queue_next(project="/tmp/x", actor="urirun")
    assert r["ok"] and r["data"]["ticket"] == "T-1" and r["action"] == "koru-queue-next"


def test_cycle_run_is_bounded(monkeypatch):
    seen = {}
    monkeypatch.setattr(core, "_koru_bin", lambda: "/bin/true")
    def fake_run(argv, **k):
        seen["argv"] = argv
        class CP: returncode=0; stdout="{}"; stderr=""
        return CP()
    monkeypatch.setattr(core.subprocess, "run", fake_run)
    core.cycle_run(project="/tmp/x", max_iterations=1)
    assert "--loop" in seen["argv"] and "--max-iterations" in seen["argv"]
