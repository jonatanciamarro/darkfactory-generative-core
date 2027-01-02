# ADR-029: Code Video Generator — Cenas Renderizadas a partir de Código Escrito por LLM

- **Status**: Proposto (aguardando Gate 1)
- **Data**: 2027-01-01
- **Autores / Decisores**: Usuário (Owner) + OpenCode Agent (Staff+)
- **Ticket / Contexto**: `IMP-0037` — substituir a geração de vídeo por difusão (Flow/MiniMax/Seedance) por cenas escritas em código por uma LLM na etapa visual do pipeline DarkFactory (Step 3), com narração, trilha e SFX por cena.

---

## 1. Contexto e Declaração do Problema

O DarkFactory hoje depende de provedores com cota (Google Flow/Veo, RunningHub/MiniMax) na etapa de geração visual. Mesmo com o perfil `zero_quota` (ADR-027), o material visual resultante é limitado a motion templates fixos (Cinetic/Argon/Netflix) e b-roll local; não existe um gerador que aceite a descrição de uma cena e produza um vídeo autoral como Flow/MiniMax/Seedance.

O usuário quer um **gerador de vídeo por código**: o roteiro já é produzido pelo Nolan e dividido em cenas de X segundos; cada cena entra nesse gerador, que usa uma LLM para escrever o código visual da cena (em vez de difusão), renderiza em vídeo e adiciona os efeitos de áudio (**narração TTS + trilha + SFX**) já no clipe da cena. O pipeline geral continua o mesmo, porém a **fase 3 (geração visual)** passa a usar esse gerador; o acesso deve existir tanto por **CLI** quanto pelo **Cinema Dashboard (:8502)**.

Requisitos confirmados em `grill` (Gate 1):
1. Interface: CLI + Dashboard agora.
2. Áudio: narração + trilha + SFX já nesta versão.
3. Roteiro/cena: vem do Nolan (roteiro → cenas de X segundos); cada cena gerada já com áudio/SFX.
4. Integração: direta ao Nolan (lê os roteiros/artefatos gerados em `data/scripts/`).
5. Pipeline: mesmo fluxo, mas na fase 3 usa o gerador por código.
6. Prompt: passa pelo **refiner estruturado do Motion Brief** antes de chegar à LLM de código.
7. Linguagem/stack: usuário perguntou sobre C++/Rust/Blood — decisão nesta ADR.

---

## 2. Drivers de Decisão

- [x] Confiabilidade e Tolerância a Falhas (render determinístico, validação pré-render, sem fallback silencioso)
- [x] Latência e Escalabilidade (render local CPU, reutilizar Chromium/FFmpeg nativos, cena-a-cena)
- [x] Facilidade de Manutenção e Débito Técnico (reusar compilador de motion brief, mixer, SFX, runner do dashboard)
- [x] Segurança e Compliance (HTML/JS gerado por LLM executado em sandbox sem rede; path confinement; sem segredos novos)
- [x] Tempo de Entrega (zero novos runtimes pesados; Python + HTML/GSAP + Playwright + FFmpeg já presentes)

---

## 3. Opções Consideradas

### Opção A: Orquestração Python + cena código HTML/CSS/JS/GSAP + Chromium/FFmpeg (Escolhida)
- **Descrição**: A LLM local (`opencode run`, já configurada no ambiente) recebe o `SceneMotionBrief` compilado/refinado + dados da cena Nolan e devolve um HTML autocontido com timeline GSAP pausada (`window.__timelines["main"]`). Um renderer Python (Playwright Chromium + FFmpeg) faz seek determinístico frame a frame e gera o MP4. A camada de áudio Python sintetiza narração com **Kokoro-82M ONNX local como default** (modelo `kokoro-v1.0.onnx` + `voices-v1.0.bin`, vozes PT-BR `pf_dora`/`pm_alex`/`pm_santa` com bootstrap verificado por SHA-256; Edge-TTS pt-BR fica como fallback), OST procedural, SFX locais e masteriza a -14 LUFS / -1 dBTP.
- **Prós**:
  - (+) Reutiliza 100% da stack offline já instalada e testada (Playwright/Chromium, FFmpeg, GSAP vendorizado, `audio_mixer_master`, `SFXManager`, motion brief compiler, runner do dashboard).
  - (+) O código gerado é inspecionável/reprodutível (HTML + brief + manifest + stems salvos por cena) e determinístico no render.
  - (+) Zero quota; não exige compilar toolchains nativas nem criar ecossistema novo.
  - (+) Qualidade visual evolui por prompt/design system/QA, sem reescrever motor.
