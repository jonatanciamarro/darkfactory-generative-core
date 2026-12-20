## 📋 Identificação da Demanda
- **Ticket / Issue**: `IMP-0013` (slice 8, sob o ADR-022)
- **Tipo**: `feat`
- **Módulo Afetado**: `src/video/knowledge_distiller.py`, `tests/test_knowledge_distiller_contracts.py`, `docs/adr/ADR-022-dict-triage-domain-vs-protocol.md`
- **Classificação de Risco**: `[ ] Baixo` | `[x] Médio` | `[ ] Alto` | `[ ] Crítico`

---

## 🎯 Resumo da Mudança
> Descrição executiva e concisa do que foi implementado, resolvido ou refatorado.

Slice 8 do IMP-0013. O `ADR-022` foi refinado com a distinção **record vs. map vs. documento serializado** dentro da classificação de domínio. Aplicando-a ao `knowledge_distiller`: `scan_available_books` passa a retornar `BookMetadata`, e o índice do vault é construído como `MasterKnowledgeIndex` (com `KnowledgeModules`) e serializado via `model_dump()` na borda. Os documentos `_build_*_knowledge` permanecem `dict` write-only e o mapa artefato→path permanece `dict[str, Path]`, conforme a triagem.

---

## 📐 Contratos e DTOs (Fase 1)
- [x] Contratos formais definidos e validados (GATE 1 automático: `CONFIRM`)
- **Interfaces / DTOs Adicionados ou Modificados**:
```python
class BookMetadata(_FrozenDTO):
    filename: str
    stem: str
    pages: int
    title: str
    size_bytes: int
    path: str

class KnowledgeModules(_FrozenDTO):
    editing: str
    retention: str
    storytelling: str
    virality: str
    growth: str

class MasterKnowledgeIndex(_FrozenDTO):
    version: str
    system: str
    source_directory: str
    books_count: int
    modules: KnowledgeModules
    status: str
```

---

## 🧪 Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)
- [x] **Certificação RED**: `ImportError: cannot import name 'BookMetadata' from 'src.video.knowledge_distiller'`.
- [x] **Certificação GREEN**: Implementação cirúrgica aprovada.
- **Comando de Teste**: `venv\Scripts\python.exe -m pytest -q`
- **Resultado da Execução**:
```text
# Contratos novos + blast radius:
12 passed

# Regressão global:
529 passed, 3 skipped in 87.71s
```

---

## 🛡️ Pre-Flight Gate & Auditoria Local (Fase 4)
- [x] **Linter**: `ruff check` (zero novas violações)
- [x] **Typecheck**: `mypy src/video/knowledge_distiller.py` (Success: no issues found)
- [x] **Secret Scan**: `secret_scanner.py .` (PASS)
- [x] **Regressão Global**: 529 passed, 3 skipped.

---

## 🔄 Plano de Rollback & Contingência
- **Procedimento de reversão**: `git revert <COMMIT_HASH>` (DTOs aditivos; sem migração de dados).
- **Impacto em banco / migrações**: `[x] N/A`
- **Métricas a monitorar após deploy**: `tests/test_master_knowledge.py` e validação do `master_knowledge_index.json` no vault.
