# Plano de Implementação (DAG) — IMP-0037 / ADR-029: Code Video Generator

> **Ticket**: IMP-0037 · **ADR**: `docs/adr/ADR-029-code-video-generator.md`
> **Branch**: `feat/IMP-0037-code-video-generator` (nunca `main`)
> **Framework**: Corporate Pipeline (Fase 0 → Gate 2 + TDD)
> **Risco**: HIGH (execução de HTML/JS gerado por LLM, TTS/FFmpeg, novos endpoints mutáveis)

---

## 1. Blast Radius

### Novos arquivos
| Arquivo | Papel |
|---|---|
| `src/video/code_video_contracts.py` | DTOs Pydantic v2 `frozen=True, extra="forbid"`: request, brief refinado, resultado, áudio, manifest, erros; pins do Kokoro v1.0 |
| `src/video/kokoro_voices.py` | Bootstrap/verificação do Kokoro v1.0 + vozes PT-BR (download pinado por SHA-256, downloader injetável) e mapeamento idioma→voz/lang |
| `src/video/code_video_prompt.py` | Montagem do prompt estruturado (brief + contrato HTML/GSAP), extração do HTML, validador estático anti-rede/determinismo/limites |
| `src/video/code_video_audio.py` | TTS narração (Edge-TTS pt-BR), OST/SFX locais, mix -14 LUFS/-1 dBTP, mux |
| `src/video/code_video_renderer.py` | Render determinístico Playwright Chromium (seek `window.__timelines.main`) → pipe FFmpeg H.264 |
| `src/video/code_video_generator.py` | Serviço orquestrador (`generate_scene`), resolução de cena Nolan, compilação do motion brief, manifest, locks |
| `src/video/code_video_routes.py` | Rotas FastAPI do dashboard (listar roteiros/cenas, gerar, status) |
| `src/generate_code_videos.py` | CLI e step do pipeline (`--script`, `--scene/--all`, `--prompt`, perfis, dry-run) |
| `src/video/vendor/gsap.min.js` | Cópia vendorizada do GSAP já presente no repositório (checksum em teste) |
| `tests/test_code_video_contracts.py` | Contratos, validações e caos |
| `tests/test_code_video_prompt.py` | Refiner/prompt/validador HTML (anti-rede, determinismo, contrato de timeline) |
| `tests/test_code_video_audio.py` | Plano de áudio, duração/overflow de narração, mix (TTS/ffmpeg mockados) |
| `tests/test_code_video_renderer.py` | Renderer com Playwright/FFmpeg stubados + integração opt-in |
| `tests/test_code_video_generator.py` | Orquestração, manifest, cena Nolan, lock, erros |
| `tests/test_code_video_pipeline.py` | Wiring em `run_pilot_pipeline.py` e resolução no `render_pilot_video.py` |
| `tests/test_code_video_dashboard.py` | Endpoints (TestClient) e path confinement |

### Arquivos modificados
| Arquivo | Mudança |
|---|---|
| `run_pilot_pipeline.py` | Novo step `generate_code_videos.py` na fase visual/Step 3, `visual`, `video`, `all/all-local`; alias `--step code-video`; propaga `--script`/`--shotlist`, perfil e `--production-mix` |
| `src/render_pilot_video.py` | Resolver clipes do manifesto code-video antes do b-roll legado; normalizar IDs (`scene_1`/`scene_01`); não sobrescrever assets legados |
| `src/dashboard/app.py` | Incluir router `code_video_routes` |
| `src/dashboard/static/index.html`, `js/cinema_dash.js`, `css/cinema_dash.css` | Aba "Code Video": roteiro Nolan → cena → gerar/status/preview/download |

Nenhum asset legado em `data/broll` ou `data/audio` é apagado/sobrescrito. Saídas novas ficam em `data/output/code_videos/<episode_slug>/...` (gitignored).

---

## 2. Contratos Formais (`_FrozenDTO`)

