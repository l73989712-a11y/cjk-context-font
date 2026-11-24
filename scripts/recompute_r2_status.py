"""Recompute R2 quality statuses without changing the original evidence.

This intentionally consumes JSON only. It does not revisit public pages or
rewrite files under the R2 worktree.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "e2e"))
from r2_quality_harness import public_quality  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="R2 public-quality.json or a directory containing JSON evidence")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--head", default="unknown")
    args = parser.parse_args()

    source = args.source
    sources = sorted(source.rglob("public-quality.json")) if source.is_dir() else [source]
    sources = [item for item in sources if item.exists()]
    if not sources:
        raise SystemExit(f"no JSON evidence found under {args.source}")
    records = []
    for item_source in sources:
        raw = json.loads(item_source.read_text(encoding="utf-8"))
        raw_records = raw.get("results", []) if "results" in raw else [raw]
        for record in raw_records:
            item = dict(record)
            item["source"] = str(item_source)
            item["recomputedQuality"] = public_quality(record)
            records.append(item)
    rewritten = {"results": records}
    rewritten["recompute"] = {
        "ruleVersion": "r3.1-strict-quality-gates-v1",
        "source": str(args.source),
        "gitHead": args.head,
        "originalPreserved": True,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rewritten, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
