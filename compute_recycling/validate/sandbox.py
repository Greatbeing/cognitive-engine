"""Code-asset sandbox validation — stage 2.

An asset is only ``tested`` when its own oracle (the test file that pins its
behaviour) passes today in a clean sandbox. Validation is deliberately boring:
no model calls, no network, no third-party packages; only the Python standard
library and files copied from the source repository.

Pipeline for one asset:

1. materialise module + declared local dependencies + oracle test into a bundle;
2. run the oracle with a timeout;
3. self-heal missing local modules / data fixtures by copying them from the
   source repository (recorded in ``healed``), bounded to 24 rounds;
4. classify the outcome honestly: pass / fail / needs_fixtures / needs_deps /
   timeout / error;
5. return an evidence record with files and hashes, token cost (0) and timing.

``apply_evidence`` writes the lifecycle consequence: pass -> tested, anything
else -> retired (kept as a negative result, never deleted).
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ..extract.repo_scan import module_index

MAX_FIX_ROUNDS = 24
MAX_COPY_BYTES = 8 * 1024 * 1024
MAX_COPY_FILES = 400
_CODE_IGNORE = {".git", "__pycache__", "node_modules"}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _env() -> dict:
    env = {k: v for k, v in os.environ.items() if k.upper() not in (
        "CR_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "CE_API_KEY")}
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"})
    return env


def _run_test(sandbox: Path, test_rel: str, timeout: int) -> dict:
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, test_rel], cwd=str(sandbox), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=_env())
        out = (r.stdout or "") + (r.stderr or "")
        code, status = r.returncode, ("pass" if r.returncode == 0 else "fail")
    except subprocess.TimeoutExpired:
        out, code, status = "TIMEOUT", -1, "timeout"
    except Exception as e:  # pragma: no cover - harness failure
        out, code, status = repr(e), -1, "error"
    m = re.search(r"Ran (\d+) tests?", out)
    return {"status": status, "exit_code": code, "duration_s": round(time.time() - t0, 3),
            "tests_run": int(m.group(1)) if m else None,
            "failed_tests": re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)[:20],
            "output": out}


def run_oracle(bundle: str | Path, test_rel: str, timeout: int = 60) -> dict:
    """Run an oracle test in a bundle directory without any lifecycle side effects.

    Used by the recycling meter (``measure/code_rebuild.py``) to score generated
    implementations with the asset's original tests, and available to callers
    that want to check a bundle's oracle themselves.
    """
    res = _run_test(Path(bundle), test_rel, timeout)
    return {"status": res["status"], "exit_code": res["exit_code"], "duration_s": res["duration_s"],
            "tests_run": res["tests_run"], "failed_tests": res["failed_tests"],
            "output_tail": res["output"][-1500:]}


def _copy_one(src: Path, dest: Path) -> bool:
    if not src.exists():
        return False
    if src.is_dir():
        count = 0
        for p in src.rglob("*"):
            if not p.is_file() or any(x in p.parts for x in _CODE_IGNORE):
                continue
            if p.stat().st_size > MAX_COPY_BYTES or count >= MAX_COPY_FILES:
                continue
            target = dest / p.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            count += 1
        return count > 0
    if src.stat().st_size > MAX_COPY_BYTES:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    return True


def _rel_in_sandbox(raw: str, sandbox: Path) -> str | None:
    try:
        p = Path(raw)
        if not p.is_absolute():
            p = sandbox / p
        return str(p.resolve().relative_to(sandbox.resolve())).replace("\\", "/")
    except Exception:
        return None


def _materialize(repo: Path, asset: dict, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    impl = asset["implementation"]
    module_rel = impl["ref"]
    test_rel = asset["oracle"]["test"]
    rels = [module_rel] + list(impl.get("local_dependencies") or asset.get("dependencies") or [])
    seen = set()
    for rel in rels:
        rel = str(rel).replace("\\", "/")
        if rel in seen:
            continue
        seen.add(rel)
        src = repo / rel
        if src.is_dir():
            shutil.copytree(src, dest / rel, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        elif src.is_file():
            _copy_one(src, dest / rel)
        else:
            raise FileNotFoundError(f"asset dependency not found in repository: {rel}")
    if not _copy_one(repo / test_rel, dest / test_rel):
        raise FileNotFoundError(f"oracle test not found in repository: {test_rel}")


def _manifest(dest: Path, module_rel: str, test_rel: str) -> list[dict]:
    out = []
    for p in sorted(dest.rglob("*")):
        if not p.is_file() or any(x in p.parts for x in _CODE_IGNORE) or p.suffix == ".pyc":
            continue
        rel = str(p.relative_to(dest)).replace("\\", "/")
        role = "module" if rel == module_rel else ("test" if rel == test_rel else ("dependency" if p.suffix == ".py" else "fixture"))
        out.append({"path": rel, "sha256": _sha256_file(p), "bytes": p.stat().st_size, "role": role})
    return out


def _heal_from_output(out: str, repo: Path, dest: Path, idx: dict[str, Path], fixed: list[str]) -> None:
    if "FileNotFoundError" in out:
        for raw in re.findall(r"FileNotFoundError:[^\n]*?'([^'\n]+)'", out):
            rel = _rel_in_sandbox(raw, dest)
            if not rel:
                continue
            src = repo / rel
            if src.exists() and not (dest / rel).exists() and _copy_one(src, dest / rel):
                fixed.append(rel)
    if "ModuleNotFoundError" in out:
        for raw in re.findall(r"No module named '([^']+)'", out):
            p = idx.get(raw.split(".")[0])
            if p is None:
                continue
            rel = str(p.relative_to(repo)).replace("\\", "/")
            if p.name == "__init__.py":
                pkg_rel = str(p.parent.relative_to(repo)).replace("\\", "/")
                if not (dest / pkg_rel).exists() and _copy_one(p.parent, dest / pkg_rel):
                    fixed.append(pkg_rel)
            elif not (dest / rel).exists() and _copy_one(p, dest / rel):
                fixed.append(rel)


def validate_code_asset(asset: dict, repo_root: str | Path | None = None, bundle_dir: str | Path | None = None,
                        timeout: int = 60) -> dict:
    """Run a code asset's own tests in isolation and return an evidence record.

    * ``repo_root`` given: (re)materialise the asset from the source repository
      into ``bundle_dir/<id>`` (or a temporary directory) and self-heal missing
      local modules / fixtures during a bounded number of rounds.
    * ``repo_root`` omitted, ``bundle_dir`` given: re-run the existing bundle
      after checking that the module still matches ``implementation.sha256``.

    This function does not mutate the asset; call ``apply_evidence(asset, ev)``
    to write the lifecycle result.
    """
    impl = asset.get("implementation") or {}
    if impl.get("type") != "code":
        raise ValueError(f"not a code asset: implementation.type={impl.get('type')!r}")
    oracle = asset.get("oracle") or {}
    module_rel = impl.get("ref")
    test_rel = oracle.get("test") or (asset.get("provenance") or {}).get("test")
    if not module_rel or not test_rel:
        raise ValueError("code asset needs implementation.ref and oracle.test")
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", asset.get("id", "asset"))
    repo = Path(repo_root).resolve() if repo_root is not None else None
    attempts: list[dict] = []
    temp = None

    if repo is not None:
        if bundle_dir is not None:
            dest = Path(bundle_dir) / safe
        else:
            temp = tempfile.TemporaryDirectory(prefix="cr-code-")
            dest = Path(temp.name) / safe
        _materialize(repo, asset, dest)
        idx = module_index(repo)
        res = None
        for rnd in range(1, MAX_FIX_ROUNDS + 1):
            res = _run_test(dest, test_rel, timeout)
            out = res["output"]
            if res["status"] == "pass":
                attempts.append({"round": rnd, "status": "pass", "duration_s": res["duration_s"], "healed": []})
                break
            if res["status"] == "timeout":
                attempts.append({"round": rnd, "status": "timeout", "duration_s": res["duration_s"], "healed": []})
                break
            fixed: list[str] = []
            _heal_from_output(out, repo, dest, idx, fixed)
            attempts.append({"round": rnd, "status": res["status"], "duration_s": res["duration_s"], "healed": fixed})
            if not fixed:
                break
        raw = res["status"] if res else "error"
        output = res["output"] if res else ""
        if raw == "fail":
            if "ModuleNotFoundError" in output:
                raw = "needs_deps"
            elif "FileNotFoundError" in output:
                raw = "needs_fixtures"
    elif bundle_dir is not None:
        dest = Path(bundle_dir) / safe
        if not dest.exists():
            raise ValueError("repo_root is required: the bundle does not exist yet")
        body = dest / module_rel
        if impl.get("sha256") and body.is_file() and _sha256_file(body) != impl["sha256"]:
            raise ValueError("integrity failure: module no longer matches implementation.sha256")
        res = _run_test(dest, test_rel, timeout)
        raw = res["status"]
        output = res["output"]
        if raw == "fail":
            if "ModuleNotFoundError" in output:
                raw = "needs_deps"
            elif "FileNotFoundError" in output:
                raw = "needs_fixtures"
        attempts.append({"round": 1, "status": raw, "duration_s": res["duration_s"], "healed": []})
        attempts[0]["status"] = raw
    else:
        raise ValueError("repo_root or bundle_dir is required")

    files = _manifest(dest, module_rel, test_rel)
    evidence = {
        "asset": asset.get("id"), "status": raw,
        "oracle": oracle.get("method") or "unit-tests",
        "tokens": 0, "cost": {"tokens": 0, "requests": 0},
        "duration_s": round(sum(a["duration_s"] for a in attempts), 3),
        "tests_run": res["tests_run"] if res else None,
        "failed_tests": res["failed_tests"] if res else [],
        "exit_code": res["exit_code"] if res else -1,
        "ran_at": _now(), "timeout_s": timeout,
        "attempts": attempts,
        "healed": [h for a in attempts for h in a.get("healed", [])],
        "files": files,
        "output_tail": output[-1500:],
    }
    if bundle_dir is not None:
        evidence["bundle"] = str(dest)
    if temp is not None:
        temp.cleanup()
    return evidence


def apply_evidence(asset: dict, evidence: dict) -> dict:
    """Record an evidence run on the asset: pass -> tested; anything else -> retired."""
    validation = asset.setdefault("validation", {})
    validation["last_run"] = evidence.get("ran_at", "")
    validation["method"] = validation.get("method") or evidence.get("oracle", "unit-tests")
    validation.setdefault("evidence_refs", [])
    ref = f"{asset.get('id')}@{evidence.get('ran_at')}:{evidence.get('status')}"
    validation["evidence_refs"] = (validation["evidence_refs"] + [ref])[-12:]
    validation["last_result"] = {
        "status": evidence.get("status"), "duration_s": evidence.get("duration_s"),
        "tests_run": evidence.get("tests_run"), "failed_tests": evidence.get("failed_tests", []),
        "tokens": evidence.get("tokens", 0), "healed": evidence.get("healed", []),
    }
    if evidence.get("status") == "pass":
        if asset.get("lifecycle") in (None, "proposed", "candidate", "draft"):
            asset["lifecycle"] = "tested"
    else:
        asset["lifecycle"] = "retired"
        asset.setdefault("negative_results", []).append({
            "reason": evidence.get("status"), "at": evidence.get("ran_at"),
            "failed_tests": evidence.get("failed_tests", []),
            "detail": (evidence.get("output_tail") or "")[-400:],
        })
    return asset
