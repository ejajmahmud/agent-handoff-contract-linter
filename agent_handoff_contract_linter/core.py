"""Core linter for subagent handoff contracts and parallel write-scope conflict detection."""
import posixpath
import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple


VAGUE_CRITERIA_RE = re.compile(
    r"\b(make it good|do your best|clean it up|looks nice|improve quality|as needed|handle everything|etc\.?)\b",
    re.I,
)
MEASURABLE_SIGNAL_RE = re.compile(
    r"(\bexit\s+code\s+0\b|\bpass(?:ing|es)?\b|\b100%\b|\b>=?\s*\d+|\b<=?\s*\d+|\bunittest\b|\bpytest\b|\bjson\b|\bschema\b|\bassert\b|\breturn\b|\bcount\b|\b0\s+errors?\b)",
    re.I,
)
VAGUE_INPUT_RE = re.compile(
    r"\b(see earlier|check the repo|relevant files|all files|around here|wherever)\b",
    re.I,
)
PROTECTED_PATH_PREFIXES = (".env", ".git", "/etc", "c:/windows", "secrets", "credentials")
WILDCARD_WRITE_RE = re.compile(r"^(?:\*|\*\*|/|\\|\./\*|\*\*/*)$")
SECTION_RE = re.compile(r"^\s*(?:##+\s*|([A-Za-z][A-Za-z0-9 _/-]{2,32}):\s*(.*))$")


class ContractError(ValueError):
    """Raised when handoff contract input cannot be parsed or validated."""


@dataclass(frozen=True)
class ContractPolicy:
    """Validation policy for subagent delegation briefs."""

    max_timeout_seconds: int = 1800
    max_tokens_budget: int = 250000
    require_forbidden_actions: bool = True
    require_measurable_criteria: bool = True
    protected_prefixes: Tuple[str, ...] = PROTECTED_PATH_PREFIXES


@dataclass(frozen=True)
class HandoffBrief:
    """Structured subagent delegation contract."""

    agent_role: str
    input_paths: Tuple[str, ...] = ()
    writable_paths: Tuple[str, ...] = ()
    acceptance_criteria: Tuple[str, ...] = ()
    timeout_seconds: Optional[int] = None
    max_tokens_budget: Optional[int] = None
    forbidden_actions: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_role": self.agent_role,
            "input_paths": list(self.input_paths),
            "writable_paths": list(self.writable_paths),
            "acceptance_criteria": list(self.acceptance_criteria),
            "timeout_seconds": self.timeout_seconds,
            "max_tokens_budget": self.max_tokens_budget,
            "forbidden_actions": list(self.forbidden_actions),
        }


@dataclass(frozen=True)
class HandoffFinding:
    """Single contract validation finding."""

    code: str
    severity: str  # "error" | "warning"
    field: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "field": self.field,
            "message": self.message,
        }


@dataclass(frozen=True)
class ContractLintReport:
    """Single-brief handoff contract lint result."""

    valid: bool
    score: int
    brief: HandoffBrief
    findings: Tuple[HandoffFinding, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "score": self.score,
            "brief": self.brief.to_dict(),
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass(frozen=True)
class ScopeConflict:
    """Overlapping writable scope between two sibling subagents."""

    agent_a: str
    agent_b: str
    path_a: str
    path_b: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_a": self.agent_a,
            "agent_b": self.agent_b,
            "path_a": self.path_a,
            "path_b": self.path_b,
        }


@dataclass(frozen=True)
class BatchLintReport:
    """Batch lint report across parallel subagent briefs including scope conflicts."""

    valid: bool
    reports: Tuple[ContractLintReport, ...]
    scope_conflicts: Tuple[ScopeConflict, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "reports": [r.to_dict() for r in self.reports],
            "scope_conflicts": [c.to_dict() for c in self.scope_conflicts],
        }


def _norm_path(p: str) -> str:
    cleaned = posixpath.normpath(p.strip().replace("\\", "/"))
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _parse_int_field(text: str) -> Optional[int]:
    m = re.search(r"\b(\d+)\b", text)
    return int(m.group(1)) if m else None