- `CodeVideoRequest`: `script_path: str | None`, `scene_id: int | None`, `prompt: str = ""`, `narration: str = ""`, `episode_slug: str = ""`, `profile: Literal["draft","master"] = "draft"`, `aspect_ratio: Literal["16:9","9:16","1:1"] = "16:9"`, `language: str = "pt-BR"`, `voice: str = "pt-BR-AntonioNeural"`, `audio_enabled: bool = True`, `llm_model: str | None = None`, `max_repair_attempts: int = 2`. Invariantes: exige `(script_path + scene_id)` **ou** `prompt`; `1 <= duration_sec <= 120`; slug seguro `[a-z0-9-]+`.
- `CodeVideoBrief`: `scene_id`, `episode_code`, `episode_slug`, `title`, `role`, `language`, `narration`, `duration_sec` (final), `requested_duration_sec`, `width`, `height`, `fps`, `profile`, `aspect_ratio`, `archetype`, `camera_rig`, `on_screen`, `evidence`, `metrics`, `visual_style_hint`, `sound_design`, `refined_prompt`, `source_hash`.
- `CodeVideoHtmlValidation`: `ok`, `errors`, `warnings`, `duration_sec`, `requires_gsap`.
- `CodeVideoAudioResult`: `narration_duration_sec`, `final_duration_sec`, `stems` (narration/ost/sfx), `mix_path`, `lufs`, `true_peak_db`.
- `CodeVideoRenderResult`: `visual_path`, `frame_count`, `fps`, `width`, `height`, `duration_sec`, `render_seconds`, `backend="playwright_chromium_ffmpeg"`.
- `CodeVideoSceneResult`: status, paths (`scene.mp4`, `scene_visual.mp4`, `scene.html`, `brief.json`, `timeline.json`, `qa.json`), `llm_attempts`, warnings, error.
- `CodeVideoManifest`: `episode_slug`, `script_path`, `generator_version`, `scenes[]` (scene_id, sha256 dos artefatos, timing).

Perfis: `draft` = 1280×720@24 (ou 720×1280@24 / 720×720@24); `master` = 1920×1080@30 (1080×1920@30 / 1080×1080@30). Limites: HTML ≤ 400 KB, 1 doc autocontido, duração de timeline = `duration_sec ± 0.05 s`.

---

## 3. DAG de Execução (TDD)

### T1 — Contratos, refiner e prompt (base)
- `code_video_contracts.py` + `code_video_prompt.py`.
- Resolver cena de roteiros Nolan (ambos os schemas) e compilar `SceneMotionBrief` via `motion_brief_compiler` (default ON; sem bypass silencioso).
- Prompt estruturado: inclui brief, contrato HTML/GSAP (`window.__timelines.main` pausada, `window.__dfSeek(t)` injetado), proibições (rede, `Math.random`, `Date.now`, timers), paleta/layout/fontes locais.
- Validador estático: exige timeline, bloqueia URLs externas/fetch/iframe/import, tamanho, duração, scripts proibidos.

### T2 — Renderer determinístico
- `code_video_renderer.py`: Playwright headless viewport fixo, rota que aborta qualquer requisição não `file:`/`data:`/`blob:`, injeta GSAP vendorizado, pausa timeline, loop `t = i/fps`, screenshot PNG → stdin FFmpeg (`libx264`, `yuv420p`, `+faststart`), timeout por etapa.
- Sem fallback procedural silencioso: erro explícito com logs.

### T3 — Áudio da cena (narração + OST + SFX)
- `code_video_audio.py`: **Kokoro ONNX v1.0 default** (`pf_dora` pt-BR; `ensure_kokoro_v1` baixa/verifica `kokoro-v1.0.onnx`/`voices-v1.0.bin` com SHA-256 pinado), mede duração; Edge-TTS `pt-BR-AntonioNeural` como fallback; duração final = `max(duração cena, narração + 0,8 s)`.
- OST procedural (`create_procedural_ost_drone`, `create_procedural_sub_bass_stem`), SFX de `data/sfx/sfx_manifest.json`/`SFXManager` + fallback foley procedural; stems determinísticos.
- Mix via FFmpeg sidechain ducking + `loudnorm -14 LUFS / -1 dBTP` (reuso das fórmulas de `audio_mixer_master.py`).

