"""CLI entrypoint for agent-handoff-contract-linter."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import ContractError, HandoffBrief, lint_handoff_batch, lint_handoff_brief


def _demo_briefs() -> List[HandoffBrief]:
    good_a = HandoffBrief(
        agent_role="Auth Implementer",
        input_paths=("specs/auth_v2.md", "src/auth/jwt.py"),
        writable_paths=("src/auth/jwt.py", "tests/test_jwt.py"),
        acceptance_criteria=("Run python -m unittest tests/test_jwt.py with exit code 0",),
        timeout_seconds=300,
        max_tokens_budget=60000,
        forbidden_actions=("Do not touch .env or push git commits",),
    )
    bad_b = HandoffBrief(
        agent_role="Vague Helper",
        input_paths=("see earlier files",),
        writable_paths=("*", "src/auth/"),
        acceptance_criteria=("Make it good",),
        timeout_seconds=None,
        max_tokens_budget=None,
        forbidden_actions=(),
    )
    return [good_a, bad_b]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-handoff-contract-linter",
        description="Lint subagent delegation briefs for input paths, acceptance criteria, write scope, budgets, and scope conflicts.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in single + batch handoff contract lint demo")
    parser.add_argument("--input", type=str, help="Path to Markdown brief or JSON {brief} / {briefs: [...]}")
    args = parser.parse_args(argv)

    try:
        if args.demo:
            briefs = _demo_briefs()
            batch = lint_handoff_batch(briefs)
            print(json.dumps({"demo": True, "batch": batch.to_dict()}, indent=2))
            return 0

        if not args.input:
            parser.error("Provide --input <brief.md|brief.json> or --demo")

        p = Path(args.input)
        if p.suffix.lower() == ".json":
            raw = json.loads(p.read_text(encoding="utf-8"))
            if "briefs" in raw:
                rep: Any = lint_handoff_batch(raw["briefs"])
            else:
                rep = lint_handoff_brief(raw.get("brief", raw))
        else:
            rep = lint_handoff_brief(p.read_text(encoding="utf-8"))
    except (OSError, KeyError, ValueError, json.JSONDecodeError, ContractError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(rep.to_dict(), indent=2))
    return 0 if rep.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
