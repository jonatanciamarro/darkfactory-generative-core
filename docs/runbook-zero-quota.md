# Runbook Zero-Quota (ADR-027)

Modo padrão do DarkFactory para produzir episódios **sem consumir cota** de provedores premium (Flow/RunningHub/Suno/image/video). Perfil premium continua disponível apenas por opt-in manual.

## 1) Perfis de produção

- `zero_quota` (default recomendado): **offline-first**. Bloqueia etapas premium de vídeo (`auth_gate.py`/`google_flow_bot.py`), usa motion/Cinetic + b-roll/arquivo local + fallback local/procedural no render, e música procedural local.
- `hybrid_premium` / perfis híbridos: uso manual, só quando houver cota/sessão explicitamente liberada.

Contrato de código:
- `src/production_mix.py` (`zero_quota`, `music_mode_for_profile`)
- `run_pilot_pipeline.py` (`--production-mix`, remoção de etapas premium em `zero_quota`)
- `src/audio_mixer_master.py` (`--production-mix`, OST procedural em `zero_quota`)
- `src/render_pilot_video.py` (`--production-mix`, fallback local em `zero_quota`)

## 2) Comandos (smoke / dry-run)

Validar planejamento sem gastar cota:

```powershell
.\venv\Scripts\python.exe run_pilot_pipeline.py --phase all --production-mix zero_quota --no-ai-shots --dry-run
```

Render local/offline-first (quando houver assets locais/b-roll/áudio):

```powershell
.\venv\Scripts\python.exe src\render_pilot_video.py --production-mix zero_quota --script data\scripts\seu_shotlist.json
```

Mixer com música procedural local (sem Flow/Suno):

```powershell
.\venv\Scripts\python.exe src\audio_mixer_master.py --production-mix zero_quota
```

> Em `zero_quota`, o pipeline remove `auth_gate.py` e `google_flow_bot.py` automaticamente e não passa flags não suportadas para scripts filhos.

## 3) Música / SFX / licenças

### Música (zero-quota)
- O mixer gera OST procedural local quando `--production-mix zero_quota`.
- Não usar Flow Music/Suno em modo zero-quota.

### SFX/música locais (catálogo fail-closed)
- Scanner: `src/video/audio_license_catalog.py`
- Sidecar de licença (JSON): `data/audio/license_overrides.json`
- Regra: **só entra no manifesto** arquivo com regra de licença explícita (hash SHA-256 + path relativo POSIX). Sem regra => rejeitado (`missing_license_override`).

Exemplo de sidecar:

```json
{
  "rules": [
    {
      "path_glob": "data/sfx/generated_foley/**",
      "kind": "sfx",
      "source_name": "darkfactory_generated_foley",
      "source_url": "local://user-declared/generated_foley",
      "license_type": "local_owned",
      "attribution": "Procedural/generated foley local pack; free use declared by user (R2/C2)"
    }
  ]
}
```

Uso programático:

```python
from pathlib import Path
from src.video.audio_license_catalog import scan_audio_license_catalog, append_audio_license_catalog

report = scan_audio_license_catalog([Path('data/sfx')], Path('data/audio/license_overrides.json'))
append_audio_license_catalog(report, Path('data/processed/audio_license_manifest.json'))
print(len(report.accepted), len(report.rejected))
```

**Nota R2/C2 (declaração do usuário):** os packs locais podem ser marcados como `local_owned` quando o usuário declara ter direito/licença de uso (ex.: “free internet pack”). Isso é *self-attested* e **não substitui prova legal**. Para segurança máxima no YouTube, prefira fontes com licença pública clara e registre URL/atribuição.

## 4) Manifesto de mídia PD/stock (fatia 7)

- Contratos: `src/video/media_manifest.py`
- Pesquisa/normalização: `src/video/public_domain_research.py`
- Política: metadata-only por padrão (sem download automático), URL allowlist HTTPS, licença explícita obrigatória.
- Fontes suportadas no código: Wikimedia, Internet Archive, NASA, LOC/NARA, Pexels/Pixabay/Mixkit (keys opcionais por env; fail-safe sem chave).

## 5) APIs free úteis (sem gastar cota premium de vídeo)

- **Pexels API** (fotos/vídeos): já suportada para metadata; configurar `PEXELS_API_KEY` no `.env` local.
- **Pixabay API** (fotos/vídeos/áudio): configurar `PIXABAY_API_KEY` no `.env` local.
- **Freesound API** (SFX, licenças CC): usar apenas itens com licença explícita e manter atribuição.
- **Jamendo API** (música CC): respeitar licença/atribuição.
- **Openverse API** (busca CC): útil para mídia com licença.

Nunca commitar `.env`/segredos. O `.env` local já está gitignored.

## 6) Lane manual opcional (Kaggle 2xT4)

Usar apenas manualmente para hero shots, quando necessário. Não assumir MiniMax H3 local. Não acionar automaticamente no `zero_quota`.

## 7) Troubleshooting

- **Pipeline tenta Flow/Auth:** verifique `--production-mix zero_quota` e ausência de override manual premium.
- **Áudio rejeitado no catálogo:** falta regra no `data/audio/license_overrides.json` para o glob do arquivo.
- **Sem key de API de stock:** comportamento esperado é fail-safe (fonte pulada), sem quebrar o pipeline.
- **Cota premium:** não rode perfis premium sem habilitação manual explícita.
