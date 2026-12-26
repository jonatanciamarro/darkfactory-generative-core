# ADR: IMP-0025 Accelerated Batch 2 - Param-Bundle Sweep (Grill-v2)

> **Status**: Accepted (Decidido via Grill-v2 Socrático)  
> **Feature Slug**: `imp-0025-slice11-param-batch2`  
> **Framework**: Corporate 5-Phase Engineering Pipeline

---

## 1. Context & Business Drivers
Modularity axis formula read in corporate-engineer scorecard.py: compliant = <=5 params and <=50 lines (nested included). After slice 10: 647/850 compliant (76.1%); params-only failures down to 26. Batch 2 converts 13 more internal helpers via DTO bundles (plate draw context, scene synthesis/intro inputs, repurpose request, foley act spec) with public APIs untouched, targeting ~77.6% in one PR.

---

## 2. The Socratic Decisions Matrix
- **Param bundles**: DTOs frozen/mutaveis por grupo que viaja junto (plate context, scene synth inputs, intro inputs, summary inputs, repurpose request, foley act spec)
- **Public surface**: Preservada: render_preview_gate e repurpose_to_vertical_short ficam fora; so helpers internos mudam de assinatura
- **Helper compliance**: Todo helper novo nasce conforme: <=5 params, <=50 linhas, tipado, sem retorno dict nu
- **Expand/Contract**: Dataclasses aditivas primeiro; call-sites internos migram na mesma fatia; nenhuma API publica muda

---

## 3. Failure Modes & Resilience Architecture
- ⚠️ Call-site interno esquecido apos troca de assinatura -> TypeError tardio (mitigacao: grep completo + suites das fatias 2-9)
- ⚠️ Helper novo nao-conforme (>5 params ou >50 linhas) anula a conversao (mitigacao: replica local da formula EDD pre/post)
- ⚠️ Logs/prints produtores de efeito reordenados por extracao (mitigacao: log fica no helper da etapa correspondente)

---

## 4. Shift-Left TDD Seeds (Executable Specs)
- [ ] `tests/test_voice_and_audio_engines.py::TestRunPipelineCharacterization (5 testes, verdes pre/post)`
- [ ] `tests/test_sprint10_shorts_and_captions.py::TestShortsRepurposerCharacterization (9 testes, verdes pre/post)`
- [ ] `tests/test_audio_mixer.py::TestFoleyStemCharacterization (10 testes, verdes pre/post)`
- [ ] `tests/test_motion_pipeline.py + tests/test_render_progress.py (hyperframes via suites de motion, verdes pre/post)`
- [ ] `replica local da formula EDD: conformes sobem 647 -> ~660 de 850`
