"""Agent Handoff Contract Linter for subagent delegation briefs."""
from .core import (
    BatchLintReport,
    ContractError,
    ContractLintReport,
    ContractPolicy,
    HandoffBrief,
    HandoffFinding,
    ScopeConflict,
    lint_handoff_batch,
    lint_handoff_brief,
    parse_markdown_brief,
)

__version__ = "0.1.0"
__all__ = [
    "BatchLintReport",
    "ContractError",
    "ContractLintReport",
    "ContractPolicy",
    "HandoffBrief",
    "HandoffFinding",
    "ScopeConflict",
    "lint_handoff_batch",
    "lint_handoff_brief",
    "parse_markdown_brief",
]
