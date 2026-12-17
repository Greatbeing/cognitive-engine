"""Generic repository scanner — stage 2 (code assets).

Two entry points:

* ``inventory(root)`` — the stage-1 file/extension counter, kept as a quick look.
* ``scan_repo(root, owner)`` — AST-only discovery of **code assets**: a module
  that has its own executable oracle (a stdlib-only test file that imports it),
  a public interface, and a bounded local dependency closure. Each candidate is
  an IAS v0.1 record (``kind: code``, ``lifecycle: candidate``) — extraction
  never promotes: only sandbox validation decides whether it is ``tested``.

No model calls, no code execution and no network. Everything is deterministic.
"""
from __future__ import annotations

import ast
import hashlib
import re
import subprocess
import sys
import time
from pathlib import Path

SKIP = {".git", "__pycache__", "node_modules", ".venv", "venv", "runs", "build", "dist",
        ".pytest_cache", ".mypy_cache", ".tox", ".ruff_cache", "site-packages", ".next"}
STDLIB = set(sys.stdlib_module_names) | {"__future__"}
IGNORE_DIRS = SKIP
MAX_LOC = 1200
MAX_CLOSURE = 20
MAX_CLOSURE_LOC = 6000

LICENSE_PATTERNS = [
    (r"MIT LICENSE|PERMISSION IS HEREBY GRANTED, FREE OF CHARGE", "MIT"),
    (r"APACHE LICENSE|LICENSED UNDER THE APACHE LICENSE", "Apache-2.0"),
    (r"GNU AFFERO GENERAL PUBLIC LICENSE", "AGPL-3.0"),
    (r"GNU LESSER GENERAL PUBLIC LICENSE", "LGPL"),
    (r"GNU GENERAL PUBLIC LICENSE", "GPL"),
    (r"BSD 3-CLAUSE|REDISTRIBUTION AND USE IN SOURCE AND BINARY FORMS", "BSD"),
    (r"MOZILLA PUBLIC LICENSE", "MPL-2.0"),
    (r"ISC LICENSE", "ISC"),
    (r"THE UNLICENSE|THIS IS FREE AND UNENCUMBERED SOFTWARE", "Unlicense"),
]
PERMISSIVE = {"MIT", "Apache-2.0", "BSD", "ISC", "MPL-2.0", "Unlicense"}


def inventory(root: str | Path) -> dict:
    root = Path(root)
    files = [p for p in root.rglob("*") if p.is_file()
             and not any(part in SKIP for part in p.parts)]
    by_ext: dict[str, int] = {}
    for p in files:
        by_ext[p.suffix or "(none)"] = by_ext.get(p.suffix or "(none)", 0) + 1
    return {"root": str(root), "files": len(files), "by_extension": by_ext,
            "status": "inventory only; capability extraction is stage 2"}


# ------------------------------------------------------------ static facts
def _git(repo: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=15).stdout.strip()
    except Exception:
        return ""


def detect_license(repo: Path) -> str:
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "COPYING.md"):
        p = repo / name
        if p.is_file():
            head = p.read_text(encoding="utf-8", errors="replace")[:4000].upper()
            for pat, lic in LICENSE_PATTERNS:
                if re.search(pat, head):
                    return lic
            return "custom"
    return "NONE"


def _ignored(path: Path, root: Path) -> bool:
    return any(part in IGNORE_DIRS for part in path.relative_to(root).parts)


def parse_imports(tree: ast.AST) -> set[str]:
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            out.add(node.module.split(".")[0])
    return out


def _signature(node, src: str) -> str:
    seg = ast.get_source_segment(src, node) or ""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        m = re.match(r"\s*((?:async\s+)?def\s+\w+\s*\(.*?\))\s*(?:->[^:]+)?\s*:", seg, re.S)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip()
    return re.sub(r"\s+", " ", seg.split("\n", 1)[0].split("#")[0]).strip().rstrip(":")