- **Contras**:
  - (-) Captura headless é mais lenta que um compositor nativo (mitigável com perfil `draft` 1280×720@24 e limites de duração).
  - (-) Depende de Chromium/Playwright presentes no ambiente.
  - (-) HTML/JS gerado por LLM exige validação e sandbox rigorosos.

### Opção B: Motor/renderizador nativo em C++, Rust ou Blood
- **Descrição**: Reescrever o renderizador (e/ou a geração de cena) em C++/Rust/Blood para "mais velocidade e qualidade".
- **Prós**:
  - (+) Potencial de reduzir overhead de captura/composição em cenários de altíssimo volume.
- **Contras**:
  - (-) O gargalo real do pipeline atual é a rasterização no Chromium + encode H.264 (FFmpeg já é C/C++ nativo), não o orquestrador Python.
  - (-) Qualidade visual vem do design/prompt/refiner/QA, não da linguagem hospedeira.
  - (-) Custo de build/portabilidade/depuração e perda de reuso de todo o ecossistema Python (áudio, brief compiler, dashboard, testes).
  - (-) "Blood" é linguagem experimental sem ecossistema maduro para Chromium/FFmpeg/áudio; risco inaceitável para produção.
  - (-) A cena gerada pela LLM continua sendo lógica visual/código de layout/animação — escrevê-la em C++/Rust não a torna mais rápida (é limitada por frames e encode) nem melhor visualmente.

### Opção C: HyperFrames CLI (`npx @heygen/hyperframes`) ou Remotion (Node/React)
- **Descrição**: Usar um renderizador Node de terceiros em vez de Playwright direto.
- **Prós**:
  - (+) Contrato de timeline HyperFrames já conhecido pelo repositório.
- **Contras**:
  - (-) `hyperframes` não está instalado globalmente; `npx` exigiria rede/download e novo runtime Node no fluxo offline.
  - (-) Remotion adiciona dependência/bundler e licença própria; o repo já tem padrão Playwright seek + pipe FFmpeg (Argon) testado.

---

## 4. Decisão Escolhida & Justificativa

**Opção A** — Python orquestra; a LLM escreve a cena em **HTML/CSS/JS/GSAP**; render determinístico via **Playwright Chromium → FFmpeg**; áudio por cena via stack local (Kokoro ONNX v1.0 com vozes PT-BR como default + Edge-TTS fallback + OST/SFX procedurais + mix -14 LUFS/-1 dBTP). **Não** reescrever em C++/Rust/Blood nesta fase: não há ganho de qualidade e o gargalo é nativo (Chromium/encode); Rust/C++ só entrariam, se profiling comprovar, como compositor de frames opcional no futuro.

O **refiner do Motion Brief faz sentido e passa a ser obrigatório**: o prompt bruto da cena nunca vai direto para a LLM de código. O fluxo é `cena Nolan → SceneMotionBrief (motion_brief_compiler, já default ON) → CodeVideoBrief refinado → prompt estruturado → LLM → HTML/GSAP → validação → render → áudio → QA`. O brief trava arquétipo, câmera, copy de tela, evidências/métricas e tokens de estilo, reduzindo alucinação visual e mantendo regras editoriais já testadas.