### T4 — Orquestrador, CLI e pipeline
- `code_video_generator.py`: resolve → TTS → brief → LLM (`opencode run`, injetável, timeout) → valida/repair (≤2) → render → áudio/mux → QA (ffprobe+duração) → manifest atômico; `threading.RLock()` module-level para registry/locks + `ContextVar` de correlação por job/cena (hardening `[CHAOS-001]`).
- `src/generate_code_videos.py`: CLI (`--script/--scene/--all/--prompt/--dry-run/--profile/--production-mix`), exit codes estáveis.
- `run_pilot_pipeline.py`: wiring no Step 3/fase visual; `zero_quota` remove Flow e mantém code-video.
- `render_pilot_video.py`: resolver manifesto + normalização de IDs (`scene_1` ⇄ `scene_01`), sem quebrar b-roll legado.

### T5 — Dashboard
- `code_video_routes.py`: `GET /api/v1/code-video/scripts`, `POST /api/v1/code-video/generate` (202, valida path dentro de `data/scripts`, cena existe, lock/job), `GET /api/v1/code-video/jobs/{task_name}`; reusa SSE de logs e rota segura de mídia para tocar/baixar `scene.mp4`.
- UI na aba "Code Video" (seletor de roteiro → cenas → gerar → progresso/log → player/download), CSS no tema atual e acessibilidade básica (labels, foco, botões desabilitados durante execução).

### T6 — QA, docs e `state.md`
- Rodar suíte completa, `ruff`, `mypy`, secret scan, auditoria de wiring.
- Smoke real opt-in: gerar 1 cena do EP001 com Edge-TTS + render draft; salvar evidências.
- Atualizar `state.md` e (se aprovado) backlog.

---

## 4. Matriz de Trade-offs (resumo)

| Critério | A: Python + HTML/GSAP + Playwright/FFmpeg | B: C++/Rust/Blood | C: HyperFrames CLI/Remotion |
|---|---|---|---|
| Reuso do repo | Alto | Baixo | Médio |
| Qualidade visual | Depende de prompt/refiner/design | Igual (não muda) | Igual |
| Velocidade de render | Limitada por Chromium/encode (nativo) | Overhead menor só se reescrever captura | Similar |
| Custo/manutenção | Baixo | Alto (toolchains, FFI, build) | Médio (Node/deps extras) |
| Offline/zero-quota | Sim | Sim | Exige `npx`/download |

**Decisão**: A. Rust/C++ só como otimização futura orientada a profiling (ex.: compositor de frames), nunca como requisito de qualidade; Blood descartado (experimental, sem ecossistema).

---

## 5. STRIDE / Segurança

- **Spoofing**: rotas mutáveis protegidas pelo middleware `DASHBOARD_ACCESS_TOKEN` existente; geração só recebe script de `data/scripts` (path resolvido e confinado, symlink rejeitado).
- **Tampering**: HTML da LLM validado antes do render; escrita atômica de manifest; hash dos artefatos; saída confinada em `data/output/code_videos/<slug>/`.
- **Repudiation**: manifest com prompt/brief/hash/modelo/versão e logs por cena.
- **Information Disclosure**: sandbox Playwright bloqueia rede e navegação externa; nenhum segredo enviado ao prompt; logs sem credenciais.
- **Denial of Service**: limites de duração (≤120 s), tamanho de HTML, timeout de LLM (180 s), timeout por frame/render, lock por cena, concorrência controlada no runner; `scene_id` e `slug` validados.
- **Elevation of Privilege**: HTML/JS gerado roda apenas no Chromium headless sem capabilities do host; proibido `file://` fora do diretório da cena; subprocessos sempre com lista de args (sem shell).

---

## 6. Chaos Matrix (testes obrigatórios)

1. LLM retorna HTML vazio/sem timeline/URL externa/`fetch`/`Math.random`/acima de 400 KB → validação falha, reparo é chamado até o limite e o erro é propagado sem renderizar.
2. LLM timeout/exit≠0/binário ausente → `CodeVideoGenerationError` clara; nenhum arquivo parcial no destino final.
3. Timeline com duração divergente (> ±0.05 s) → reparo/erro.
4. Playwright/Chromium ausente ou crash no meio dos frames → processo FFmpeg encerrado, saída parcial removida.
5. FFmpeg retorna exit≠0 → erro, sem `scene.mp4` válido.
6. Narração maior que a duração pedida → duração final estendida; nunca corta fala.
7. Narração vazia/texto só espaços → cena muda/video-only conforme `audio_enabled`, sem chamar TTS.
8. Edge-TTS offline/falha → erro claro (ou fallback configurado), sem cena sem áudio silenciosamente.
9. Script inexistente/schema inválido/cena fora do range → validação antes de qualquer efeito colateral.
10. Path traversal em `script_path`/`episode_slug` (`..`, absoluto, drive letter, symlink) → rejeitado.
11. Duas requisições concorrentes para a mesma cena → lock garante uma execução/arquivo consistente.
12. `scene_1` vs `scene_01` no render → ambos resolvem para o clipe correto; b-roll legado permanece intacto.
13. **`[CHAOS-001] test_chaos_vuln_001_1` (dialectic 1.5/1.7, severidade CRITICAL)** — acesso concorrente ao estado compartilhado do job/registry (`_SCENE_LOCKS`, metadados de task, contadores de tentativa) protegido por `threading.RLock()` + `ContextVar` para correlação de job/cena, com DTOs imutáveis (`frozen=True`) e escrita atômica; o teste dispara N threads concorrentes na mesma cena e valida ausência de corrupção/dupla renderização/estado parcial.

