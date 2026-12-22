# ADR-023: GitHub Actions CI com gates em ratchet por diff

- **Status**: Proposto
- **Data**: 2026-12-21
- **Autores / Decisores**: OpenCode Agent + Jonatan Ciamarro
- **Ticket / Contexto**: IMP-0016 Bloco B (DF-GH-01)

---

## 1. Contexto e Declaração do Problema

O DarkFactory não possui workflow de CI (`.github/workflows/` inexistente). Regressões só são detectadas localmente, dependendo de disciplina do operador. Ao mesmo tempo, o baseline estático do repositório é vermelho: `ruff check .` = 4.479 erros, `mypy src --ignore-missing-imports --explicit-package-bases` = 243 erros em 47 arquivos e 3 `F821` reais (`src/generate_pilot_audio.py:71` `logger`, `src/video/minimax_h3_engine.py:175` `json`, `.agents/skills/cinetic/scripts/forensics.py:4004` `last`). Um gate bloqueante full-repo tornaria o CI permanentemente vermelho e exigiria um esforço de limpeza legada fora do escopo.

Restrição adicional: `requirements.txt` contém `-e "../corporate engineer"`, caminho que não existe no runner do GitHub Actions.

---

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas
- [x] Latência e Escalabilidade (SLAs)
- [x] Facilidade de Manutenção e Débito Técnico
- [x] Segurança e Compliance Corporativo
- [x] Tempo de Entrega (Time-to-Market)

---

## 3. Opções Consideradas

### Opção A: Ratchet por diff + advisory full-repo (Escolhida)
- **Descrição**: Bloqueantes: `pytest -m "not slow"`, `secret_scanner.py`, e `ruff`/`mypy` apenas nos arquivos `.py` alterados pelo PR. Full-repo roda como advisory (`continue-on-error`) com baseline documentado.
- **Prós**:
  - (+) CI verde imediato sem limpeza legada.
  - (+) Impede regressão nova nos arquivos tocados (ratchet real).
  - (+) Baseline visível nos logs para planejar a limpeza.
- **Contras**:
  - (-) Arquivos legados intocados não são protegidos.

### Opção B: Gate estrito full-repo (`--select E9,F`)
- **Descrição**: Bloqueia enquanto houver qualquer erro de sintaxe/nome indefinido no repositório (292 erros hoje).
- **Prós**:
  - (+) Máxima proteção imediata.
- **Contras**:
  - (-) Exige zerar 292 erros antes de qualquer PR passar; trava a entrega.

### Opção C: Só testes + secrets bloqueantes
- **Descrição**: `ruff`/`mypy` puramente advisory.
- **Prós**:
  - (+) Simples.
- **Contras**:
  - (-) Sem proteção contra regressão estática em código novo.

---

## 4. Decisão Escolhida & Justificativa

Opção A. O ratchet por diff captura regressões novas (o objetivo do CI) sem acoplar a entrega a um refactor legado que merece ticket próprio. Decisões do grill: (1) escopo rápido em `ubuntu-latest`/Python 3.12; (2) dependência local resolvida com `skipif`/`importorskip` e `requirements-dev.txt`; (3) ratchet por diff. O workflow roda em `push` na `main` e `pull_request`, com `permissions: contents: read`, `concurrency` com `cancel-in-progress` e `timeout-minutes: 20`.

Plano de execução (DAG):
1. Criar `requirements-dev.txt` (`ruff`, `mypy`, `pytest-timeout`).
2. Blindar `tests/test_corporate_engineer_integration.py` (skipif para o checkout local; importorskip para o pacote).
3. Criar `.github/workflows/ci.yml` com install filtrado (`-e` removido) e os gates.
4. Validar localmente: pytest da suíte, simulação dos comandos de gate.

Matriz de ameaças (STRIDE):
- **S/T**: workflow dispara em `pull_request` (não `pull_request_target`), sem secrets; `GITHUB_TOKEN` read-only.
- **I**: `secret_scanner.py` bloqueante; nenhum segredo no workflow.
- **D**: `concurrency` cancela execuções obsoletas; `timeout-minutes` limita consumo.
- **E**: sem `write` permissions; sem publicação de artefatos.

---

## 5. Consequências & Impactos

- **Positivas**:
  - Regressão estática bloqueada nos arquivos alterados; suíte e secrets sempre verificados.
  - Baseline (ruff 4479 / mypy 243) documentado para um futuro ticket de saneamento.
- **Negativas / Riscos a Mitigar**:
  - Ratchet depende de `git diff origin/main`; PRs grandes podem tocar muitos arquivos legados e falhar de imediato.
  - `mypy` por arquivo com `--follow-imports` padrão pode trazer erros de módulos importados; mitigação: `--follow-imports=silent`.
- **Rollback**: remover `.github/workflows/ci.yml` e `requirements-dev.txt`, reverter o commit de skipif. Sem impacto em runtime (CI não altera o pipeline).
- **Blast radius**: `.github/workflows/ci.yml` (novo), `requirements-dev.txt` (novo), `tests/test_corporate_engineer_integration.py` (consumido apenas por si mesmo; 0 arquivos impactados no grafo).
