"""DarkFactory Code Video Generator — CLI do Step 3 (IMP-0037 / ADR-029).

Gera cenas de vídeo por código (LLM escreve HTML/GSAP a partir do Motion Brief
refinado) com narração Kokoro PT-BR, trilha/SFX procedurais e mix -14 LUFS.

Exemplos:
    python src/generate_code_videos.py --list-scripts
    python src/generate_code_videos.py --script data/scripts/ep001.json --scene 3
    python src/generate_code_videos.py --script data/scripts/ep001.json --all --dry-run
    python src/generate_code_videos.py --prompt "Mapa de Chernobyl com linhas vermelhas" \
        --narration "A usina ficava no norte da Ucrânia." --duration 12
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.video.code_video_contracts import (
    DEFAULT_KOKORO_VOICE,
    AspectRatio,
    CodeVideoRequest,
    VideoProfile,
)
from src.video.code_video_generator import (
    CodeVideoGeneratorError,
    generate_scene,
    list_script_summaries,
    plan_scene,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="DarkFactory Code Video Generator (prompt/cena Nolan -> HTML/GSAP -> MP4)."
    )
    parser.add_argument("--script", help="Caminho do roteiro Nolan/shotlist JSON.")
    parser.add_argument("--scene", type=int, help="Número da cena (uma única).")
    parser.add_argument("--scenes", help="Lista de cenas separada por vírgula (ex.: 1,2,3).")
    parser.add_argument("--all", action="store_true", help="Gerar todas as cenas do roteiro.")
    parser.add_argument("--limit-scenes", type=int, default=0, help="Limitar às N primeiras cenas.")
    parser.add_argument("--teaser", action="store_true", help="Atalho para as 3 primeiras cenas.")
    parser.add_argument("--prompt", default="", help="Prompt visual avulso (modo sem roteiro).")
    parser.add_argument("--narration", default="", help="Narração no modo prompt avulso.")
    parser.add_argument("--duration", type=float, default=15.0, help="Duração no modo prompt.")
    parser.add_argument("--episode-slug", default="", help="Slug do episódio/diretório de saída.")
    parser.add_argument(
        "--profile",
        choices=[p.value for p in VideoProfile],
        default=VideoProfile.DRAFT.value,
        help="Perfil de render (draft=720p24, master=1080p30).",
    )
    parser.add_argument(
        "--aspect",
        choices=[a.value for a in AspectRatio],
        default=AspectRatio.WIDESCREEN.value,
        help="Aspect ratio do palco.",
    )
    parser.add_argument("--language", default="pt-BR")
    parser.add_argument("--voice", default=DEFAULT_KOKORO_VOICE, help="Voz Kokoro (pf_dora/pm_alex/...).")
    parser.add_argument(
        "--tts-engine",
        choices=["kokoro", "edge", "none"],
        default="kokoro",
        help="Engine de narração (default: Kokoro local PT-BR).",
    )
    parser.add_argument("--no-audio", action="store_true", help="Gerar apenas o vídeo mudo.")
    parser.add_argument("--llm-model", default=None, help="Modelo para o `opencode run`.")
    parser.add_argument("--max-repair-attempts", type=int, default=2)
    parser.add_argument("--output-root", default=None, help="Diretório raiz de saída.")
    parser.add_argument(
        "--production-mix",
        default="zero_quota",
        help="Aceito por compatibilidade com o orquestrador (o gerador é sempre local).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Apenas resolve e planeja.")
    parser.add_argument("--json", action="store_true", help="Imprime resultado em JSON.")
    parser.add_argument("--list-scripts", action="store_true", help="Lista roteiros Nolan disponíveis.")
    return parser


def _scene_ids(args: argparse.Namespace, data_scene_count: int) -> list[int]:
    if args.scene is not None:
        return [args.scene]
    if args.scenes:
        ids = [int(part) for part in args.scenes.split(",") if part.strip()]
        return ids
    if args.teaser:
        return list(range(1, min(3, data_scene_count) + 1))
    if args.limit_scenes and args.limit_scenes > 0:
        return list(range(1, min(args.limit_scenes, data_scene_count) + 1))
    if args.all:
        return list(range(1, data_scene_count + 1))
    return []


def _build_request(args: argparse.Namespace, scene_id: int | None) -> CodeVideoRequest:
    return CodeVideoRequest(
        script_path=args.script if scene_id is not None else None,
        scene_id=scene_id,
        prompt=args.prompt or "",
        narration=args.narration or "",
        episode_slug=args.episode_slug or "",
        duration_sec=args.duration,
        profile=VideoProfile(args.profile),
        aspect_ratio=AspectRatio(args.aspect),
        language=args.language,
        voice=args.voice,
        tts_engine=args.tts_engine,
        audio_enabled=not args.no_audio,
        llm_model=args.llm_model,
        max_repair_attempts=args.max_repair_attempts,
        output_root=args.output_root,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_scripts:
        summaries = list_script_summaries()
        if args.json:
            print(json.dumps(summaries, ensure_ascii=False, indent=2))
        else:
            for item in summaries:
                print(
                    f"{item['filename']}  [{item['schema_kind']}] "
                    f"{item['scene_count']} cenas — {item['title']}"
                )
        return 0

    # Modo prompt avulso (sem roteiro).
    if not args.script and args.prompt:
        request = _build_request(args, None)
        result = plan_scene(request) if args.dry_run else generate_scene(request)
        print(result.model_dump_json(indent=2) if args.json else _human(result))
        return 0 if result.status in ("success", "dry_run") else 2

    if not args.script:
        parser.error("Informe --script/--scene (ou --prompt, ou --list-scripts).")

    # Conta cenas do roteiro para seleção em lote.
    from src.video.code_video_generator import load_script_data

    _path, data = load_script_data(args.script)
    scene_count = len(data.get("scenes") or [])
    scene_ids = _scene_ids(args, scene_count)
    if not scene_ids:
        parser.error("Selecione cenas: --scene N, --scenes 1,2, --all, --limit-scenes N ou --teaser.")

    exit_code = 0
    results = []
    for scene_id in scene_ids:
        request = _build_request(args, scene_id)
        try:
            result = plan_scene(request) if args.dry_run else generate_scene(request)
        except CodeVideoGeneratorError as exc:
            print(f"[CODE-VIDEO] Cena {scene_id} FALHOU: {exc}", file=sys.stderr)
            exit_code = 1
            continue
        results.append(result)
        if args.json:
            print(result.model_dump_json(indent=2))
        else:
            print(_human(result))
        if result.status == "error":
            exit_code = 1
    return exit_code


def _human(result) -> str:
    if result.status == "dry_run":
        return f"[DRY-RUN] cena {result.scene_id} -> {result.output_dir}"
    if result.status != "success":
        return f"[ERRO] cena {result.scene_id}: {result.error}"
    audio = "com áudio" if result.audio else "sem áudio"
    return (
        f"[OK] cena {result.scene_id} ({audio}, {result.llm_attempts} tentativa(s))\n"
        f"  vídeo : {result.video_path}\n"
        f"  html  : {result.html_path}\n"
        f"  manifest: {result.manifest_path}"
    )


if __name__ == "__main__":
    raise SystemExit(main())
