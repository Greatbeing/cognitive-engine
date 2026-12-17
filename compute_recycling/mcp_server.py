"""Minimal MCP (Model Context Protocol) stdio server for verified code assets.

Transport: newline-delimited JSON-RPC 2.0 on stdin/stdout. No third-party dependencies.
Data source: the output directory of ``cr code-build`` (``code-assets.json`` + ``bundles/``).

Tools:
  recycle_search  find tested code assets by capability keywords (default: tested only)
  recycle_get     full IAS record: interface, invariants, oracle, provenance, licence
  recycle_verify  re-run the asset's own oracle on its stored bundle; updates lifecycle
  recycle_stats   registry summary (tested / retired / tests / lines / tokens=0)

The server never invents trust: tests decide whether an asset stays ``tested`` or
becomes ``retired``. The consumer model never grades itself.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from . import __version__
from .validate.sandbox import apply_evidence, validate_code_asset

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "recycle_search",
        "description": ("Search a local registry of verified code assets extracted from historical repositories. "
                        "Returns asset ids, paths, test/invariant counts and purpose. Defaults to assets whose own "
                        "tests passed today (lifecycle=tested). Follow with recycle_get and recycle_verify."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Capability keywords, e.g. 'score calibration', 'module name'."},
                "lifecycle": {"type": "string", "enum": ["tested", "retired", "all"], "default": "tested",
                              "description": "Which lifecycle to include; default tested (safe for inheritance)."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "recycle_get",
        "description": ("Get the full IAS v0.1 record of a code asset: purpose, public entrypoints, invariants pinned "
                        "by its oracle tests, verification evidence, provenance, licence and bundle location."),
        "inputSchema": {"type": "object", "properties": {
            "id": {"type": "string", "description": "Asset id, name, or '<repo>/<path>'."}}, "required": ["id"]},
    },
    {
        "name": "recycle_verify",
        "description": ("Re-run a code asset's own original test suite on its stored bundle, check the module hash, "
                        "record the result and update the lifecycle (pass keeps tested; failure retires it)."),
        "inputSchema": {"type": "object", "properties": {
            "id": {"type": "string", "description": "Asset id, name, or '<repo>/<path>'."}}, "required": ["id"]},
    },
    {
        "name": "recycle_stats",
        "description": "Summarise the code-asset registry: tested / retired counts, tests pinned, lines, verification token cost.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _text(text: str, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


class CodeAssetStore:
    """Loads a ``cr code-build`` output directory and persists verification outcomes."""

    def __init__(self, assets_dir: str | Path):
        self.root = Path(assets_dir)
        self.path = self.root / "code-assets.json"
        self.bundles = self.root / "bundles"
        if not self.path.exists():
            raise FileNotFoundError(f"{self.path} not found — run `cr code-build <repo> --out {self.root}` first")
        self.data = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(self.data, dict) or not isinstance(self.data.get("assets"), list):
            raise ValueError(f"{self.path} is not a code-assets registry")

    @property
    def assets(self) -> list[dict]:
        return self.data["assets"]

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def get(self, ref: str) -> dict | None:
        if not ref:
            return None
        for a in self.assets:
            repo = (a.get("provenance") or {}).get("repo", "")
            path = (a.get("implementation") or {}).get("ref", "")
            if ref in (a.get("id"), a.get("name"), f"{repo}/{path}"):
                return a
        return None

    def search(self, query: str, lifecycle: str = "tested", limit: int = 10) -> list[dict]:
        terms = [t for t in (query or "").lower().split() if t]
        out = []
        for a in self.assets:
            lc = a.get("lifecycle", "candidate")
            if lifecycle not in ("all", None) and lc != lifecycle:
                continue
            repo = (a.get("provenance") or {}).get("repo", "")
            impl = a.get("implementation") or {}
            oracle = a.get("oracle") or {}
            title = f"{repo}/{impl.get('ref', '')}".lower()
            body = " ".join([
                a.get("id", ""), a.get("name", ""), a.get("purpose", ""),
                str((a.get("capability") or {}).get("summary", "")),
                impl.get("ref", ""),
                " ".join(str(e.get("name", "")) + " " + str(e.get("signature", "")) + " " + str(e.get("doc", ""))
                         for e in impl.get("entrypoints", [])),
                " ".join(oracle.get("tests", []) or []),
                " ".join(str(i.get("test", "")) + " " + str(i.get("doc", "")) + " " + " ".join(i.get("pins", []))
                         for i in (oracle.get("invariants") or [])),
            ]).lower()
            if terms:
                score = 0
                ok = True
                for t in terms:
                    s = 6 * (title + " " + str(a.get("name", "")).lower()).count(t) + body.count(t)
                    if s == 0:
                        ok = False
                        break
                    score += s
                if not ok:
                    continue
            else:
                score = 0
            score += 5 if lc == "tested" else 0
            out.append((score, a))
        out.sort(key=lambda x: (-x[0], x[1].get("id", "")))
        return [a for _, a in out[:max(1, min(int(limit), 50))]]

    def stats(self) -> dict:
        tested = [a for a in self.assets if a.get("lifecycle") == "tested"]
        return {
            "total": len(self.assets),
            "tested": len(tested),
            "retired": len(self.assets) - len(tested),
            "tests_pinned": sum((a.get("oracle") or {}).get("n_tests") or 0 for a in tested),
            "loc": sum((a.get("implementation") or {}).get("loc") or 0 for a in tested),
            "repos": sorted({(a.get("provenance") or {}).get("repo", "") for a in self.assets if (a.get("provenance") or {}).get("repo")}),
            "verify_tokens": 0,
        }

    def verify(self, ref: str, timeout: int = 90) -> dict:
        a = self.get(ref)
        if a is None:
            raise KeyError(f"unknown asset: {ref!r}")
        ev = validate_code_asset(a, bundle_dir=self.bundles, timeout=timeout)
        apply_evidence(a, ev)
        self.save()
        return {"asset": a, "evidence": ev}


class McpServer:
    def __init__(self, assets_dir: str | Path):
        self.store = CodeAssetStore(assets_dir)

    # ------------------------------------------------------------------ tools
    def _call(self, name: str, args: dict) -> dict:
        args = args or {}
        try:
            if name == "recycle_search":
                query = str(args.get("query") or "")
                lifecycle = str(args.get("lifecycle") or "tested")
                limit = int(args.get("limit") or 10)
                recs = self.store.search(query, lifecycle=lifecycle, limit=limit)
                if not recs:
                    return _text(f"No asset matched {query!r} (lifecycle={lifecycle}). Try broader keywords or lifecycle='all'.")
                lines = []
                for a in recs:
                    impl = a.get("implementation") or {}
                    oracle = a.get("oracle") or {}
                    repo = (a.get("provenance") or {}).get("repo", "")
                    lines.append(f"- {a.get('id')} | {a.get('lifecycle')} | {repo}/{impl.get('ref')} | "
                                 f"tests={(oracle.get('n_tests'))} invariants={len(oracle.get('invariants') or [])} | "
                                 f"loc={impl.get('loc')} | {(a.get('purpose') or '')[:140]}")
                return _text(f"{len(recs)} asset(s) matched {query!r} (lifecycle={lifecycle}):\n" + "\n".join(lines)
                             + "\n\nCall recycle_get with an id to see entrypoints, invariants and provenance; "
                               "call recycle_verify to re-run its original tests before relying on it.")
            if name == "recycle_get":
                a = self.store.get(str(args.get("id") or ""))
                if a is None:
                    return _text(f"Unknown asset: {args.get('id')!r}", is_error=True)
                return _text(json.dumps(a, ensure_ascii=False, indent=1))
            if name == "recycle_verify":
                ref = str(args.get("id") or "")
                if self.store.get(ref) is None:
                    return _text(f"Unknown asset: {ref!r}", is_error=True)
                try:
                    res = self.store.verify(ref)
                except Exception as e:
                    return _text(f"Verification could not run: {e!r}", is_error=True)
                a, ev = res["asset"], res["evidence"]
                lr = (a.get("validation") or {}).get("last_result") or {}
                return _text(json.dumps({"id": a.get("id"), "lifecycle": a.get("lifecycle"),
                                         "status": ev.get("status"), "duration_s": ev.get("duration_s"),
                                         "tests_run": ev.get("tests_run"), "failed_tests": ev.get("failed_tests", []),
                                         "tokens": ev.get("tokens", 0), "ran_at": ev.get("ran_at"),
                                         "note": "verified today" if ev.get("status") == "pass" else "retired after failed re-verification (kept as negative result)"},
                                        ensure_ascii=False), is_error=ev.get("status") != "pass")
            if name == "recycle_stats":
                return _text(json.dumps(self.store.stats(), ensure_ascii=False, indent=1))
        except Exception as e:
            return _text(f"Tool error: {e!r}", is_error=True)
        return _text(f"Unknown tool: {name!r}", is_error=True)

    # ------------------------------------------------------------------ jsonrpc
    def handle(self, msg: dict) -> dict | None:
        if not isinstance(msg, dict):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        method = msg.get("method")
        mid = msg.get("id")
        if method == "initialize":
            result = {"protocolVersion": (msg.get("params") or {}).get("protocolVersion") or PROTOCOL_VERSION,
                      "capabilities": {"tools": {"listChanged": False}},
                      "serverInfo": {"name": "compute-recycling", "version": __version__}}
        elif method == "notifications/initialized":
            return None
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            p = msg.get("params") or {}
            result = self._call(p.get("name"), p.get("arguments") or {})
        else:
            if "id" not in msg:
                return None
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        if "id" not in msg:
            return None
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def run(self, stdin=None, stdout=None) -> int:
        stdin = stdin or sys.stdin
        stdout = stdout or sys.stdout
        for raw in stdin:
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except Exception:
                resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            else:
                try:
                    resp = self.handle(msg)
                except Exception as e:  # never crash the server on a bad call
                    resp = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": repr(e)}}
            if resp is not None:
                stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                stdout.flush()
        return 0


def run_stdio(assets_dir: str | Path) -> int:
    return McpServer(assets_dir).run()
