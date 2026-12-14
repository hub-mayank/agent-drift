# agent-drift

[English](../README.md) · Português (Brasil)

[![CI](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml/badge.svg)](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](../LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

**Detecte mudanças nos prompts e nas políticas dos provedores de LLM antes que elas afetem seus agentes sem aviso. Gere a menor correção necessária para manter o comportamento estável.**

---

## O problema

Uma atualização de modelo, uma revisão do prompt de sistema ou uma mudança nos padrões de autorização e de chamadas de ferramentas pode fazer agentes em produção falharem sem aviso:

- Arquivos de instruções (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md` e regras personalizadas `.ld`) perdem precedência ou entram em conflito com os novos padrões.
- Habilidades do agente (`SKILL.md`, esquemas de ferramentas e cabeçalhos de controle do computador) deixam de passar na validação.
- Os limites de autorização podem enfraquecer sem que o provedor anuncie uma mudança incompatível.

Ainda não há um mecanismo aberto e padronizado para acompanhar mudanças nas instruções de vários provedores, medir seus efeitos e propor a menor correção compatível.

## A solução

O `agent-drift` monitora mudanças e gera correções mínimas sem depender de um provedor específico:

1. **Monitorar (`src/monitor.py`)**: acompanha fontes oficiais, como notas de versão de prompts de sistema, repositórios de habilidades e históricos de modelos, para os provedores configurados (Anthropic, OpenAI, Google Gemini ou fontes próprias).
2. **Detectar**: normaliza as atualizações, registra os hashes do conteúdo e identifica mudanças de estrutura e comportamento, como verificações de memória, persistência de recusas, formatos de chamadas de ferramentas e alterações de autorização.
3. **Corrigir (`src/patcher.py`)**: compara os arquivos locais do agente (`CLAUDE.md`, `AGENTS.md`, `SKILL.md` e listas de políticas) com as mudanças detectadas e gera um diff unificado, compatível com `git diff`, com a menor correção necessária.

A análise é determinística e ajuda a manter as instruções do agente estáveis entre atualizações do modelo.

---

## Exemplo de saída

Quando uma atualização altera a consulta automática à memória ou os padrões de autorização, o `agent-drift` propõe um diff unificado mínimo para o arquivo local de instruções:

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

## Início rápido

```bash
git clone https://github.com/lhenriques123/agent-drift.git
cd agent-drift
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 1. Configure os provedores

Copie `config/providers.example.json` para `config/providers.json`. Habilite ou adicione os provedores e as URLs oficiais de históricos de alterações que você usa. As opções de referência incluem Anthropic, OpenAI, Google e fontes próprias.

### 2. Verifique mudanças nas fontes

```bash
python -m src.monitor --config config/providers.example.json --state-dir .drift_state
```

### 3. Gere uma correção mínima para um arquivo de instruções

```bash
python -m src.patcher --target ./CLAUDE.md --drift-file .drift_state/latest_drift.json
```

---

## Arquitetura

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

## Roteiro

- [x] Registro de fontes de vários provedores e detecção de mudanças por hash de conteúdo (`Anthropic`, `OpenAI`, `Google` e fontes próprias)
- [x] Geração do menor diff unificado para arquivos de instruções e habilidades (`CLAUDE.md`, `SKILL.md`, `AGENTS.md`)
- [x] Testes automatizados (`pytest`) e CI (`ruff` com Python 3.11 e 3.12)
- [ ] **Versão 1.0 no PyPI** (meta de até 60 dias) com uma CLI própria, `agent-drift`
- [ ] **Documentação bilíngue (`EN` e `PT-BR`)** para facilitar as primeiras contribuições
- [ ] Testes de regressão de comportamento para comparar os resultados antes e depois das atualizações
- [ ] GitHub Action para abrir PRs automaticamente quando mudanças nos provedores afetarem as habilidades do repositório
- [ ] Pacotes de regras da comunidade para agentes Claude Code, Codex, Cursor e Gemini

---

## Como contribuir

As contribuições são bem-vindas. Consulte as tarefas abertas com a etiqueta [`good first issue`](https://github.com/lhenriques123/agent-drift/labels/good%20first%20issue) para trabalhar em adaptadores, documentação bilíngue, regras de detecção e dados de teste para regressões. Abra uma issue ou envie um PR que passe nas verificações de CI (`ruff` e `pytest`).

## Licença

Licença MIT. Consulte [LICENSE](../LICENSE).
