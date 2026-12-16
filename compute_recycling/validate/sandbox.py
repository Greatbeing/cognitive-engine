"""Code-asset sandbox validation — stage 2.

Planned: run a code asset's own tests in isolation (no network,
resource limits, secret scan) and record evidence. Prompt/skill
assets are validated today by evaluation.py + runtime.py; this module
exists so the four-engine layout is complete and the gap is explicit,
not hidden.
"""
from __future__ import annotations


def validate_code_asset(asset: dict) -> dict:
    return {"asset": asset.get("id"), "status": "not_implemented",
            "note": "code-asset sandbox validation lands in stage 2; "
                    "no evidence is claimed until it runs"}
