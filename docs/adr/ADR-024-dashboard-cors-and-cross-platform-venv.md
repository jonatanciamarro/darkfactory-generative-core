# ADR-024: CORS restrito no dashboard, resolução multiplataforma do venv e testes comportamentais

- **Status**: Proposto
- **Data**: 2026-12-21
- **Autores / Decisores**: OpenCode Agent + Jonatan Ciamarro
- **Ticket / Contexto**: IMP-0016 Bloco D (DF-GH-01)

---

## 1. Contexto e Declaração do Problema

Três débitos do Bloco D: (1) `src/dashboard/app.py:69-75` usa `allow_origins=["*"]` com `allow_credentials=True` — combinação inválida no CORS spec e superfície desnecessária; (2) `run_pilot_pipeline.py:32-37` resolve o interpretador apenas em `venv/Scripts/python.exe` (Windows-only); (3) `tests/test_pipeline_connectivity.py` valida 8 comportamentos via `inspect.getsource` (frágil: qualquer refactor textual quebra o teste mesmo sem regressão).

---

## 2. Drivers de Decisão

- [x] Segurança e Compliance Corporativo
- [x] Confiabilidade e Tolerância a Falhas
- [x] Facilidade de Manutenção e Débito Técnico

---

## 3. Opções Consideradas

### Opção A: Origens locais explícitas + env, resolução por candidatos, testes comportamentais (Escolhida)
- **Descrição**: CORS com `http://localhost:8502` e `http://127.0.0.1:8502` (override `DASHBOARD_ALLOWED_ORIGINS`); `PYTHON_EXE` resolvido por lista de candidatos (`.venv`/`venv` × `Scripts/python.exe`/`bin/python`) com fallback `sys.executable`; testes reescritos sobre comportamento observável com `monkeypatch`/`tmp_path`.
- **Prós**:
  - (+) Seguro por padrão sem quebrar o fluxo local; configurável.
  - (+) Funciona em Windows/Linux/macOS.
  - (+) Testes resistentes a refactor textual e mais próximos do contrato real.
- **Contras**:
  - (-) Refatoração dos testes exige esforço e cuidado para não perder cobertura.

### Opção B: Remover CORS (same-origin) + manter testes de fonte
- **Descrição**: Eliminar o middleware e adiar o refactor dos testes.
- **Prós**:
  - (+) Menor superfície ainda.
- **Contras**:
  - (-) Quebra acesso cross-origin legítimo em dev; não resolve a fragilidade dos testes.

---

## 4. Decisão Escolhida & Justificativa

Opção A. O CORS explícito elimina a combinação inválida wildcard+credentials preservando o token middleware; a resolução por candidatos reflete os dois layouts de venv já suportados por `run_hook.py`/`launch_mcp`; e os testes comportamentais protegem o contrato (args de CLI, ordem de preferência do roteiro, exit code, facade ffmpeg, dry-run, interpretador) em vez de strings de implementação.

Matriz de ameaças (STRIDE):
- **I (Information Disclosure)**: CORS restrito reduz exposição cross-origin.
- **T (Tampering)**: testes comportamentais dificultam "passar sem corrigir" por ajuste de string.
- **D (Denial of Service)**: nenhuma mudança de concorrência; fallback `sys.executable` evita falha dura por ausência de venv.
- **E (Elevation)**: sem mudança de permissões; middleware de token permanece.

---

## 5. Consequências & Impactos

- **Positivas**: dashboard com política CORS coerente e configurável; orquestrador portátil; suíte de conectividade sem acoplamento textual.
- **Negativas / Riscos a Mitigar**: consumo cross-origin de ferramentas externas exige definir `DASHBOARD_ALLOWED_ORIGINS`.
- **Rollback**: `git revert` do commit; CORS volta ao wildcard e testes antigos restauram.
- **Blast radius**: `src/dashboard/app.py` (rotas do dashboard), `run_pilot_pipeline.py` (orquestrador), `tests/test_pipeline_connectivity.py` (somente si mesmo).