def module_facts(path: Path) -> dict | None:
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except Exception:
        return None
    imports = parse_imports(tree)
    public = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
            public.append({"name": node.name, "signature": _signature(node, src),
                           "doc": (ast.get_docstring(node) or "").strip(),
                           "kind": "class" if isinstance(node, ast.ClassDef) else "function"})
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size, "loc": len([l for l in src.splitlines() if l.strip()]),
            "module_doc": (ast.get_docstring(tree) or "").strip(),
            "imports": sorted(imports), "public": public}


def test_facts(path: Path) -> dict | None:
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except Exception:
        return None
    tests, invariants = [], []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            tests.append(n.name)
            pins = []
            for sub in ast.walk(n):
                if isinstance(sub, ast.Assert):
                    seg = ast.unparse(sub) if hasattr(ast, "unparse") else ""
                    if seg:
                        pins.append(seg[:300])
                elif (isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
                      and sub.func.attr.startswith("assert")):
                    seg = ast.unparse(sub) if hasattr(ast, "unparse") else ""
                    if seg:
                        pins.append(re.sub(r"\s+", " ", seg)[:300])
            if pins:
                invariants.append({"test": n.name, "doc": (ast.get_docstring(n) or "").strip()[:300],
                                   "pins": pins[:6]})
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "loc": len(src.splitlines()), "n_tests": len(tests), "tests": tests, "invariants": invariants}


def module_index(repo: Path) -> dict[str, Path]:
    """Top-level importable module name -> file. Test files are not modules."""
    cands: dict[str, list[Path]] = {}
    for p in repo.rglob("*.py"):
        if _ignored(p, repo):
            continue
        if len(p.relative_to(repo).parts) > 3:
            continue
        name = p.parent.name if p.name == "__init__.py" else p.stem
        if name.startswith("test_") or name.endswith("_test") or name == "conftest":
            continue
        cands.setdefault(name, []).append(p)
    out = {}
    for name, paths in cands.items():
        paths.sort(key=lambda q: (len(q.relative_to(repo).parts), len(str(q))))
        out[name] = paths[0]
    return out


def closure_of(module_name: str, idx: dict[str, Path]) -> list[Path]:
    seen: set[str] = set()
    order: list[Path] = []
    stack = [module_name]
    while stack:
        name = stack.pop()
        if name in seen or name not in idx:
            continue
        seen.add(name)
        p = idx[name]
        order.append(p)
        if p.name == "__init__.py":
            continue
        mf = module_facts(p)
        if mf:
            stack.extend(i for i in mf["imports"] if i in idx and i not in seen)
    return order


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "x"


def _asset_id(owner: str, repo: str, module_rel: str) -> str:
    stem = module_rel[:-3] if module_rel.endswith(".py") else module_rel
    parts = [_slug(owner), _slug(repo)] + [_slug(p) for p in stem.split("/") if p]
    return "gh." + ".".join(parts)