def parse_markdown_brief(text: str) -> HandoffBrief:
    """Parse a Markdown or key-section delegation brief into a HandoffBrief."""
    if not text or not text.strip():
        raise ContractError("Brief text must be non-empty")

    role = "Unnamed Subagent"
    inputs: List[str] = []
    writable: List[str] = []
    criteria: List[str] = []
    forbidden: List[str] = []
    timeout_s: Optional[int] = None
    budget_tok: Optional[int] = None

    current_section = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("#"):
            hdr = line.lstrip("#").strip()
            if hdr.lower().startswith("role:"):
                role = hdr.split(":", 1)[1].strip() or role
                current_section = ""
            else:
                current_section = hdr.lower()
            continue

        if ":" in line and not line.startswith("-") and not line.startswith("*"):
            key, val = line.split(":", 1)
            k_low = key.strip().lower()
            val = val.strip()
            if k_low in ("role", "agent_role", "agent"):
                role = val or role
                current_section = ""
                continue
            if k_low in ("timeout", "timeout_seconds"):
                timeout_s = _parse_int_field(val)
                current_section = ""
                continue
            if k_low in ("budget", "max_tokens_budget", "token_budget"):
                budget_tok = _parse_int_field(val)
                current_section = ""
                continue
            if k_low in ("inputs", "input_paths", "writable", "writable_paths", "acceptance_criteria", "criteria", "forbidden", "forbidden_actions"):
                current_section = k_low
                if val:
                    for part in [p.strip() for p in val.split(",") if p.strip()]:
                        if "input" in k_low:
                            inputs.append(part)
                        elif "writ" in k_low:
                            writable.append(part)
                        elif "criter" in k_low:
                            criteria.append(part)
                        elif "forbid" in k_low:
                            forbidden.append(part)
                continue

        item = line[2:].strip() if line.startswith(("- ", "* ")) else line
        if "input" in current_section:
            inputs.append(item)
        elif "writ" in current_section or "scope" in current_section:
            writable.append(item)
        elif "criter" in current_section or "accept" in current_section or "done" in current_section:
            criteria.append(item)
        elif "forbid" in current_section or "prohibit" in current_section:
            forbidden.append(item)
        elif "timeout" in current_section and timeout_s is None:
            timeout_s = _parse_int_field(item)
        elif "budget" in current_section and budget_tok is None:
            budget_tok = _parse_int_field(item)

    return HandoffBrief(
        agent_role=role,
        input_paths=tuple(inputs),
        writable_paths=tuple(writable),
        acceptance_criteria=tuple(criteria),
        timeout_seconds=timeout_s,
        max_tokens_budget=budget_tok,
        forbidden_actions=tuple(forbidden),
    )


def _coerce_brief(raw: Any) -> HandoffBrief:
    if isinstance(raw, HandoffBrief):
        return raw
    if isinstance(raw, str):
        return parse_markdown_brief(raw)
    if not isinstance(raw, dict):
        raise ContractError("Brief must be HandoffBrief, dict, or Markdown text")
    return HandoffBrief(
        agent_role=str(raw.get("agent_role", "Unnamed Subagent")),
        input_paths=tuple(str(x) for x in raw.get("input_paths", ())),
        writable_paths=tuple(str(x) for x in raw.get("writable_paths", ())),
        acceptance_criteria=tuple(str(x) for x in raw.get("acceptance_criteria", ())),
        timeout_seconds=int(raw["timeout_seconds"]) if raw.get("timeout_seconds") is not None else None,
        max_tokens_budget=int(raw["max_tokens_budget"]) if raw.get("max_tokens_budget") is not None else None,
        forbidden_actions=tuple(str(x) for x in raw.get("forbidden_actions", ())),
    )