**Contrato de integração resumido**:
- Entrada principal: roteiro Nolan em `data/scripts/` (schema canônico PT-BR `episode_id/scenes` ou manifesto Nolan `project_id/scenes`), cena escolhida; modo avulso opcional `--prompt` usa o mesmo motor.
- Ordem de geração: resolver cena → TTS narração → medir duração → duração final = `max(duração da cena, narração + 0,8 s)` → compilar brief → código LLM (até 2 reparos) → validar → render visual → OST/SFX/mix (-14 LUFS, -1 dBTP) → mux → QA → manifest.
- Saídas por cena em `data/output/code_videos/<episode_slug>/scene_<NN>/`: `scene.mp4` (com áudio), `scene_visual.mp4`, `scene.html`, `brief.json`, `timeline.json`, stems de áudio, `qa.json` e `manifest.json` do episódio.
- Pipeline: novo step `generate_code_videos.py` entra na fase visual/Step 3 (`run_pilot_pipeline.py`); sob `zero_quota` (sem Flow) ele é a geração visual. O render final resolve os clipes pelo manifesto antes do b-roll legado (sem sobrescrever assets antigos); correção do mismatch `scene_1` vs `scene_01` no resolver de cenas.
- Dashboard: nova aba "Code Video" com seletor de roteiro Nolan → lista de cenas (duração/narração) → Gerar cena → status/log SSE → player e download.

---

## 5. Consequências & Impactos

- **Positivas**:
  - Geração visual autoral 100% offline/zero-quota com áudio completo por cena.
  - Reuso máximo do repositório (motion brief, TTS, mixer, SFX, runner, dashboard).
  - Artefatos auditáveis e determinísticos (HTML/brief/stems/manifest).
- **Negativas / Riscos a Mitigar**:
  - HTML/JS de LLM pode falhar ou tentar rede → validação estática + bloqueio de rotas no Playwright + timeout + até 2 reparos + fail-closed.
  - Kokoro PT-BR exige modelo/vozes v1.0 (~338 MB) não presentes no bundle v0.19 → bootstrap `ensure_kokoro_v1` com URLs oficiais e SHA-256 pinados (download único autorizado pelo usuário); offline sem arquivos → erro explícito com instrução; Edge-TTS (sem cota, exige rede) é fallback.
  - Render headless pode ser lento em cenas longas → perfil `draft` default, limites de duração, medição de tempo por cena.
  - Integração com render final e áudio global não pode duplicar narração → clipes são autocontidos; pipeline usa `scene_visual.mp4` se o mix global for a fonte de áudio, ou concatenação dos `scene.mp4` no modo autocontido (documentado e testado).
  - Acesso via dashboard dispara processos → path confinement em `data/scripts`, validação de cena, token opcional já existente, lock por cena.

---

## 6. Hardening Adversarial (Dialectic 1.5–1.7)

O loop dialético (`corporate-engineer dialectic`, risco HIGH) retornou `HARDEN_REQUIRED` com 1 vulnerabilidade CRITICAL: acesso concorrente a estado compartilhado. Transcendência adotada: DTOs imutáveis (`frozen=True, extra="forbid"`), `threading.RLock()` module-level para locks/registry de cenas, `ContextVar` para correlação de job/cena, escrita atômica de manifest/artefatos e teste de caos obrigatório `[CHAOS-001] test_chaos_vuln_001_1` (N threads concorrentes na mesma cena). A re-verificação pós-hardening é o próprio TDD da Fase 2 (RED do teste de caos antes da implementação).

---

## 7. Referências

- `docs/adr/ADR-027-zero-quota-offline-first-production-mode.md`
- `src/video/motion_brief_compiler.py`, `src/video/motion_contracts.py`
- `src/video/argon_documentary_motion.py` (padrão Playwright seek + pipe FFmpeg)
- `src/audio_mixer_master.py` (OST/Foley/Sub-bass procedurais, ducking, loudnorm)
- `scripts/qa_frame_audit.py`, `src/editorial_qa_gate.py`
- `docs/plans/imp-0037-code-video-generator-plan.md`