# ------------------------------------------------------------ IAS candidates
def scan_repo(root: str | Path, owner: str = "local", family: str = "code-assets") -> list[dict]:
    """Return IAS v0.1 candidate assets (kind=code) discovered in one repository."""
    repo = Path(root).resolve()
    idx = module_index(repo)
    if not idx:
        return []
    license_name = detect_license(repo)
    commit = _git(repo, "rev-parse", "HEAD")
    remote = _git(repo, "remote", "get-url", "origin")
    per_module: dict[str, list[tuple]] = {}
    for t in sorted(repo.rglob("*.py")):
        if _ignored(t, repo) or not (t.name.startswith("test_") or t.name.endswith("_test.py")):
            continue
        tf = test_facts(t)
        if not tf or tf["n_tests"] < 2:
            continue
        try:
            tree = ast.parse(t.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        imports = parse_imports(tree)
        if any(i not in STDLIB and i not in idx for i in imports):
            continue  # needs third-party packages: out of scope for the stdlib sandbox
        locals_ = sorted(i for i in imports if i in idx)
        if not locals_ or len(locals_) > 4:
            continue
        for m in locals_:
            others = [x for x in locals_ if x != m]
            per_module.setdefault(m, []).append((len(others), -tf["n_tests"], str(t), t, tf))

    out = []
    for m, entries in per_module.items():
        entries.sort(key=lambda e: (e[0], e[1], e[2]))
        _, _, _, t, tf = entries[0]
        mp = idx[m]
        mf = module_facts(mp)
        if not mf or not mf["public"]:
            continue
        third = [i for i in mf["imports"] if i not in STDLIB and i not in idx]
        if third:
            continue
        if not (12 <= mf["loc"] <= MAX_LOC):
            continue
        deps = closure_of(m, idx)
        if len(deps) > MAX_CLOSURE:
            continue
        if sum((module_facts(d) or {"loc": 0})["loc"] for d in deps) > MAX_CLOSURE_LOC:
            continue
        local_deps = [d for d in deps if d != mp]
        rel = lambda p: str(p.relative_to(repo)).replace("\\", "/")  # noqa: E731
        module_rel, test_rel = rel(mp), rel(t)
        summary = next((ln.strip() for ln in (mf["module_doc"] or "").splitlines() if ln.strip()), "")
        if not summary:
            summary = f"Reusable Python module {module_rel}, pinned by its own test suite."
        reasons = [f"own tests: {tf['n_tests']}", f"public entrypoints: {len(mf['public'])}"]
        if not local_deps:
            reasons.append("stdlib-only, no local dependencies")
        else:
            reasons.append(f"local dependencies: {len(local_deps)}")
        if mf["module_doc"]:
            reasons.append("has module docs")
        if entries[0][0] == 0:
            reasons.append("test imports only this module")
        score = 50 + min(tf["n_tests"], 25) + (8 if mf["module_doc"] else 0) + (12 if not local_deps else 0) + (5 if mf["loc"] <= 300 else 0)
        asset = {
            "ias_version": "0.1",
            "id": _asset_id(owner, repo.name, module_rel),
            "name": Path(module_rel).stem,
            "version": "0.1.0",
            "purpose": summary[:600],
            "family": family,
            "kind": "code",
            "domain": "code",
            "tags": ["code-asset", f"repo:{repo.name}", "language:python"],
            "trigger_conditions": [f"需要 {module_rel} 提供的已定义行为，且可用其原测试作为外部预言机"],
            "capability": {
                "summary": summary[:600],
                "trigger_conditions": [f"任务需要复用 {repo.name}/{module_rel}，而不是从零实现"],
            },
            "implementation": {
                "type": "code", "ref": module_rel, "language": "python",
                "sha256": mf["sha256"], "loc": mf["loc"],
                "entrypoints": mf["public"], "imports": mf["imports"],
                "local_dependencies": [rel(d) for d in local_deps],
            },
            "oracle": {
                "test": test_rel, "n_tests": tf["n_tests"], "tests": tf["tests"][:60],
                "invariants": [{"test": i["test"], "doc": i["doc"], "pins": i["pins"]}
                               for i in tf["invariants"][:30]],
            },
            "validation": {"method": "unit-tests", "criteria": tf["tests"][:30],
                           "last_run": "", "evidence_refs": []},
            "lifecycle": "candidate",
            "provenance": {
                "source": "repository",
                "source_ref": f"{repo.name}@{commit[:12]}" if commit else repo.name,
                "source_version": commit, "license": license_name,
                "license_reuse_ok": license_name in PERMISSIVE,
                "repo": repo.name, "remote": remote, "commit": commit,
                "path": module_rel, "test": test_rel,
            },
            "dependencies": [rel(d) for d in local_deps],
            "extraction": {"score": score, "reasons": reasons, "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")},
        }
        out.append(asset)
    out.sort(key=lambda a: (-a["extraction"]["score"], a["id"]))
    return out
