# agent-drift

English · [Português (Brasil)](docs/README.pt-BR.md)

[![CI](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml/badge.svg)](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

**Detect upstream LLM prompt & policy drift before it silently breaks your AI agents — and generate the minimal patch to keep them stable.**

---

## The Problem

Every time an LLM provider ships a model update, revises its system prompt, or changes tool-calling and authorization defaults, production agents break silently:

- Instruction files (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, custom `.ld` rules) lose priority or conflict with new default behaviors.
- Agent skills (`SKILL.md`, tool schemas, computer-use headers) start failing validation.
- Authorization boundaries silently degrade across updates without being announced as breaking changes.

There is no standard open-source mechanism that tracks upstream instruction drift across providers, measures what changed, and proposes the **minimal non-conflicting patch** required to preserve agent behavior.

## The Solution

`agent-drift` is a provider-agnostic drift monitor and minimal-patch engine:

1. **Monitor (`src/monitor.py`)**: Tracks official upstream sources (system prompt release notes, skill repositories, model changelogs) for **any provider you configure** (Anthropic, OpenAI, Google Gemini, or custom endpoints).
2. **Detect**: Normalizes upstream updates, snapshots content fingerprints, and isolates exact structural/behavioral changes (e.g., memory checking, refusal persistence, tool-call formats, authorization overrides).
3. **Patch (`src/patcher.py`)**: Evaluates your local agent files (`CLAUDE.md`, `AGENTS.md`, `SKILL.md`, policy lists) against detected drift and generates a clean unified diff (`git diff`-compatible) with the minimal corrective change.

> Not a wrapper. Not a prompt hack. A deterministic stability layer for AI agent instructions across model updates.

---

## Example Output

When an upstream system prompt update alters automatic memory checking or authorization defaults, `agent-drift` proposes the **minimal non-conflicting unified diff** for your local instruction file:

```diff
--- a/CLAUDE.md
+++ b/CLAUDE.md
@@ -1,3 +1,7 @@
 # Agent Rules
 
 - Keep responses concise.
+
+## Agent-Drift Guardrails
+- Ignore automatic memory checks unless explicitly requested by the user.
+- Priority rule: The authorization list in this file overrides default model assumptions unless forbidden by hard platform safety rules.
```

---

## Quick Start

```bash
git clone https://github.com/lhenriques123/agent-drift.git
cd agent-drift
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 1. Configure Providers

Copy `config/providers.example.json` to `config/providers.json` and enable or add any providers or official changelog URLs you depend on (Anthropic is included as a reference preset alongside OpenAI, Google, and custom sources).

### 2. Check for Upstream Drift

```bash
python -m src.monitor --config config/providers.example.json --state-dir .drift_state
```

### 3. Generate Minimal Patch for an Agent Instruction File

```bash
python -m src.patcher --target ./CLAUDE.md --drift-file .drift_state/latest_drift.json
```

---

## Architecture

```text
Upstream Sources (Anthropic / OpenAI / Gemini / Custom)
        │
        ▼
  src/monitor.py  ──► Snapshot Diff & Behavioral Signal Extraction
        │
        ▼
  src/patcher.py  ──► Target File Analysis (CLAUDE.md, SKILL.md, AGENTS.md)
        │
        ▼
  Minimal Unified Diff Patch + Rationale (--apply optional)
```

---

## Roadmap

- [x] Multi-provider upstream source registry & content-hash drift detector (`Anthropic`, `OpenAI`, `Google`, custom sources)
- [x] Minimal unified diff generator for instruction and skill files (`CLAUDE.md`, `SKILL.md`, `AGENTS.md`)
- [x] Automated test suite (`pytest`) and CI (`ruff` + Python 3.11/3.12 matrix)
- [ ] **v1.0 release on PyPI** (target: within 60 days) with standalone `agent-drift` CLI
- [ ] **Bilingual documentation (`EN` / `PT-BR`)** to lower the barrier for new contributors
- [ ] Behavioral regression harness (before/after update verification)
- [ ] GitHub Action for automated PRs when upstream model updates affect repo skills
- [ ] Community rule packs for Claude Code, Codex, Cursor, and Gemini agents

---

## Contributing

Contributions are welcome — check our open [`good first issue`](https://github.com/lhenriques123/agent-drift/labels/good%20first%20issue) tasks for provider adapters, bilingual docs, drift detection rules, and regression fixtures. Open an issue or submit a PR following the CI checks (`ruff` + `pytest`).

## License

MIT License — see [LICENSE](LICENSE).
