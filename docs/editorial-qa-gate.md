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

## Contratos do slice EP001 (IMP-0035)

`src/video/ep001_slice_contracts.py` trava, de forma testável, as correções P1 do slice:

- **Copy factual:** a narração diz queda para ~30 MWt e estabilização em ~200 MWt, coerente com o gráfico; removida a formulação causal imprecisa sobre falhas de projeto.
- **Ritmo/J-cut:** `build_slice_schedule` deriva cortes visuais de durações reais, com gap curto entre a frase contínua dos shots 02→03 e J-cut de 0,30 s (áudio entra antes do corte de imagem). `trim_silence_bounds` remove silêncio de cabeça/cauda de cada fala medida.
- **HUD:** em `master`, timecode/debug somem e reconstruções não usam o selo “DESCLASSIFICADO”; em `draft`, timecode e tarja de draft são permitidos. Margens seguras 36/64/44/64 e fonte mínima de 18 px.
- **Gráfico RBMK:** AZ-5 aparece antes da excursão (`>30.000 MWt*`, com asterisco correspondente no rodapé), eixo X categórico/não proporcional explícito com quebras `32 min · 23 min · 36 s · 4 s`, eixo Y em padrão PT-BR e referências semânticas (`700 MWt — mínimo permitido`, `3.200 MWt — nominal`); `200 MWt` é rotulado uma única vez.
- **Cards:** três artefatos curtos, terminologia única (`mínimo permitido`; sem `SCRAM` solto), corpo ≤16 palavras por cartão.

Os builders `shot03_html`/`shot04_html` geram os frames determinísticos a partir dessas specs; renderização completa com assets externos continua sendo responsabilidade do runner do episódio.

## Regras editoriais ainda não automatizadas

A auditoria humana/visual continua necessária para:

- colisão par-a-par entre texto SVG e linhas/caminhos em pixels renderizados;
- J-cuts/L-cuts percebidos no áudio final (prosódia/continuidade entre shots);
- contraste real de texto sobre foto/cortiça em frames finais;
- troca de assets provisórios por arquivo histórico/I2V real;
- LUT única e continuidade de temperatura de cor entre shots.
