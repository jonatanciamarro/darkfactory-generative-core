# ADR-022: Triagem de `dict`s Remanescentes — Domínio vs. Protocolo/Wire

- **Status**: Aceito e implementado (slice `voice_router` entregue em 2026-12-20, PR #27; próximos alvos: `knowledge_distiller`, bridge `self_certification`/`edsa_framing`, `multilingual_subtitles`)
- **Data**: 2026-12-20
- **Autores / Decisores**: Corp-Pipeline Orchestrator (architect) + Operador
- **Ticket / Contexto**: `IMP-0013` (continuação após 6 slices mergeados)

---

## 1. Contexto e Declaração do Problema

O IMP-0013 já converteu os retornos do `ai_engine_suite`, do dashboard e do YouTube booster em DTOs Pydantic v2 imutáveis (ADR-021). Restam no backlog anotações genéricas de `Dict[str, Any]`, mas nem todo `dict` é débito: envelopes JSON-RPC do MCP, saídas de `to_dict()`, headers HTTP e kwargs de subprocess são formato de fio (wire format) por contrato externo e **não devem** virar DTO rígido. Sem uma triagem explícita, o próximo slice corre o risco de "tipar tudo", quebrando protocolos e adicionando cerimônia sem valor.

**Pergunta decisória**: quais `dict`s remanescentes são dados de domínio (devem virar DTO) e quais são protocolo/serialização (devem permanecer `dict`)?

---

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas
- [ ] Latência e Escalabilidade (SLAs)
- [x] Facilidade de Manutenção e Débito Técnico
- [x] Segurança e Compliance Corporativo
- [x] Tempo de Entrega (Time-to-Market)

---

## 3. Opções Consideradas

### Opção A: Tipar tudo (DTO em qualquer retorno de dict)
- **Prós**: (+) Consistência aparente; nenhuma anotação genérica visível.
- **Contras**: (-) Quebra envelopes JSON-RPC e tool definitions do MCP (contrato externo); (-) `to_dict()` deixaria de ser a fronteira de serialização; (-) headers HTTP e kwargs de subprocess não são objetos de domínio; (-) alto custo de cerimônia sem ganho de segurança.

### Opção B: Triagem explícita domínio vs. protocolo, com DTO apenas no domínio (Escolhida)
- **Descrição**: Regra de classificação documentada e aplicada ao estoque remanescente; conversões incrementais por módulo, cada uma com TDD RED→GREEN próprio.
- **Prós**: (+) Preserva contratos externos; (+) elimina `KeyError` onde há semântica de domínio; (+) mantém a fronteira de serialização única (`model_dump()` / `to_dict()`); (+) entrega incremental e reversível por slice.
- **Contras**: (-) Exige julgamento caso a caso e registro da triagem no ADR.

### Opção C: Não fazer nada
- **Prós**: (+) Zero custo imediato.
- **Contras**: (-) Mantém acesso por string em estruturas de domínio centrais (ex.: resultado do alinhamento de voz), onde já há consumidores por atributo.

---

## 4. Decisão Escolhida & Justificativa

**Opção B**. Regra de triagem:

| Categoria | Critério | Decisão |
|---|---|---|
| **PROTOCOL / WIRE** | Payload cruza fronteira de processo, rede, biblioteca ou disco: envelope JSON-RPC/MCP, `to_dict()` de serialização, JSON persistido, headers HTTP, kwargs de subprocess/Playwright, JSON Schema de tool definitions, saída crua de `json.load()` antes de validação | **Manter `dict`** (validado imediatamente ao entrar no domínio) |
| **DOMAIN** | Estrutura em processo com campos nomeados e semântica própria, consumida por atributo ou prestes a ser | **Converter em `_FrozenDTO` Pydantic v2** (`frozen=True`, `extra="forbid"`) |

**Regra de fronteira**: um `dict` é legítimo somente enquanto permanece na borda; ao entrar no domínio deve ser validado via `model_validate` e, ao sair, serializado via `model_dump()` / `to_dict()`.

**Refinamento (slice 8, evidência de código)**: dentro do DOMAIN, distinguir *record* de *map*:
- **Record** (chaves fixas, valores heterogêneos, semântica por campo) → `_FrozenDTO`.
- **Map** (valores homogêneos, chave é o dado: artefato→path, locale→path) → manter `Mapping[K, V]` tipado; um DTO de campos explícitos só se o consumidor precisar de acesso por atributo.
- **Documento serializado write-only** (payload grande consumido externamente via JSON, nunca por atributo em Python) → permanece `dict` na borda de serialização.

### Triagem aplicada ao estoque pendente

| Alvo | Ocorrências | Classificação | Ação |
|---|---|---|---|
| `src/mcp/google_flow_server.py` | 17 (envelopes JSON-RPC 2.0, tool definitions, result content) | PROTOCOL | Manter `dict` |
| Métodos `to_dict()` (diversos módulos) | várias | PROTOCOL | Manter `dict` (fronteira de serialização) |
| Headers HTTP (ex.: `public_domain_research._headers`) | 1 | PROTOCOL | Manter `dict` |
| Kwargs de subprocess/Playwright (ex.: `launch_kwargs`, `get_browser_launch_kwargs`) | várias | PROTOCOL | Manter `dict` |
| `voice_router._load_locks` (`json.load`) | 1 | PROTOCOL na borda | Manter, já validado em `NarratorLock` |
| `voice_router._align_audio_output` retorno | 1 | DOMAIN | Converter em `AlignmentResult` |
| `voice_router.RoutedNarrationResult.word_timings` / `word_triggers` / `metadata` | 3 | DOMAIN | Tipar com `WordTimingDTO` / `WordTriggerDTO` / `NarrationMetadata` |
| `knowledge_distiller.scan_available_books` | 1 | DOMAIN | Converter em `BookMetadata` |
| `knowledge_distiller._build_*_knowledge` (5 builders persistidos) | 5 | PROTOCOL/SERIALIZATION (documento write-only consumido via JSON) | Manter `dict` na borda |
| `knowledge_distiller.scan_available_books` | 1 | DOMAIN (record) | Converter em `BookMetadata` |
| `knowledge_distiller` master index | 1 | DOMAIN (record) | Converter em `MasterKnowledgeIndex` |
| `knowledge_distiller.distill_all_and_save` | 1 | MAP (artefato→path) | Manter `dict[str, Path]` tipado |
| Bridge `generate_self_certification_manifest` / `evaluate_edsa_framing` | 2 | DOMAIN | Converter em `SelfCertificationManifest` / `EdsaFramingReport` |
| `generate_multilingual_subtitles` | 2 (`dict[str, Path]`) | MAP (locale→path) | Manter `dict[str, Path]` tipado |

### Ordem de entrega (slices)

1. **Slice 7 (entregue, PR #27)**: `voice_router` (4 DTOs) + testes de contrato RED→GREEN.
2. **Slice 8 (em curso)**: `knowledge_distiller` (`BookMetadata`, `KnowledgeModules`, `MasterKnowledgeIndex`).
3. Próximos: bridge `self_certification`/`edsa_framing`.

---

## 5. Consequências & Impactos

- **Positivas**:
  - Fim da ambiguidade: nenhum `dict` será convertido sem classificação registrada.
  - `voice_router` passa a expor contrato fechado no alinhamento de voz, eliminando `KeyError` em consumidores.
  - Contratos externos (MCP/JSON-RPC, HTTP, subprocess) preservados intactos.
- **Negativas / Riscos a Mitigar**:
  - `voice_router.py` possui blast radius de 8 arquivos / 18 símbolos / 5 suítes de teste → rodar a suíte cirúrgica completa antes do Gate 2.
  - `RoutedNarrationResult` é dataclass consumida por testes legados → mudança de tipo dos campos deve manter compatibilidade de construção.
  - `_align_audio_output` é estático e retorna dict interno → migrar todos os pontos de consumo na mesma entrega.

---

## 6. Sementes TDD (RED) para a Fase 2

1. `_align_audio_output()` retorna `AlignmentResult` (não `dict`), com `duration_sec > 0` e `backend_used` preenchido.
2. `AlignmentResult.word_timings` contém somente `WordTimingDTO` válidos; item inválido levanta `ValidationError`.
3. `AlignmentResult.word_triggers` contém somente `WordTriggerDTO`; `action_type` fora do conjunto fechado é rejeitado.
4. Mutação de qualquer DTO levanta `ValidationError` (`frozen=True`).
5. Campo desconhecido é rejeitado (`extra="forbid"`).
6. Round-trip JSON (`model_validate_json(model_dump_json())`) preserva igualdade.
7. `RoutedNarrationResult.metadata` é `NarrationMetadata`; os testes legados de `tests/test_voice_router.py` permanecem verdes.
8. **CHAOS-001**: dry-run/execução completa não vaza recursos (`ResourceWarning`).
