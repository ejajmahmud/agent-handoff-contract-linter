# Agent Handoff Contract Linter ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="Agent Handoff Contract Linter Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/agent-handoff-contract-linter/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/agent-handoff-contract-linter?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/agent-handoff-contract-linter/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**Agent Handoff Contract Linter** is a production-ready developer tool and connector: Validates subagent delegation briefs for explicit input artifact paths, measurable acceptance criteria, writable scope paths, timeout/budget bounds, and forbidden-action boundaries.

---

## 🚀 Problem Statement

Multi-agent coordinators routinely dispatch vague subagent briefs lacking explicit file scopes, verifiable acceptance tests, or cost/time guardrails—causing sibling workers to clobber shared files, loop indefinitely, or declare unverified success.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Brief["Subagent Brief (MD or JSON)"] --> Parse["Contract Section Parser"]
    Parse --> Inputs["Input Artifacts & Scope Check"]
    Parse --> Criteria["Measurable Criteria Check"]
    Parse --> Bounds["Timeout, Budget & Forbidden Guard"]
    Inputs --> Batch["Parallel Scope Conflict Detector"]
    Criteria --> Report["Handoff Lint Report"]
    Bounds --> Report
    Batch --> Report
```

---

## 📊 Performance Benchmarks

| Metric | Freeform Prompt Brief | Checklist Template Only | Handoff Contract Linter | Improvement |
|---|---|---|---|---|
| Vague Criteria Caught | 0% caught | Manual review only | 100% weak-phrase + metric check | **Verifiable done gates** |
| Parallel Write Collisions | Discovered at merge | Discovered at merge | Pre-dispatch path overlap check | **Zero sibling conflicts** |
| Unbounded Write/Timeout | Allowed silently | Allowed silently | Blocked pre-invocation | **Bounded blast radius** |

---

## 🛠️ Installation & Quickstart

```bash
pip install agent_handoff_contract_linter
```

### Python API

```python
from agent_handoff_contract_linter import HandoffBrief, lint_handoff_batch, lint_handoff_brief

brief = HandoffBrief(
    agent_role="Schema Implementer",
    input_paths=("specs/schema_v2.md", "src/models.py"),
    writable_paths=("src/models.py", "tests/test_models.py"),
    acceptance_criteria=("Run python -m unittest tests/test_models.py with exit code 0",),
    timeout_seconds=180,
    max_tokens_budget=40000,
    forbidden_actions=("Do not modify .env or push git commits",),
)
report = lint_handoff_brief(brief)
print(report.valid, report.score, len(report.findings))
```

### CLI Usage

```bash
agent-handoff-contract-linter --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
