# ADR-021: Contratos DTO Pydantic v2 Imutáveis para o AI Engine Suite

- **Status**: Aceito e implementado (slices do dashboard e do booster entregues entre 2026-12-20)
- **Data**: 2026-12-20
- **Autores / Decisores**: Corp-Pipeline Orchestrator (architect) + Operador
- **Ticket / Contexto**: `IMP-0013`

---

## 1. Contexto e Declaração do Problema

A auditoria EDD detectou múltiplos retornos de dicionários soltos (`Dict[str, Any]`) em funções centrais de `src/ai_engine_suite.py` (`check_engine_auth_status`, `test_flow_video`, `test_flow_image`, `test_flow_music`, `test_minimax_video`, `test_minimax_music`, `test_cosyvoice`, `test_foley_engine` e `run_all`). Cada método devolve um shape diferente e os consumidores (testes e CLI) acessam chaves por string, abrindo espaço para `KeyError`, drift de tipo e falhas silenciosas quando um motor muda seu payload.

---

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas
- [ ] Latência e Escalabilidade (SLAs)
- [x] Facilidade de Manutenção e Débito Técnico
- [x] Segurança e Compliance Corporativo
- [x] Tempo de Entrega (Time-to-Market)

---

## 3. Opções Consideradas

### Opção A: Subclasses por motor sobre `EngineResult` (Escolhida)
- **Descrição**: `EngineResult` base (frozen, `extra="forbid"`) com `engine` e `status`; subclasses (`FlowVideoResult`, `FlowImageResult`, `FlowMusicResult`, `MiniMaxVideoResult`, `MiniMaxMusicResult`, `CosyVoiceResult`, `FoleyResult`) adicionam somente os campos de cada payload.
- **Prós**:
  - (+) Contrato exato por motor: mypy e validação em runtime capturam shape errado.
  - (+) `extra="forbid"` impede campos cruzados (ex.: `style` em resultado de vídeo).
  - (+) Dashboard futuro importa os mesmos tipos sem tradução.
- **Contras**:
  - (-) Mais classes para manter quando um payload evoluir.

### Opção B: Modelo único flexível
- **Descrição**: Um único `EngineResult` com todos os campos opcionais.
- **Prós**:
  - (+) Menos código e uma classe só.
- **Contras**:
  - (-) Não expressa semântica por motor; validação fraca; mypy não distingue shapes.

### Opção C: Híbrido (base + extras quando existirem)
- **Descrição**: Subclasses apenas onde o payload difere, reutilizando a base nos retornos simples.
- **Prós**:
  - (+) Meio-termo de manutenção.
- **Contras**:
  - (-) Ambiguidade sobre quando criar subclasse; contrato inconsistente ao longo do tempo.

---

## 4. Decisão Escolhida & Justificativa

**Opção A** aprovada no grill-v2 (quadrante Contratos). Complementam a decisão:

1. **Falhas (Q2)**: *fail-fast estrito* — `ValidationError` propaga. Os métodos já capturam exceções de API antes de montar o DTO; shape inválido é bug de programação e deve quebrar o teste/CI.
2. **Segurança (Q3)**: caminhos absolutos (`session_path`, `output_file`) **mantidos** como hoje; não são segredos e preservam o relatório JSON atual.
3. **Pragmatismo (Q4)**: **DTOs na fronteira** — os métodos retornam DTOs; testes migram para acesso por atributo; a CLI serializa via `model_dump_json`/`model_dump`.

Todos os DTOs são `ConfigDict(frozen=True, extra="forbid")` (imutáveis, contrato fechado).

---

## 5. Consequências & Impactos

- **Positivas**:
  - Eliminação estrutural de `KeyError` no consumo dos resultados.
  - Contrato tipado único entre motores, CLI e futuro dashboard.
  - Validação em tempo de teste (Pydantic) e em tempo de análise (mypy).
- **Negativas / Riscos a Mitigar**:
  - Testes existentes quebram por acesso indexado (`res["engine_results"]`) → migrar para acesso por atributo na mesma entrega.
  - Campos novos de um motor exigem alteração explícita do DTO correspondente.
  - O path do backlog (`src/video/ai_engine_suite.py`) não existe neste repositório; o alvo real é `src/ai_engine_suite.py`.

---

## 6. Sementes TDD (RED) para a Fase 2

1. `check_engine_auth_status()` retorna `AuthStatusReport` com os 6 motores e `EngineAuthStatus` válidos.
2. Cada `test_*()` em `dry_run` retorna a subclasse DTO esperada com `status` no enum permitido.
3. Mutação de qualquer DTO levanta `ValidationError` (`frozen=True`).
4. Campo extra/desconhecido é rejeitado (`extra="forbid"`).
5. `status` fora do enum é rejeitado.
6. `run_all()` retorna `EngineSuiteReport` e o JSON exportado faz round-trip (`model_validate_json`).
7. Testes legados migrados para acesso por atributo continuam verdes.