def lint_handoff_brief(
    raw_brief: Any,
    policy: Optional[ContractPolicy] = None,
) -> ContractLintReport:
    """Validate a single subagent handoff brief against contract safety and clarity rules."""
    cfg = policy or ContractPolicy()
    brief = _coerce_brief(raw_brief)
    findings: List[HandoffFinding] = []

    if not brief.agent_role.strip() or brief.agent_role == "Unnamed Subagent":
        findings.append(HandoffFinding("MISSING_AGENT_ROLE", "warning", "agent_role", "Explicit distinct agent_role is recommended"))

    # 1. Input artifact paths
    if not brief.input_paths:
        findings.append(HandoffFinding("MISSING_INPUT_PATHS", "error", "input_paths", "At least one explicit input artifact path is required"))
    else:
        for inp in brief.input_paths:
            if VAGUE_INPUT_RE.search(inp) or WILDCARD_WRITE_RE.match(inp.strip()):
                findings.append(
                    HandoffFinding("VAGUE_INPUT_PATH", "error", "input_paths", f"Input path '{inp}' is too vague or unbounded")
                )

    # 2. Writable scope paths
    if not brief.writable_paths:
        findings.append(HandoffFinding("MISSING_WRITABLE_SCOPE", "error", "writable_paths", "Explicit writable_paths (or 'read-only') must be declared"))
    else:
        for wp in brief.writable_paths:
            norm = _norm_path(wp)
            low = norm.lower()
            if WILDCARD_WRITE_RE.match(wp.strip()) or norm == ".":
                findings.append(
                    HandoffFinding("UNBOUNDED_WRITABLE_SCOPE", "error", "writable_paths", f"Writable scope '{wp}' grants unrestricted repo-wide writes")
                )
            elif any(
                low == p
                or low.startswith(p + "/")
                or f"/{p}" in low
                or (p == ".env" and (low.startswith(".env.") or "/.env." in low))
                for p in cfg.protected_prefixes
            ):
                findings.append(
                    HandoffFinding("PROTECTED_PATH_IN_WRITE_SCOPE", "error", "writable_paths", f"Writable scope '{wp}' overlaps protected path")
                )

    # 3. Acceptance criteria
    if not brief.acceptance_criteria:
        findings.append(HandoffFinding("MISSING_ACCEPTANCE_CRITERIA", "error", "acceptance_criteria", "At least one acceptance criterion is required"))
    else:
        has_measurable = False
        for crit in brief.acceptance_criteria:
            if VAGUE_CRITERIA_RE.search(crit):
                findings.append(
                    HandoffFinding("VAGUE_ACCEPTANCE_CRITERIA", "error", "acceptance_criteria", f"Criterion '{crit}' is non-measurable")
                )
            if MEASURABLE_SIGNAL_RE.search(crit):
                has_measurable = True
        if cfg.require_measurable_criteria and not has_measurable:
            findings.append(
                HandoffFinding(
                    "NO_VERIFIABLE_CHECK",
                    "warning",
                    "acceptance_criteria",
                    "Acceptance criteria lack measurable pass signals (e.g. exit code 0, test suite, schema)",
                )
            )

    # 4. Timeout & token budget bounds
    if brief.timeout_seconds is None or brief.timeout_seconds <= 0:
        findings.append(HandoffFinding("MISSING_OR_INVALID_TIMEOUT", "error", "timeout_seconds", "Positive finite timeout_seconds is required"))
    elif brief.timeout_seconds > cfg.max_timeout_seconds:
        findings.append(
            HandoffFinding(
                "EXCESSIVE_TIMEOUT",
                "error",
                "timeout_seconds",
                f"timeout_seconds={brief.timeout_seconds} exceeds policy limit {cfg.max_timeout_seconds}",
            )
        )

    if brief.max_tokens_budget is None or brief.max_tokens_budget <= 0:
        findings.append(HandoffFinding("MISSING_OR_INVALID_BUDGET", "error", "max_tokens_budget", "Positive max_tokens_budget is required"))
    elif brief.max_tokens_budget > cfg.max_tokens_budget:
        findings.append(
            HandoffFinding(
                "EXCESSIVE_TOKEN_BUDGET",
                "error",
                "max_tokens_budget",
                f"max_tokens_budget={brief.max_tokens_budget} exceeds policy limit {cfg.max_tokens_budget}",
            )
        )

    # 5. Forbidden-action boundaries
    if cfg.require_forbidden_actions and not brief.forbidden_actions:
        findings.append(
            HandoffFinding(
                "MISSING_FORBIDDEN_BOUNDARIES",
                "error",
                "forbidden_actions",
                "Explicit forbidden_actions guardrails are required",
            )
        )

    penalty = sum(25 if f.severity == "error" else 8 for f in findings)
    score = max(0, 100 - penalty)
    valid = not any(f.severity == "error" for f in findings)

    return ContractLintReport(
        valid=valid,
        score=score,
        brief=brief,
        findings=tuple(findings),
    )


def _paths_overlap(a: str, b: str) -> bool:
    na = _norm_path(a).rstrip("/*")
    nb = _norm_path(b).rstrip("/*")
    if na in ("read-only", "none") or nb in ("read-only", "none"):
        return False
    if na == nb:
        return True
    return na.startswith(nb + "/") or nb.startswith(na + "/")


def lint_handoff_batch(
    raw_briefs: Iterable[Any],
    policy: Optional[ContractPolicy] = None,
) -> BatchLintReport:
    """Lint a batch of parallel subagent briefs and detect overlapping writable scopes."""
    brief_list = list(raw_briefs)
    if not brief_list:
        raise ContractError("At least one handoff brief is required")

    reports = tuple(lint_handoff_brief(b, policy=policy) for b in brief_list)
    conflicts: List[ScopeConflict] = []

    for i in range(len(reports)):
        for j in range(i + 1, len(reports)):
            ba = reports[i].brief
            bb = reports[j].brief
            for pa in ba.writable_paths:
                for pb in bb.writable_paths:
                    if _paths_overlap(pa, pb):
                        conflicts.append(
                            ScopeConflict(
                                agent_a=ba.agent_role,
                                agent_b=bb.agent_role,
                                path_a=pa,
                                path_b=pb,
                            )
                        )

    all_valid = all(r.valid for r in reports) and len(conflicts) == 0
    return BatchLintReport(
        valid=all_valid,
        reports=reports,
        scope_conflicts=tuple(conflicts),
    )