---

## 7. Matriz de Contratos TDD (RED → GREEN)

- [ ] `contracts`: `CodeVideoRequest` congela/extra=forbid, exige script+cena ou prompt, valida duração/perfil/aspect/slug.
- [ ] `contracts`: perfis `draft`/`master` derivam resolução/fps corretos por aspect ratio.
- [ ] `prompt`: `build_code_video_prompt` inclui brief refinado (arquétipo, headline, câmera, duração) e contrato HTML.
- [ ] `prompt`: `extract_html_from_llm_output` aceita markdown fence/JSON `--format json` e texto puro.
- [ ] `prompt`: `validate_scene_html` rejeita rede/`fetch`/iframe/`Math.random`/`Date.now`/timers/URL externa e HTML grande; aceita timeline válida.
- [ ] `prompt`: `build_repair_prompt` inclui erros específicos do validador.
- [ ] `brief`: resolver cena funciona nos dois schemas Nolan (`episode_id/scenes` e `project_id/scenes`) e compila via `motion_brief_compiler`.
- [ ] `brief`: duração final estende para `narration + 0.8s` quando necessário e nunca encurta.
- [ ] `audio`: `build_audio_plan` escolhe stems/duração; TTS vazio não chama engine; overflow é tratado.
- [ ] `audio`: `mix_scene_audio` monta filtro com sidechain + loudnorm -14 LUFS/-1 e propaga erro de FFmpeg.
- [ ] `renderer`: com Playwright stubado, seek é chamado por frame (`ceil(duration*fps)`), pipe PNG → FFmpeg, args corretos; falha limpa resíduos.
- [ ] `generator`: dry-run não chama LLM/Playwright/FFmpeg e retorna brief/plano; geração feliz escreve todos os artefatos + manifest atômico; reparo até 2 tentativas; lock por cena.
- [ ] `pipeline`: `run_pilot_pipeline` inclui `generate_code_videos.py` na fase visual e sob `zero_quota` remove Flow mas mantém o gerador; propaga `--script`.
- [ ] `render`: resolução prefere clipe do manifesto e normaliza `scene_1`/`scene_01`; assets legados intactos.
- [ ] `dashboard`: `GET /scripts` lista roteiros Nolan de `data/scripts`; `POST /generate` valida path/cena e retorna 202; path traversal → 400/403; rota de status reporta sucesso/erro.
- [ ] `ui`: `index.html` contém a aba "Code Video" e os controles essenciais referenciados pelo JS.

---

## 8. Rollback & Recuperação

- Toda a feature é aditiva (expand-only): remover novos módulos/rotas/aba e reverter as linhas de wiring em `run_pilot_pipeline.py`/`render_pilot_video.py`/`app.py`.
- Se um teste falhar após 3 tentativas de correção cirúrgica, interromper e reportar diagnóstico.
- Nenhum commit/push na `main`; branch `feat/IMP-0037-code-video-generator`; PR somente após Gate 2.

---

## 9. Fora de escopo desta entrega

- Reescrita nativa em C++/Rust/Blood (descartado por ADR; profiling futuro).
- Geração de vídeo por difusão ou integração Flow/MiniMax/RunningHub.
- Edição não-linear/trim interativo no dashboard, legendas queimadas por cena, ou publicação automática.
- Substituição do mixer global do episódio; a integração preserva o pipeline atual e usa o manifesto para não duplicar áudio.
