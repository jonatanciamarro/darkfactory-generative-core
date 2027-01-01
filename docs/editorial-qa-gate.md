# Editorial QA Gate

Gate determinístico para impedir que falhas editoriais recorrentes cheguem ao render final.

## O que é validado

O módulo `src/video/editorial_qa.py` é propositalmente puro (sem FFmpeg, browser ou rede) e cobre:

1. **Encoding UTF-8 / mojibake**
   - Detecta `U+FFFD` e padrões como `RECONSTRU??O`, `POT?NCIA`.
   - Strings com URL (`https://...?query=...`) são ignoradas para não confundir query string com texto corrompido.

2. **Relógio sound-first**
   - `build_sequential_cue_schedule(durations)` gera cues sem sobreposição a partir da duração real medida de cada fala.
   - `validate_editorial_package(..., timeline_path=...)` lê o JSON de timeline (`cues` ou `lines`, com `startSec/endSec`) e falha se duas narrações se sobrepuserem.

3. **Semântica visual do episódio EP001/RBMK**
   - Para `episode_id == "EP001"` ou títulos Chernobyl/RBMK, campos visuais não podem reaproveitar metáforas legadas de radar/sonar/órbita (`radar`, `sonar`, `orbital`, `COSMOS`).
   - Toda cena precisa de narração não vazia e `duracao_sec`/`estimated_duration_sec` positiva.

4. **QA de mídia**
   - `scripts/qa_frame_audit.py` usa o facade do FFmpeg e o `MotionQAInspector`/FFmpeg para detectar frames congelados, segmentos pretos, loudness e silêncio de cauda.

## Uso

```powershell
# Gate editorial do shotlist (e timeline opcional)
.\venv\Scripts\python.exe src\editorial_qa_gate.py `
  --shotlist data\scripts\ep001_chernobyl_ptbr_shotlist.json `
  --timeline data\output\ep001_slice_15s\timeline_soundfirst.json

# QA técnico do vídeo
.\venv\Scripts\python.exe scripts\qa_frame_audit.py `
  data\output\ep001_slice_15s\ep001_slice_soundfirst_master.mp4 `
  --contact-sheet data\output\ep001_slice_15s\qa_contact.jpg `
  --strict --target-lufs -14 --max-tail-silence 1.2
```

Saída JSON:

```powershell
.\venv\Scripts\python.exe src\editorial_qa_gate.py --shotlist <shotlist.json> --json
```

## Pipeline

O `run_pilot_pipeline.py` expõe:

```powershell
python run_pilot_pipeline.py --step editorial-qa --shotlist <shotlist.json>
```

O passo também foi incluído nos fluxos `--step video` e `--step all`/`all-local`, antes do `fact_check_gate.py`.

## Regras editoriais ainda não automatizadas

A auditoria humana/visual continua necessária para:

- colisão par-a-par entre texto SVG e linhas/caminhos;
- J-cuts/L-cuts e silêncio intra-frase;
- número de selos/disclaimers simultâneos por plano;
- contraste e tamanho mínimo de texto em frames renderizados;
- troca de assets provisórios por arquivo histórico/I2V real;
- LUT única e continuidade de temperatura de cor entre shots.
