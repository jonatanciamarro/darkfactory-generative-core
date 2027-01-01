# ADR-027: Zero-Quota Offline-First Production Mode

- **Status**: Proposto (aprovado em Gate 1; implementação pendente)
- **Data**: 2026-12-31
- **Autores / Decisores**: Usuário (Owner) + OpenCode Agent (Staff+ proposal)
- **Ticket / Contexto**: Dor operacional: cotas grátis esgotadas/insuficientes para Flow/RunningHub/Suno/imagens/vídeos; necessidade de produzir episódios sem GPU e em PC lento.

---

## 1. Contexto e Declaração do Problema
O DarkFactory depende de provedores com cota (Google Flow, RunningHub, Flow Music/Suno) para gerar vídeos, imagens e música. As cotas grátis disponíveis não são suficientes nem para 1 episódio completo, bloqueando a produção. O projeto já possui peças offline relevantes (`--no-ai-shots`/skeleton-first, `production_mix` ai/motion/broll_archive, Ken Burns/FFmpeg no renderer, pesquisa de mídia pública em Wikimedia/Internet Archive/NASA, narração local Kokoro/Edge-TTS, SFX local/procedural, motion por código Cinetic e `scripts/render_evidence_board_motion.py`).

O AGENTS.md atual declara Flow/Cinetic/CosyVoice como ALWAYS ON, o que entra em conflito com a operação real sem cotas. É necessária uma decisão explícita de política e contratos.

---

## 2. Drivers de Decisão
- [x] Confiabilidade e Tolerância a Falhas (produção não pode parar por cota)
- [x] Latência e Escalabilidade (PC lento/sem GPU; render rápido)
- [x] Facilidade de Manutenção e Débito Técnico (reusar skeleton-first/Cinetic/FFmpeg)
- [x] Segurança e Compliance Corporativo (licença de mídia, sem segredos, sem gasto acidental de cota)
- [x] Tempo de Entrega (Time-to-Market) (desbloquear produção imediata)

---

## 3. Opções Consideradas

### Opção A: Offline-First por padrão + Premium manual opcional (Escolhida)
- **Descrição**: Perfil padrão `zero-quota` (sem chamadas a provedores com cota). Vídeo/imagens via arquivo público/PD + stock royalty-free (Pexels/Pixabay/Mixkit) + motion por código (Cinetic/Ken Burns/FFmpeg) com cache/manifesto de licença. Música/SFX via SFX local (`data/sfx/`), beds procedurais e trilhas com licença explícita (YouTube Audio Library/FMA CC/Incompetech CC-BY/Mixkit); Flow Music/Suno só manual no perfil premium. Narração offline local (Kokoro/Edge-TTS). Perfil `hybrid-premium` habilita Flow/RunningHub/Suno apenas por flag/perfil explícito. Lane opcional manual "Kaggle 2x T4" para hero shots (candidatos LTX-Video/Wan 1.3B; não assumir MiniMax H3 local).
- **Prós**:
  - (+) Desbloqueia produção com custo zero e sem GPU; previsível em PC lento.
  - (+) Reusa infraestrutura existente (skeleton-first, Cinetic, renderer FFmpeg, PD research, Kokoro/Edge).
  - (+) Compliance de licença rastreável (manifesto por asset).
- **Contras**:
  - (-) Realismo "Veo-like" limitado; depende de curadoria de acervo/stock.
  - (-) Exige ajuste de policy no AGENTS.md e disciplina de licenciamento.

### Opção B: 100% offline permanente
- **Descrição**: Remover completamente Flow/RunningHub/Suno do caminho de produção.
- **Prós**:
  - (+) Simplicidade operacional máxima; zero risco de cota.
- **Contras**:
  - (-) Perde opção de hero shots premium quando houver cota/compute disponível.

### Opção C: Manter ALWAYS ON atual
- **Descrição**: Manter Flow/Cinetic/CosyVoice como ALWAYS ON e apenas melhorar fallbacks internos.
- **Prós**:
  - (+) Sem mudança de policy.
- **Contras**:
  - (-) Contradição com realidade sem cotas; produção permanece bloqueada.

---

## 4. Decisão Escolhida & Justificativa
Escolhida a **Opção A**. Ela cura a dor imediata (zero cota/GPU) sem destruir o caminho premium. A seleção por perfil/flag evita consumo acidental de cota (critério do usuário). Motion investigativo por código permanece central (Cinetic + `scripts/render_evidence_board_motion.py`: quadro de cortiça 3D, câmera contínua, cards/pins/fios vermelhos, teletype, radar, mapa/diagrama, textura fotográfica, vinheta/film grain). MiniMax H3 local não é assumido; Kaggle 2x T4 entra como lane manual opcional para hero shots.

Trade-offs aceitos: menor fotorealismo generativo no padrão; maior esforço de curadoria/licença de assets.

---

## 5. Consequências & Impactos
- **Positivas**:
  - Produção possível sem cotas pagas; pipeline determinístico e auditável.
  - Reuso de SFX locais (`data/sfx/`) e motores já existentes.
- **Negativas / Riscos a Mitigar**:
  - Risco de licença/atribuição incorreta -> **manifesto obrigatório** (source_url, license_type, attribution, sha256).
  - Risco de gasto acidental de cota -> **default zero-quota + flag manual premium + bloqueio por policy**.
  - Risco de qualidade visual inconsistente -> templates Cinetic/Ken Burns/LUT + QA de resolução/licença.
  - Risco de path traversal/download malicioso -> allowlist de domínios + sanitização de path em `data/` + limite de tamanho/MIME.
  - Risco de drift de policy -> atualizar `AGENTS.md`/README e teste de contrato para perfil default.

## 6. Contratos (MVP proposto)
- `ProductionProfileName` = `zero_quota | hybrid_premium`
- `AssetSource` = `ai_video | motion | broll_archive | stock_free | kaggle_hero`
- `LicenseType` = `public_domain | cc0 | cc_by | royalty_free | yt_audio_library | local_owned`
- `MediaLicenseRef` (frozen DTO): source_name, source_url, license_type, attribution, proof_path
- `MediaAssetManifest` (frozen DTO): asset_id, kind, local_path, sha256, license, duration_s, width, height, tags
- `ZeroQuotaProfile` (frozen DTO): allow_ai_video/flow_music/suno/runninghub=false, allow_kaggle_hero=true (manual), require_license_manifest=true

## 7. Plano de Implementação (após Gate 1 de código)
1. Atualizar policy/docs (`AGENTS.md`, README) para Opção A.
2. TDD RED: contratos de perfil/licença + bloqueio de provider premium no zero-quota + manifesto.
3. Implementar seleção de perfil em `run_pilot_pipeline.py`/`production_mix.py` e ingestão PD/stock com manifesto.
4. Integrar catálogo SFX local existente + música CC/procedural com registro de licença.
5. Pre-flight + auditoria + PR.

## 8. Rollback
Reverter PR (git revert), restaurar perfil anterior e manter providers premium atrás de flag. Sem migração destrutiva (manifestos append-only em JSON).
