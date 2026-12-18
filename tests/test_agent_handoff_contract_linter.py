"""Unit tests for agent-handoff-contract-linter."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from agent_handoff_contract_linter import (
    ContractError,
    HandoffBrief,
    lint_handoff_batch,
    lint_handoff_brief,
    parse_markdown_brief,
)
from agent_handoff_contract_linter.cli import main as cli_main


class TestAgentHandoffContractLinter(unittest.TestCase):
    def test_valid_contract_passes_with_full_score(self) -> None:
        brief = HandoffBrief(
            agent_role="Parser Author",
            input_paths=("docs/spec.md", "pkg/parser.py"),
            writable_paths=("pkg/parser.py", "tests/test_parser.py"),
            acceptance_criteria=("Run python -m unittest tests/test_parser.py with exit code 0",),
            timeout_seconds=240,
            max_tokens_budget=50000,
            forbidden_actions=("Do not modify production configs or run git push",),
        )
        rep = lint_handoff_brief(brief)
        self.assertTrue(rep.valid)
        self.assertEqual(rep.score, 100)

    def test_flags_vague_criteria_wildcard_write_and_protected_path(self) -> None:
        brief = HandoffBrief(
            agent_role="Fixer",
            input_paths=("see earlier",),
            writable_paths=("*", ".env.local"),
            acceptance_criteria=("Make it good",),
            timeout_seconds=0,
            max_tokens_budget=-5,
            forbidden_actions=(),
        )
        rep = lint_handoff_brief(brief)
        self.assertFalse(rep.valid)
        codes = {f.code for f in rep.findings}
        self.assertIn("VAGUE_INPUT_PATH", codes)
        self.assertIn("UNBOUNDED_WRITABLE_SCOPE", codes)
        self.assertIn("PROTECTED_PATH_IN_WRITE_SCOPE", codes)
        self.assertIn("VAGUE_ACCEPTANCE_CRITERIA", codes)
        self.assertIn("MISSING_OR_INVALID_TIMEOUT", codes)
        self.assertIn("MISSING_OR_INVALID_BUDGET", codes)
        self.assertIn("MISSING_FORBIDDEN_BOUNDARIES", codes)

    def test_markdown_brief_parser_extracts_all_sections(self) -> None:
        md = """# Role: Storage Builder
## Inputs
- specs/storage.md
- src/store.py

## Writable Scope
- src/store.py
- tests/test_store.py

## Acceptance Criteria
- python -m unittest tests/test_store.py passes with exit code 0

Timeout: 180
Budget: 30000

## Forbidden Actions
- Never access .env or run destructive rm commands
"""
        brief = parse_markdown_brief(md)
        self.assertEqual(brief.agent_role, "Storage Builder")
        self.assertEqual(brief.timeout_seconds, 180)
        self.assertEqual(brief.max_tokens_budget, 30000)
        rep = lint_handoff_brief(brief)
        self.assertTrue(rep.valid)

    def test_batch_detects_parallel_write_scope_collisions(self) -> None:
        b1 = HandoffBrief(
            agent_role="Worker A",
            input_paths=("a.py",),
            writable_paths=("src/shared/",),
            acceptance_criteria=("Tests pass with exit code 0",),
            timeout_seconds=120,
            max_tokens_budget=20000,
            forbidden_actions=("No git push",),
        )
        b2 = HandoffBrief(
            agent_role="Worker B",
            input_paths=("b.py",),
            writable_paths=("src/shared/utils.py",),
            acceptance_criteria=("Tests pass with exit code 0",),
            timeout_seconds=120,
            max_tokens_budget=20000,
            forbidden_actions=("No git push",),
        )
        batch = lint_handoff_batch([b1, b2])
        self.assertFalse(batch.valid)
        self.assertEqual(len(batch.scope_conflicts), 1)
        self.assertEqual(batch.scope_conflicts[0].agent_a, "Worker A")

    def test_empty_brief_raises_contract_error(self) -> None:
        with self.assertRaises(ContractError):
            parse_markdown_brief("   ")
        with self.assertRaises(ContractError):
            lint_handoff_batch([])

    def test_cli_demo_and_input(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["--demo"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["demo"])
        self.assertFalse(parsed["batch"]["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "brief.json"
            p.write_text(
                json.dumps(
                    {
                        "agent_role": "CLI Tester",
                        "input_paths": ["src/app.py"],
                        "writable_paths": ["tests/test_app.py"],
                        "acceptance_criteria": ["pytest passes with exit code 0"],
                        "timeout_seconds": 120,
                        "max_tokens_budget": 15000,
                        "forbidden_actions": ["No network calls"],
                    }
                ),
                encoding="utf-8",
            )
            out = io.StringIO()
            with redirect_stdout(out):
                rc2 = cli_main(["--input", str(p)])
            self.assertEqual(rc2, 0)
            self.assertTrue(json.loads(out.getvalue())["valid"])
