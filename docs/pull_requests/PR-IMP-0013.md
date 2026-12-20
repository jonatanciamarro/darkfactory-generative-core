## 📋 Identificação da Demanda
- **Ticket / Issue**: `IMP-0013` (slice 7, continuação do ADR-021)
- **Tipo**: `feat`
- **Módulo Afetado**: `src/video/voice_router.py`, `tests/test_voice_router_contracts.py`, `tests/test_sprint7_documentary_sync.py`, `docs/adr/ADR-022-dict-triage-domain-vs-protocol.md`
- **Classificação de Risco**: `[ ] Baixo` | `[x] Médio` | `[ ] Alto` | `[ ] Crítico`

---

## 🎯 Resumo da Mudança
> Descrição executiva e concisa do que foi implementado, resolvido ou refatorado.

Continuação do IMP-0013 após os 6 slices mergeados. O `ADR-022` formaliza a triagem dos `dict`s remanescentes entre **domínio** (devem virar DTO) e **protocolo/wire** (devem permanecer `dict`). Aplicando a decisão, o `voice_router` deixa de retornar `dict` no alinhamento de narração: `_align_audio_output` agora retorna `AlignmentResult`, e os campos `word_timings` / `word_triggers` / `metadata` de `RoutedNarrationResult` passam a ser DTOs Pydantic v2 imutáveis de contrato fechado.

---

## 📐 Contratos e DTOs (Fase 1)
- [x] Contratos formais definidos e validados no Gate 1
- **Interfaces / DTOs Adicionados ou Modificados**:
```python
class WordTimingDTO(_FrozenDTO):
    word: str
    start_sec: float
    end_sec: float
    confidence: float = 0.85

class WordTriggerDTO(_FrozenDTO):
    keyword: str
    matched_word: str
    timestamp_sec: float
    end_sec: float
    action_type: Literal["stamp", "map_pin", "lower_third", "sfx"]

class NarrationMetadata(_FrozenDTO):
    format: str = "unknown"
    aligner_backend: str = "unavailable"
    workflow_id: str | None = None
    local_cpu: bool | None = None
    cost_usd: float | None = None

class AlignmentResult(_FrozenDTO):
    duration_sec: float
    subtitles_path: Path | None = None
    word_timings: tuple[WordTimingDTO, ...] = ()
    word_triggers: tuple[WordTriggerDTO, ...] = ()
    backend_used: str
```

---

## 🧪 Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)
- [x] **Certificação RED**: `ImportError: cannot import name 'AlignmentResult' from 'src.video.voice_router'` (falha pelo motivo esperado antes da implementação).
- [x] **Certificação GREEN**: Implementação cirúrgica aprovada.
- **Comando de Teste**: `venv\Scripts\python.exe -m pytest -q`
- **Resultado da Execução**:
```text
# Blast radius + contratos novos:
34 passed, 3 skipped

# Regressão global:
522 passed, 3 skipped in 95.14s
```

---

## 🛡️ Pre-Flight Gate & Auditoria Local (Fase 4)
- [x] **Linter**: `ruff check` (zero novas violações; débito pré-existente do módulo inalterado)
- [x] **Typecheck**: `mypy src/video/voice_router.py` (zero novos erros nos DTOs)
- [x] **Secret Scan**: `secret_scanner.py .` (PASS — nenhum segredo ou token exposto)
- [x] **Regressão Global**: suíte completa validada (522 passed, 3 skipped).

---

## 🔄 Plano de Rollback & Contingência
- **Procedimento de reversão**: `git revert <COMMIT_HASH>` (DTOs aditivos; nenhuma migração de dados).
- **Impacto em banco / migrações**: `[x] N/A`
- **Métricas a monitorar após deploy**: falhas em `tests/test_voice_router.py` e `tests/test_sprint7_documentary_sync.py`; warnings de validação Pydantic no alinhamento de voz.
