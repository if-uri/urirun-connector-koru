# Author: Tom Sapletta · Part of the ifURI solution.
"""urirun-connector-koru — native koru:// URI surface over koru's closed-loop automation.

koru runs closed-loop automation (queue tickets → generate/fix → verify → done) but only
as a CLI/soak process — a node, flow, or reasoner could not compose it. This connector
serves it as ``koru://`` routes so the autonomy loop closes over URI: the reasoner finds
a capability blocked, and a ``koru://host/queue/command/next`` step drives koru to
generate the missing connector, exactly like urivision is served through ``urivision://``.

Built to URI_NATIVE_CONNECTOR_CHECKLIST: lazy imports, handlers never raise (urirun
envelope), the read-only doctor/queue query runs cheaply; the cycle/queue COMMAND routes
shell out to the koru CLI (isolated — koru is heavy and process-oriented).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any

import urirun

from . import _urirun_compat

CONNECTOR_ID = "koru"
conn = _urirun_compat.connector(CONNECTOR_ID, scheme="koru")

_PROJECT_ENV = "KORU_PROJECT"     # project root koru operates on
_BIN_ENV = "KORU_BIN"             # explicit koru executable


def _ok(**kw: Any) -> dict[str, Any]:
    return urirun.ok(connector=CONNECTOR_ID, **kw)


def _fail(msg: str, action: str, **extra: Any) -> dict[str, Any]:
    extra.pop("error", None)  # msg already becomes the envelope error; avoid a kwarg collision
    return urirun.fail(msg, connector=CONNECTOR_ID, action=action, **extra)


def _koru_bin() -> str | None:
    return os.environ.get(_BIN_ENV) or shutil.which("koru")


def _project(explicit: str = "") -> str:
    return explicit or os.environ.get(_PROJECT_ENV) or os.getcwd()


def _run_cli(args: list[str], timeout: float) -> dict[str, Any]:
    """Invoke the koru CLI, preferring JSON output. Returns {ok, returncode, data|stdout}."""
    binp = _koru_bin()
    if not binp:
        return {"ok": False, "error": "koru not found (set KORU_BIN or install koru)"}
    try:
        cp = subprocess.run([binp, *args], capture_output=True, text=True, timeout=timeout)  # noqa: S603
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
    out = cp.stdout or ""
    data: Any = None
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:  # noqa: BLE001 - not JSON; keep raw
        pass
    return {"ok": cp.returncode == 0, "returncode": cp.returncode,
            "data": data, "stdout": out[-2000:], "stderr": (cp.stderr or "")[-800:]}


@conn.handler("doctor/query/report", isolated=False,
              meta={"label": "koru doctor — closed-loop automation health for a project"})
def doctor_report(project: str = "") -> dict[str, Any]:
    """Run koru diagnostics on a project (in-process, read-only). The cheap gate before
    driving a cycle — is koru healthy here?"""
    proj = _project(project)
    try:
        from pathlib import Path
        from koru.doctor import run_diagnostics
        report = run_diagnostics(Path(proj))
        as_dict = report.to_dict() if hasattr(report, "to_dict") else {"report": str(report)}
        return _ok(action="koru-doctor", project=proj, report=as_dict)
    except Exception as exc:  # noqa: BLE001 - fall back to the CLI doctor
        r = _run_cli(["--doctor", "--project", proj, "--format", "json"], timeout=60)
        if r.get("ok") or r.get("data"):
            return _ok(action="koru-doctor", project=proj, report=r.get("data") or r.get("stdout"))
        return _fail(f"koru doctor failed: {exc}", "koru-doctor", cli=r)


@conn.handler("catalog/query/list", isolated=False,
              meta={"label": "koru capability/context catalog (what koru can do here)"})
def catalog_list(project: str = "") -> dict[str, Any]:
    """koru's own catalog — the capabilities/context it exposes for a project."""
    r = _run_cli(["--catalog", "--project", _project(project), "--format", "json"], timeout=45)
    if r.get("ok") or r.get("data"):
        return _ok(action="koru-catalog", catalog=r.get("data") or r.get("stdout"))
    return _fail(r.get("error") or "koru catalog failed", "koru-catalog", **r)


@conn.handler("queue/command/next", isolated=True,
              meta={"label": "Run ONE koru queue ticket (claim → generate/fix → verify → done)"})
def queue_next(project: str = "", actor: str = "urirun", dry_run: bool = False) -> dict[str, Any]:
    """Drive koru through a single queue ticket — the unit of autonomous work. This is what
    the reasoner triggers when a capability is blocked: koru claims a connector-generation
    ticket and produces it. Isolated (koru does real work, can be slow)."""
    args = ["--queue", "--project", _project(project), "--actor", actor, "--format", "json"]
    if dry_run:
        args.append("--dry-run")
    r = _run_cli(args, timeout=900)
    return _ok(action="koru-queue-next", dryRun=dry_run, **r) if (r.get("ok") or r.get("data")) \
        else _fail(r.get("error") or f"koru queue exited {r.get('returncode')}", "koru-queue-next", **r)


@conn.handler("cycle/command/run", isolated=True,
              meta={"label": "Run koru closed-loop cycles (bounded) over a project"})
def cycle_run(project: str = "", max_iterations: int = 1, dry_run: bool = False) -> dict[str, Any]:
    """Run bounded closed-loop cycles. Bounded by default (1) so a URI step is finite;
    a soak loop is a deliberate, separate operator choice."""
    args = ["--loop", "--max-iterations", str(int(max_iterations)),
            "--project", _project(project), "--format", "json"]
    if dry_run:
        args.append("--dry-run")
    r = _run_cli(args, timeout=1800)
    return _ok(action="koru-cycle", iterations=int(max_iterations), **r) if (r.get("ok") or r.get("data")) \
        else _fail(r.get("error") or f"koru cycle exited {r.get('returncode')}", "koru-cycle", **r)


def urirun_bindings() -> dict[str, Any]:
    return conn.bindings()

@conn.handler("koru://host/doctor/query/report", isolated=True, meta={"label": "Connector readiness report"})
def doctor() -> dict[str, Any]:
    """Return a safe, read-only connector readiness report for CI smoke tests."""
    return {
        "ok": True,
        "connector": CONNECTOR_ID,
        "version": _connector_version(),
        "status": "ready",
    }


def _connector_version() -> str:
    try:
        from importlib.metadata import version

        return version("urirun-connector-koru")
    except Exception:
        return "0.1.0"


def connector_manifest() -> dict[str, Any]:
    m = _urirun_compat.load_manifest(__package__) or {"id": CONNECTOR_ID}
    try:
        from urirun_connectors_toolkit.connector_sdk import manifest_routes
        m["routes"] = manifest_routes(urirun_bindings())
    except Exception:  # noqa: BLE001
        pass
    return m


def main(argv: list[str] | None = None) -> int:
    return conn.cli(argv, manifest_prose=_urirun_compat.load_manifest(__package__))


if __name__ == "__main__":
    raise SystemExit(main())
