import base64
import json
import logging
import os
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from playwright.sync_api import Frame, Page, sync_playwright
from pydantic import BaseModel, ConfigDict

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - [%(levelname)s] - %(message)s"
)
logger: logging.Logger = logging.getLogger(__name__)


class RunningHubWorkflowNotFoundError(RuntimeError):
    """Raised immediately when RunningHub reports a deleted or non-existent workflow."""

    def __init__(
        self,
        workflow_id: str,
        message: str = "O recurso foi excluído pelo autor original ou o fluxo de trabalho não existe.",
    ) -> None:
        super().__init__(
            f"RunningHub Workflow '{workflow_id}' não encontrado: {message}"
        )
        self.workflow_id = workflow_id
        self.message = message


def detect_runninghub_workflow_error(page: Page) -> str | None:
    """Inspects the page to detect if RunningHub indicates that the workflow was deleted or doesn't exist."""
    try:
        body_text = page.evaluate("() => document.body ? document.body.innerText : ''")
        if not body_text:
            return None
        error_indicators = [
            "O recurso foi excluído pelo autor original",
            "O fluxo de trabalho não existe",
            "The resource has been deleted by the original author",
            "The workflow does not exist",
            "Workflow does not exist",
            "Resource has been deleted",
        ]
        for indicator in error_indicators:
            if indicator.lower() in body_text.lower():
                return f"RunningHub: {indicator}"
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"Aviso ao checar erro de workflow no RunningHub: {exc}")
    return None


if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except Exception as _rh_exc:  # noqa: BLE001
        logger.debug(f"RunningHub operation notice: {_rh_exc}")
BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
load_dotenv(BASE_DIR / ".env", override=True)
FINAL_VIDEOS_DIR: Path = BASE_DIR / "data" / "final" / "videos"
FINAL_AUDIO_DIR: Path = BASE_DIR / "data" / "final" / "audio"
MINIMAX_T2V_QUEUE_FILE: Path = (
    BASE_DIR / "data" / "processed" / "minimax_t2v_queue.json"
)
CONTA_COSYVOICE_CONFIG = {
    "account": 1,
    "role": "audio_narration_cosyvoice",
    "workflow_url": os.getenv(
        "RUNNINGHUB_COSYVOICE_WORKFLOW_URL",
        "https://www.runninghub.ai/pt-br/workflow/2118531898170486785?source=workspace",
    ),
    "workflow_id": os.getenv("RUNNINGHUB_COSYVOICE_WORKFLOW_ID", "2118531898170486785"),
    "script_node": int(os.getenv("RUNNINGHUB_COSYVOICE_SCRIPT_NODE", "345")),
    "emotion_node": int(os.getenv("RUNNINGHUB_COSYVOICE_EMOTION_NODE", "355")),
    "speed_node": int(os.getenv("RUNNINGHUB_COSYVOICE_SPEED_NODE", "352")),
    "output_audio_node": int(os.getenv("RUNNINGHUB_COSYVOICE_OUTPUT_NODE", "346")),
    "output_node": int(os.getenv("RUNNINGHUB_COSYVOICE_OUTPUT_NODE", "346")),
    "prompt_nodes": [int(os.getenv("RUNNINGHUB_COSYVOICE_SCRIPT_NODE", "345"))],
    "default_batch_size": 1,
    "destination_dir": FINAL_AUDIO_DIR,
    "prefix": "narration",
    "save_mode": "audio_output",
    "session_dir_name": "chrome_session/runninghub",
    "execute_mode": "lite_plus",
}
CONTA_MINIMAX_MUSIC_CONFIG = {
    "account": 1,
    "role": "soundtrack_minimax_music",
    "workflow_url": os.getenv(
        "RUNNINGHUB_MINIMAX_MUSIC_WORKFLOW_URL",
        "https://www.runninghub.ai/pt-br/workflow/2120003151633174529?source=workspace",
    ),
    "workflow_id": os.getenv(
        "RUNNINGHUB_MINIMAX_MUSIC_WORKFLOW_ID", "2120003151633174529"
    ),
    "style_node": int(os.getenv("RUNNINGHUB_MINIMAX_STYLE_NODE", "15")),
    "structure_node": int(os.getenv("RUNNINGHUB_MINIMAX_STRUCTURE_NODE", "16")),
    "duration_node": int(os.getenv("RUNNINGHUB_MINIMAX_DURATION_NODE", "14")),
    "output_audio_node": int(os.getenv("RUNNINGHUB_MINIMAX_OUTPUT_NODE", "7")),
    "output_node": int(os.getenv("RUNNINGHUB_MINIMAX_OUTPUT_NODE", "7")),
    "prompt_nodes": [
        int(os.getenv("RUNNINGHUB_MINIMAX_STYLE_NODE", "15")),
        int(os.getenv("RUNNINGHUB_MINIMAX_STRUCTURE_NODE", "16")),
    ],
    "default_batch_size": 1,
    "destination_dir": FINAL_AUDIO_DIR,
    "prefix": "soundtrack_minimax",
    "save_mode": "audio_output",
    "session_dir_name": "chrome_session/runninghub",
    "execute_mode": "lite_plus",
}
CONTA_MINIMAX_H3_CONFIG = {
    "account": 1,
    "role": "video_minimax_h3_cinematic",
    "workflow_url": os.getenv(
        "RUNNINGHUB_MINIMAX_H3_WORKFLOW_URL",
        "https://www.runninghub.ai/pt-br/workflow/2122887404931969026?source=workspace",
    ),
    "workflow_id": os.getenv(
        "RUNNINGHUB_MINIMAX_H3_WORKFLOW_ID", "2122887404931969026"
    ),
    "prompt_node": int(os.getenv("RUNNINGHUB_MINIMAX_H3_PROMPT_NODE", "238")),
    "input_image_node": int(os.getenv("RUNNINGHUB_MINIMAX_H3_INPUT_NODE", "199")),
    "input_node": int(os.getenv("RUNNINGHUB_MINIMAX_H3_INPUT_NODE", "199")),
    "duration_node": int(os.getenv("RUNNINGHUB_MINIMAX_H3_DURATION_NODE", "227")),
    "resolution_node": int(os.getenv("RUNNINGHUB_MINIMAX_H3_RES_NODE", "62")),
    "output_video_node": int(os.getenv("RUNNINGHUB_MINIMAX_H3_OUTPUT_NODE", "541")),
    "output_node": int(os.getenv("RUNNINGHUB_MINIMAX_H3_OUTPUT_NODE", "541")),
    "prompt_nodes": [int(os.getenv("RUNNINGHUB_MINIMAX_H3_PROMPT_NODE", "238"))],
    "default_batch_size": 1,
    "destination_dir": FINAL_VIDEOS_DIR,
    "prefix": "minimax_h3_cinematic",
    "save_mode": "video_output",
    "session_dir_name": "chrome_session/runninghub",
    "upload_wait_sec": int(os.getenv("RUNNINGHUB_IMAGE_UPLOAD_WAIT_SEC", "30")),
    "execute_mode": "lite_plus",
}
DEFAULT_ACCOUNT: int = int(os.getenv("RUNNINGHUB_ACCOUNT", "1"))
DEFAULT_BATCH_SIZE: int = 1
DEFAULT_IMAGE_UPLOAD_WAIT_SEC: int = int(
    os.getenv("RUNNINGHUB_IMAGE_UPLOAD_WAIT_SEC", "30")
)
DEFAULT_OUTPUT_NODE: int = 346
VIEWPORT_WIDTH: int = 1280
VIEWPORT_HEIGHT: int = 800
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - [%(levelname)s] - %(message)s"
)


def get_account_config(account: int | str = 1) -> dict[str, Any]:
    """Retorna o dicionário de configuração DarkFactory (CosyVoice, MiniMax Music ou MiniMax H3) sempre vinculado à Conta 1."""
    acc_str = str(account).lower()
    if acc_str in (
        "5",
        "minimax_music",
        "minimax",
        "music",
        "soundtrack",
        "soundtrack_minimax_music",
    ):
        return dict(CONTA_MINIMAX_MUSIC_CONFIG)
    elif acc_str in (
        "7",
        "minimax_h3",
        "minimax_video",
        "h3",
        "h3_cinematic",
        "video_minimax_h3_cinematic",
    ):
        return dict(CONTA_MINIMAX_H3_CONFIG)
    return dict(CONTA_COSYVOICE_CONFIG)


class MinimaxPendingPrompt(BaseModel):
    """Pending MiniMax T2V queue item (IMP-0026 slice 4)."""

    model_config = ConfigDict(extra="allow")

    index: int
    prompt: str

    def __getitem__(self, key: str) -> Any:
        if key in self.__class__.model_fields:
            return getattr(self, key)
        extra = self.__pydantic_extra__ or {}
        if key in extra:
            return extra[key]
        raise KeyError(key)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default


def _load_next_pending_minimax_prompt() -> MinimaxPendingPrompt | None:
    """Carrega o próximo prompt pendente de minimax_t2v_queue.json (se existir)."""
    if not MINIMAX_T2V_QUEUE_FILE.is_file():
        return None
    try:
        data = json.loads(MINIMAX_T2V_QUEUE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for idx, item in enumerate(data):
                if (
                    isinstance(item, dict)
                    and item.get("status", "pending") == "pending"
                ):
                    return MinimaxPendingPrompt(
                        index=idx,
                        prompt=item.get("prompt") or item.get("text") or "",
                    )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Falha ao ler minimax_t2v_queue.json: %s", exc)
    return None


def _mark_minimax_prompt_generated(index: int, saved_video: str) -> None:
    """Marca um item de minimax_t2v_queue.json como gerado atomicamente (ADR-02)."""
    if not MINIMAX_T2V_QUEUE_FILE.is_file():
        return
    try:
        data = json.loads(MINIMAX_T2V_QUEUE_FILE.read_text(encoding="utf-8"))
        if (
            isinstance(data, list)
            and 0 <= index < len(data)
            and isinstance(data[index], dict)
        ):
            data[index]["status"] = "generated"
            data[index]["output_file"] = saved_video
            tmp = MINIMAX_T2V_QUEUE_FILE.with_name(
                f"{MINIMAX_T2V_QUEUE_FILE.name}.tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}"
            )
            tmp.write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            tmp.replace(MINIMAX_T2V_QUEUE_FILE)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Falha ao atualizar minimax_t2v_queue.json: %s", exc)


def cancel_runninghub_task(page: Page, max_wait_sec: int = 45) -> bool:
    """Cancela a tarefa ativa no RunningHub ('Lista de tarefas') para poupar GPU."""
    logger.info(
        "🛑 [Lista de tarefas] Localizando e acionando 'Cancelar' para a tarefa ativa..."
    )
    start_time = time.time()
    while time.time() - start_time < max_wait_sec:
        try:
            has_cancel = False
            for frame in page.frames:
                for word in ["Cancelar", "Cancel", "取消"]:
                    try:
                        c = frame.get_by_text(word, exact=True)
                        if c.count() > 0 and c.first.is_visible():
                            has_cancel = True
                            break
                    except Exception as _rh_exc:  # noqa: BLE001
                        logger.debug(f"RunningHub operation notice: {_rh_exc}")
                if has_cancel:
                    break
            if not has_cancel:
                for drawer_sel in ["Lista de tarefas", "Tarefas", "Task"]:
                    try:
                        drawer_btn = page.get_by_text(drawer_sel)
                        if drawer_btn.count() > 0 and drawer_btn.first.is_visible():
                            logger.info(
                                f"📂 Abrindo painel 'Lista de tarefas' ({drawer_sel})..."
                            )
                            drawer_btn.first.click(timeout=1500)
                            time.sleep(1.0)
                            break
                    except Exception as _rh_exc:  # noqa: BLE001
                        logger.debug(f"RunningHub operation notice: {_rh_exc}")
            clicked = False
            for frame in page.frames:
                try:
                    specific_cancel = frame.locator(
                        "xpath=//*[contains(text(), 'Gerando') or contains(text(), 'taskid')]/ancestor::*[position()<=5]//*[text()='Cancelar' or text()='Cancel' or text()='取消']"
                    )
                    if (
                        specific_cancel.count() > 0
                        and specific_cancel.first.is_visible()
                    ):
                        logger.info(
                            "🎯 Botão 'Cancelar' da tarefa ativa encontrado! Clicando..."
                        )
                        specific_cancel.first.click(timeout=3000)
                        clicked = True
                        break
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
                if clicked:
                    break
            if not clicked:
                for frame in page.frames:
                    for word in ["Cancelar", "Cancel", "取消"]:
                        try:
                            general_cancels = frame.get_by_text(word, exact=True)
                            for idx in range(general_cancels.count()):
                                item = general_cancels.nth(idx)
                                if item.is_visible():
                                    logger.info(
                                        f"🎯 Botão '{word}' encontrado no painel! Clicando..."
                                    )
                                    item.click(timeout=3000)
                                    clicked = True
                                    break
                        except Exception as _rh_exc:  # noqa: BLE001
                            logger.debug(f"RunningHub operation notice: {_rh_exc}")
                        if clicked:
                            break
                    if clicked:
                        break
            if clicked:
                time.sleep(1.0)
                for frame in page.frames:
                    for ok_word in ["Confirmar", "Sim", "OK", "Yes", "确定"]:
                        try:
                            confirm_btn = frame.locator(
                                f"xpath=//*[contains(@class, 'modal') or contains(@class, 'dialog') or contains(@class, 'confirm')]//*[text()='{ok_word}']"
                            )
                            if confirm_btn.count() == 0:
                                confirm_btn = frame.get_by_text(ok_word, exact=True)
                            if (
                                confirm_btn.count() > 0
                                and confirm_btn.first.is_visible()
                            ):
                                logger.info(
                                    f"🎯 Botão de confirmação '{ok_word}' clicado!"
                                )
                                confirm_btn.first.click(timeout=2000)
                                break
                        except Exception as _rh_exc:  # noqa: BLE001
                            logger.debug(f"RunningHub operation notice: {_rh_exc}")
                logger.info("✅ Tarefa cancelada com sucesso na 'Lista de tarefas'!")
                return True
        except Exception as e:  # noqa: BLE001
            logger.debug(f"Tentativa de cancelamento falhou nesta iteração: {e}")
        time.sleep(1.5)
    return False


def optimize_reference_image_for_video(
    image_path: Path, aspect_ratio: str = "16:9", max_dimension: int = 1920
) -> Path:
    """
    Otimiza a imagem de entrada (de 8K para Full HD/2K) antes do upload para o ComfyUI/RunningHub.
    Reduz o consumo de VRAM e evita estouro de memória (OOM_KILLED) durante a geração de vídeo e upscale 4K.
    """
    try:
        from PIL import Image

        with Image.open(image_path) as img:
            w, h = img.size
            if w <= max_dimension and h <= max_dimension:
                return image_path
            logger.info(
                f"📐 Otimizando resolução da imagem de referência de {w}x{h} (8K) para vídeo (prevenção anti-OOM)..."
            )
            if "9:16" in aspect_ratio or "vertical" in str(aspect_ratio).lower():
                target_w, target_h = (1080, 1920)
            else:
                target_w, target_h = (1920, 1080)
            scale = min(target_w / w, target_h / h)
            new_w = max(1, int(w * scale))
            new_h = max(1, int(h * scale))
            new_w = new_w // 8 * 8
            new_h = new_h // 8 * 8
            resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            staging_dir = BASE_DIR / "data" / "staging" / "video_inputs"
            staging_dir.mkdir(parents=True, exist_ok=True)
            out_path = staging_dir / f"opt_{new_w}x{new_h}_{image_path.name}"
            resized.convert("RGB").save(out_path, "JPEG", quality=95, optimize=True)
            pct = (1.0 - new_w * new_h / (w * h)) * 100.0
            logger.info(
                f"✅ Imagem otimizada com sucesso: {w}x{h} ➔ {new_w}x{new_h} (redução de {pct:.1f}% em pixels): {out_path.name}"
            )
            return out_path
    except Exception as e:  # noqa: BLE001
        logger.warning(
            f"Aviso ao otimizar resolução da imagem para vídeo ({e}). Mantendo original: {image_path.name}"
        )
        return image_path


def upload_image_to_node(
    page: Page, frame: Frame | None, node_id: int, image_path: Path
) -> bool:
    """
    Injeta uma imagem de referência no Nó ComfyUI especificado (ex: Nó #164 'Load Image').
    Aplica arquitetura multi-camadas de injeção e upload com verificação remota:
    1. ComfyUI API Upload via window.app.api.uploadImage() e window.app.api.fetchApi('/upload/image')
    2. ComfyUI API URL Discovery via window.app.api.apiURL('/upload/image')
    3. FileChooser nativo do Playwright disparado via clique nas coordenadas do botão do Nó
    4. DOM input[type='file'] no frame com despacho de DataTransfer e change event
    5. Sincronização do widget LiteGraph com inclusão obrigatória em options.values (prevenção de validação)
    6. Confirmação do arquivo via GET /view?filename=... no backend ComfyUI
    """
    logger.info(
        f"📤 Injetando imagem de referência ({image_path.name}) no Nó #{node_id}..."
    )
    target_frame = frame or page.main_frame
    uploaded = False
    dismiss_runninghub_popups(page)
    try:
        mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
        with open(image_path, "rb") as f:
            b64_img = base64.b64encode(f.read()).decode("utf-8")
        api_res = target_frame.evaluate(
            "async ({ nodeId, filename, b64Data, mimeType }) => {\n            const result = {\n                apiSuccess: false,\n                uploadedName: null,\n                backendConfirmed: false,\n                nodeConfigured: false,\n                errors: [],\n                log: []\n            };\n\n            let fileObj = null;\n            try {\n                const byteCharacters = atob(b64Data);\n                const byteNumbers = new Uint8Array(byteCharacters.length);\n                for (let i = 0; i < byteCharacters.length; i++) {\n                    byteNumbers[i] = byteCharacters.charCodeAt(i);\n                }\n                const blob = new Blob([byteNumbers], { type: mimeType });\n                fileObj = new File([blob], filename, { type: mimeType, lastModified: Date.now() });\n            } catch (e) {\n                result.errors.push(\"Erro ao criar File/Blob: \" + e.message);\n                return result;\n            }\n\n            // TENTATIVA 1: window.app.api.uploadImage (função nativa oficial do ComfyUI)\n            if (window.app && window.app.api && typeof window.app.api.uploadImage === 'function') {\n                try {\n                    const resp = await window.app.api.uploadImage(fileObj, '', true);\n                    if (resp && resp.name) {\n                        result.uploadedName = resp.name;\n                        result.apiSuccess = true;\n                        result.log.push(\"Upload via app.api.uploadImage com sucesso: \" + resp.name);\n                    }\n                } catch (e) {\n                    result.errors.push(\"uploadImage falhou: \" + e.message);\n                }\n            }\n\n            // TENTATIVA 2: window.app.api.fetchApi('/upload/image') com headers e host do ComfyUI\n            if (!result.apiSuccess && window.app && window.app.api && typeof window.app.api.fetchApi === 'function') {\n                try {\n                    const formData = new FormData();\n                    formData.append('image', fileObj);\n                    formData.append('overwrite', 'true');\n                    formData.append('type', 'input');\n\n                    const resp = await window.app.api.fetchApi('/upload/image', {\n                        method: 'POST',\n                        body: formData\n                    });\n                    if (resp && (resp.ok || resp.status === 200)) {\n                        const data = await resp.json();\n                        if (data && data.name) {\n                            result.uploadedName = data.name;\n                            result.apiSuccess = true;\n                            result.log.push(\"Upload via app.api.fetchApi('/upload/image') com sucesso: \" + data.name);\n                        }\n                    } else if (resp) {\n                        result.errors.push(\"fetchApi status: \" + resp.status + \" \" + resp.statusText);\n                    }\n                } catch (e) {\n                    result.errors.push(\"fetchApi falhou: \" + e.message);\n                }\n            }\n\n            // TENTATIVA 3: fetch com URL resolvida por window.app.api.apiURL('/upload/image')\n            if (!result.apiSuccess && window.app && window.app.api && typeof window.app.api.apiURL === 'function') {\n                try {\n                    const uploadUrl = window.app.api.apiURL('/upload/image');\n                    const formData = new FormData();\n                    formData.append('image', fileObj);\n                    formData.append('overwrite', 'true');\n                    formData.append('type', 'input');\n\n                    const resp = await fetch(uploadUrl, {\n                        method: 'POST',\n                        body: formData,\n                        credentials: 'include'\n                    });\n                    if (resp && (resp.ok || resp.status === 200)) {\n                        const data = await resp.json();\n                        if (data && data.name) {\n                            result.uploadedName = data.name;\n                            result.apiSuccess = true;\n                            result.log.push(\"Upload via apiURL ('\" + uploadUrl + \"') com sucesso: \" + data.name);\n                        }\n                    } else if (resp) {\n                        result.errors.push(\"apiURL fetch status: \" + resp.status + \" \" + resp.statusText);\n                    }\n                } catch (e) {\n                    result.errors.push(\"apiURL fetch falhou: \" + e.message);\n                }\n            }\n\n            // TENTATIVA 4: window.app.handleFile(fileObj) (ComfyUI drag & drop handler)\n            if (!result.apiSuccess && window.app && typeof window.app.handleFile === 'function') {\n                try {\n                    if (window.app.graph) {\n                        const targetNode = window.app.graph.getNodeById(nodeId);\n                        if (targetNode && window.app.canvas) {\n                            window.app.canvas.centerOnNode(targetNode);\n                            window.app.canvas.selectNode(targetNode);\n                        }\n                    }\n                    await window.app.handleFile(fileObj);\n                    result.log.push(\"Disparado window.app.handleFile()\");\n                    result.apiSuccess = true;\n                    result.uploadedName = filename;\n                } catch (e) {\n                    result.errors.push(\"handleFile falhou: \" + e.message);\n                }\n            }\n\n            // TENTATIVA 5: Input elements no DOM via DataTransfer\n            if (!result.apiSuccess) {\n                try {\n                    const fileInputs = Array.from(document.querySelectorAll(\"input[type='file']\"));\n                    for (const inp of fileInputs) {\n                        const dt = new DataTransfer();\n                        dt.items.add(fileObj);\n                        inp.files = dt.files;\n                        inp.dispatchEvent(new Event('input', { bubbles: true }));\n                        inp.dispatchEvent(new Event('change', { bubbles: true }));\n                        result.log.push(\"Disparado DataTransfer em input[type='file']\");\n                    }\n                } catch (e) {\n                    result.errors.push(\"DOM DataTransfer falhou: \" + e.message);\n                }\n            }\n\n            // TENTATIVA 6: Fallback fetch no endpoint relativo\n            if (!result.apiSuccess) {\n                for (const fallbackPath of ['/upload/image', '/api/upload/image']) {\n                    try {\n                        const formData = new FormData();\n                        formData.append('image', fileObj);\n                        formData.append('overwrite', 'true');\n                        formData.append('type', 'input');\n\n                        const resp = await fetch(fallbackPath, {\n                            method: 'POST',\n                            body: formData,\n                            credentials: 'include'\n                        });\n                        if (resp && (resp.ok || resp.status === 200)) {\n                            const data = await resp.json();\n                            if (data && data.name) {\n                                result.uploadedName = data.name;\n                                result.apiSuccess = true;\n                                result.log.push(\"Upload via fallback path ('\" + fallbackPath + \"') com sucesso: \" + data.name);\n                                break;\n                            }\n                        }\n                    } catch (e) {}\n                }\n            }\n\n            const finalName = result.uploadedName || filename;\n\n            // CONFIGURAÇÃO DO NÓ #nodeId NO GRAFO COMFYUI\n            if (typeof window.app !== 'undefined' && window.app.graph) {\n                const node = window.app.graph.getNodeById(nodeId);\n                if (node) {\n                    if (window.app.canvas) {\n                        window.app.canvas.centerOnNode(node);\n                        window.app.canvas.selectNode(node);\n                    }\n                    if (node.widgets) {\n                        for (let w of node.widgets) {\n                            if (w.name && (w.name.toLowerCase().includes('image') || w.name.toLowerCase().includes('file') || w.type === 'combo' || w.type === 'customtext')) {\n                                // MANDATÓRIO: Registrar finalName em w.options.values para passar na validação estrita do ComfyUI\n                                if (w.options && Array.isArray(w.options.values)) {\n                                    if (!w.options.values.includes(finalName)) {\n                                        w.options.values.push(finalName);\n                                    }\n                                }\n                                w.value = finalName;\n                                if (w.inputEl) {\n                                    w.inputEl.value = finalName;\n                                    w.inputEl.dispatchEvent(new Event('input', { bubbles: true }));\n                                    w.inputEl.dispatchEvent(new Event('change', { bubbles: true }));\n                                }\n                                if (typeof w.callback === 'function') {\n                                    try { w.callback(finalName); } catch (e) {}\n                                }\n                                result.nodeConfigured = true;\n                            }\n                        }\n                    }\n\n                    // Tentar anexar à propriedade de upload se disponível\n                    if (node.fileInput) {\n                        try {\n                            const dt = new DataTransfer();\n                            dt.items.add(fileObj);\n                            node.fileInput.files = dt.files;\n                            node.fileInput.dispatchEvent(new Event('change', { bubbles: true }));\n                        } catch (e) {}\n                    }\n\n                    if (window.app.graph.setDirtyCanvas) window.app.graph.setDirtyCanvas(true, true);\n                    if (window.app.canvas && window.app.canvas.draw) window.app.canvas.draw(true, true);\n                }\n            }\n\n            // VERIFICAÇÃO REMOTA NO BACKEND COMFYUI\n            if (window.app && window.app.api && typeof window.app.api.fetchApi === 'function') {\n                try {\n                    const checkResp = await window.app.api.fetchApi('/view?filename=' + encodeURIComponent(finalName) + '&type=input');\n                    if (checkResp && (checkResp.ok || checkResp.status === 200)) {\n                        result.backendConfirmed = true;\n                        result.log.push(\"Arquivo verificado e confirmado no backend ComfyUI (/view?filename=\" + finalName + \")!\");\n                    }\n                } catch (e) {}\n            }\n\n            return result;\n        }",
            {
                "nodeId": node_id,
                "filename": image_path.name,
                "b64Data": b64_img,
                "mimeType": mime,
            },
        )
        if api_res:
            for l_msg in api_res.get("log", []):
                logger.info(f"  [Upload Nó #{node_id}] {l_msg}")
            if api_res.get("apiSuccess") or api_res.get("backendConfirmed"):
                logger.info(
                    f"🎯 Imagem de referência ({api_res.get('uploadedName') or image_path.name}) confirmada e validada no Nó #{node_id}!"
                )
                uploaded = True
            elif api_res.get("nodeConfigured"):
                logger.warning(
                    f"⚠️ Widget do Nó #{node_id} configurado, mas sem confirmação explícita da API: {api_res.get('errors')}"
                )
                uploaded = True
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Aviso no upload via API ComfyUI do Nó #{node_id}: {e}")
    if not uploaded:
        try:
            button_coords = target_frame.evaluate(
                "(nodeId) => {\n                const node = window.app && window.app.graph ? window.app.graph.getNodeById(nodeId) : null;\n                if (!node || !window.app.canvas) return null;\n                window.app.canvas.centerOnNode(node);\n                const canvas = window.app.canvas;\n                const rect = canvas.canvas.getBoundingClientRect();\n                let uploadWidget = null;\n                let widgetIdx = 1;\n                if (node.widgets) {\n                    for (let i = 0; i < node.widgets.length; i++) {\n                        const w = node.widgets[i];\n                        if (w.type === 'button' || (w.name && w.name.toLowerCase().includes('upload'))) {\n                            uploadWidget = w;\n                            widgetIdx = i;\n                            break;\n                        }\n                    }\n                }\n                const widgetY = (uploadWidget && uploadWidget.last_y) ? uploadWidget.last_y : (30 + widgetIdx * 25);\n                const graphX = node.pos[0] + (node.size[0] / 2);\n                const graphY = node.pos[1] + widgetY + 10;\n                const screenX = rect.left + (graphX + canvas.ds.offset[0]) * canvas.ds.scale;\n                const screenY = rect.top + (graphY + canvas.ds.offset[1]) * canvas.ds.scale;\n                return { x: screenX, y: screenY };\n            }",
                node_id,
            )
            if button_coords and "x" in button_coords:
                with page.expect_file_chooser(timeout=3500) as fc_info:
                    page.mouse.click(button_coords["x"], button_coords["y"])
                fc = fc_info.value
                fc.set_files(str(image_path))
                logger.info(
                    f"🎯 Imagem injetada via clique direto no botão e FileChooser no Nó #{node_id}."
                )
                uploaded = True
        except Exception as e:  # noqa: BLE001
            logger.debug(f"Aviso no clique de FileChooser do Nó #{node_id}: {e}")
    if not uploaded:
        try:
            for page_frame in page.frames:
                inputs = page_frame.locator("input[type='file']")
                cnt = inputs.count()
                if cnt > 0:
                    for i in range(cnt):
                        try:
                            inputs.nth(i).set_input_files(str(image_path))
                            logger.info(
                                f"🎯 Imagem injetada via input[type='file'] no frame {page_frame.name or 'default'}."
                            )
                            uploaded = True
                        except Exception as _rh_exc:  # noqa: BLE001
                            logger.debug(f"RunningHub operation notice: {_rh_exc}")
        except Exception as e:  # noqa: BLE001
            logger.debug(f"Aviso no input file do DOM: {e}")
    return uploaded


def inject_video_prompt_to_node(frame: Frame, node_id: int, prompt_text: str) -> bool:
    """Injeta o texto do prompt no nó de texto especificado (Nó #17)."""
    try:
        res = frame.evaluate(
            "({nodeId, text}) => {\n            if (typeof window.app === 'undefined' || !window.app.graph) return false;\n            const node = window.app.graph.getNodeById(nodeId);\n            if (!node || !node.widgets) return false;\n            if (window.app.canvas) {\n                window.app.canvas.centerOnNode(node);\n                window.app.canvas.selectNode(node);\n            }\n            let targetWidget = node.widgets.find(w => w.name && (w.name.startsWith('prompt') || w.name.startsWith('text') || w.type === 'customtext'));\n            if (!targetWidget && node.widgets.length > 0) targetWidget = node.widgets[0];\n            if (targetWidget) {\n                targetWidget.value = text;\n                if (targetWidget.inputEl) {\n                    if (targetWidget.inputEl.parentElement) {\n                        targetWidget.inputEl.parentElement.style.display = 'block';\n                        targetWidget.inputEl.parentElement.style.visibility = 'visible';\n                    }\n                    targetWidget.inputEl.value = text;\n                    targetWidget.inputEl.dispatchEvent(new Event('input', { bubbles: true }));\n                    targetWidget.inputEl.dispatchEvent(new Event('change', { bubbles: true }));\n                }\n                if (typeof targetWidget.callback === 'function') {\n                    try { targetWidget.callback(text); } catch(e) {}\n                }\n                if (window.app.graph.setDirtyCanvas) window.app.graph.setDirtyCanvas(true, true);\n                if (window.app.canvas && window.app.canvas.draw) window.app.canvas.draw(true, true);\n                return true;\n            }\n            return false;\n        }",
            {"nodeId": node_id, "text": prompt_text},
        )
        return bool(res)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Erro ao injetar prompt no nó #{node_id}: {e}")
        return False


def get_node_videos(page: Page, node_id: int) -> list[str]:
    """Extrai URLs ou referências de vídeos gerados estritamente no nó de saída (#185 Feihou Preview Video) do ComfyUI/LiteGraph, ignorando elementos marcados como pré-existentes."""
    node_videos = []
    for frame in page.frames:
        try:
            vids = frame.evaluate(
                "(id) => {\n                let res = [];\n                if (typeof window.app !== 'undefined' && window.app.graph) {\n                    let node = window.app.graph.getNodeById(id);\n                    if (node) {\n                        if (node.video && (node.video.src || node.video.currentSrc)) {\n                            res.push(node.video.src || node.video.currentSrc);\n                        }\n                        if (node.preview && (node.preview.src || node.preview.currentSrc)) {\n                            res.push(node.preview.src || node.preview.currentSrc);\n                        }\n                        if (node.imgs && node.imgs.length > 0) {\n                            res.push(...node.imgs.map(i => i.src || i.currentSrc).filter(Boolean));\n                        }\n                        if (node.widgets) {\n                            for (let w of node.widgets) {\n                                if (w.video && (w.video.src || w.video.currentSrc)) {\n                                    res.push(w.video.src || w.video.currentSrc);\n                                }\n                                if (w.element) {\n                                    let vEls = [];\n                                    if (w.element.tagName === 'VIDEO') vEls.push(w.element);\n                                    if (w.element.querySelectorAll) {\n                                        vEls.push(...Array.from(w.element.querySelectorAll('video')));\n                                        const sources = Array.from(w.element.querySelectorAll('source'));\n                                        sources.forEach(s => { if (s.src) res.push(s.src); });\n                                    }\n                                    for (let v of vEls) {\n                                        if (v && (v.src || v.currentSrc)) {\n                                            res.push(v.src || v.currentSrc);\n                                        }\n                                    }\n                                }\n                                if (w.value) {\n                                    if (typeof w.value === 'string' && (w.value.endsWith('.mp4') || w.value.endsWith('.webm') || w.value.endsWith('.mov'))) {\n                                        res.push('/view?filename=' + encodeURIComponent(w.value) + '&type=temp');\n                                        res.push('/view?filename=' + encodeURIComponent(w.value) + '&type=output');\n                                    } else if (typeof w.value === 'object' && w.value !== null) {\n                                        const fn = w.value.filename || w.value.name;\n                                        if (fn && typeof fn === 'string') {\n                                            const t = w.value.type || 'temp';\n                                            const sub = w.value.subfolder ? '&subfolder=' + encodeURIComponent(w.value.subfolder) : '';\n                                            res.push('/view?filename=' + encodeURIComponent(fn) + '&type=' + t + sub);\n                                            res.push('/view?filename=' + encodeURIComponent(fn) + '&type=temp' + sub);\n                                            res.push('/view?filename=' + encodeURIComponent(fn) + '&type=output' + sub);\n                                        }\n                                    }\n                                }\n                            }\n                        }\n                    }\n                }\n                // Também coletar elementos <video> renderizados no DOM do frame (ex: FeiHou Video Preview)\n                const domVids = Array.from(document.querySelectorAll('video'));\n                for (let v of domVids) {\n                    const s = v ? (v.src || v.currentSrc) : null;\n                    if (s) res.push(s);\n                }\n                return Array.from(new Set(res.filter(Boolean)));\n            }",
                node_id,
            )
            if vids:
                node_videos.extend(vids)
        except Exception as _rh_exc:  # noqa: BLE001
            logger.debug(f"RunningHub operation notice: {_rh_exc}")
    return list(dict.fromkeys(node_videos))


def save_video_from_src(
    page: Page,
    src: str,
    destination_dir: Path | None = None,
    prefix: str = "final_4k_video",
) -> str | None:
    """Salva o vídeo do canvas/DOM/blob em disco de forma transacional (.tmp) (ADR-02)."""
    target_dir = destination_dir or FINAL_VIDEOS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = target_dir / f"{prefix}_{uuid.uuid4().hex[:8]}.mp4"
    while filename.exists():
        filename = target_dir / f"{prefix}_{uuid.uuid4().hex[:8]}.mp4"
    tmp_filename = filename.with_suffix(".tmp")
    try:
        data: bytes | None = None
        if src.startswith("data:video"):
            _header, encoded = src.split(",", 1)
            raw_data = base64.b64decode(encoded)
            if len(raw_data) > 50000:
                data = raw_data
        elif src.startswith(("blob:", "http", "/")):
            for frame in page.frames:
                try:
                    b64_url = frame.evaluate(
                        "async (url) => {\n                        try {\n                            const resp = await fetch(url, { credentials: 'include' });\n                            if (!resp.ok) return null;\n                            const blob = await resp.blob();\n                            return new Promise((resolve) => {\n                                const reader = new FileReader();\n                                reader.onloadend = () => resolve(reader.result);\n                                reader.onerror = () => resolve(null);\n                                reader.readAsDataURL(blob);\n                            });\n                        } catch (e) {\n                            return null;\n                        }\n                    }",
                        src,
                    )
                    if b64_url and "," in b64_url:
                        _header, encoded = b64_url.split(",", 1)
                        raw_data = base64.b64decode(encoded)
                        if len(raw_data) > 50000:
                            data = raw_data
                            break
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
            if data is None and src.startswith("http"):
                try:
                    req = urllib.request.Request(
                        src, headers={"User-Agent": "Mozilla/5.0"}
                    )
                    with urllib.request.urlopen(req, timeout=30) as response:
                        http_data = response.read()
                        if len(http_data) > 50000:
                            data = http_data
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
        if data:
            with open(tmp_filename, "wb") as f:
                f.write(data)
            tmp_filename.replace(filename)
            logger.info(
                "🎬 Vídeo 4K gravado com sucesso: %s (%d KB)",
                filename.name,
                len(data) // 1024,
            )
            return filename.name
    except Exception as e:  # noqa: BLE001
        logger.error("Erro ao salvar vídeo de '%s': %s", src[:60], e)
        if tmp_filename.exists():
            try:
                tmp_filename.unlink()
            except Exception as _rh_exc:  # noqa: BLE001
                logger.debug(f"RunningHub operation notice: {_rh_exc}")
    return None


def get_node_audios(page: Page, node_id: int) -> list[str]:
    """Extrai URLs ou referências de áudio gerados no nó SaveAudio (#346) do ComfyUI/LiteGraph."""
    node_audios = []
    for frame in page.frames:
        try:
            auds = frame.evaluate(
                "(id) => {\n                let res = [];\n                if (typeof window.app !== 'undefined' && window.app.graph) {\n                    let node = window.app.graph.getNodeById(id);\n                    if (node) {\n                        if (node.audio) {\n                            if (Array.isArray(node.audio)) {\n                                res.push(...node.audio.map(a => a.src || a.currentSrc || a).filter(Boolean));\n                            } else if (node.audio.src || node.audio.currentSrc) {\n                                res.push(node.audio.src || node.audio.currentSrc);\n                            } else if (typeof node.audio === 'string') {\n                                res.push(node.audio);\n                            }\n                        }\n                        if (node.widgets) {\n                            for (let w of node.widgets) {\n                                if (w.element) {\n                                    const aEls = w.element.tagName === 'AUDIO' ? [w.element] : Array.from(w.element.querySelectorAll('audio'));\n                                    for (let a of aEls) {\n                                        if (a.src || a.currentSrc) res.push(a.src || a.currentSrc);\n                                    }\n                                }\n                                if (w.value) {\n                                    if (typeof w.value === 'string' && (w.value.endsWith('.flac') || w.value.endsWith('.mp3') || w.value.endsWith('.wav'))) {\n                                        res.push('/view?filename=' + encodeURIComponent(w.value) + '&type=output');\n                                        res.push('/view?filename=' + encodeURIComponent(w.value) + '&type=temp');\n                                    } else if (typeof w.value === 'object' && w.value !== null) {\n                                        const fn = w.value.filename || w.value.name;\n                                        if (fn && typeof fn === 'string') {\n                                            const sub = w.value.subfolder ? '&subfolder=' + encodeURIComponent(w.value.subfolder) : '';\n                                            res.push('/view?filename=' + encodeURIComponent(fn) + '&type=output' + sub);\n                                            res.push('/view?filename=' + encodeURIComponent(fn) + '&type=temp' + sub);\n                                        }\n                                    }\n                                }\n                            }\n                        }\n                        if (node.preview && (node.preview.src || node.preview.currentSrc)) {\n                            res.push(node.preview.src || node.preview.currentSrc);\n                        }\n                    }\n                }\n                const domAudios = Array.from(document.querySelectorAll('audio'));\n                for (let a of domAudios) {\n                    const src = a.src || a.currentSrc;\n                    if (src && (src.includes('audio') || src.includes('.flac') || src.includes('.mp3') || src.includes('.wav') || src.includes('view?'))) {\n                        res.push(src);\n                    }\n                }\n                // Também coletar elementos <video> renderizados no DOM do frame (ex: FeiHou Video Preview)\n                const domVids = Array.from(document.querySelectorAll('video'));\n                for (let v of domVids) {\n                    const s = v ? (v.src || v.currentSrc) : null;\n                    if (s) res.push(s);\n                }\n                return Array.from(new Set(res.filter(Boolean)));\n            }",
                node_id,
            )
            if auds:
                node_audios.extend(auds)
        except Exception as _rh_exc:  # noqa: BLE001
            logger.debug(f"RunningHub operation notice: {_rh_exc}")
    return list(dict.fromkeys(node_audios))


def save_audio_from_src(
    page: Page, src: str, destination_dir: Path | None = None, prefix: str = "narration"
) -> str | None:
    """Salva o áudio do canvas/DOM/blob em disco de forma transacional (.tmp) (ADR-02)."""
    target_dir = destination_dir or FINAL_AUDIO_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    ext = (
        ".flac"
        if ".flac" in src.lower()
        else ".wav"
        if ".wav" in src.lower()
        else ".mp3"
    )
    filename = target_dir / f"{prefix}_{uuid.uuid4().hex[:8]}{ext}"
    while filename.exists():
        filename = target_dir / f"{prefix}_{uuid.uuid4().hex[:8]}{ext}"
    tmp_filename = filename.with_suffix(".tmp")
    try:
        data: bytes | None = None
        if src.startswith("data:audio"):
            _header, encoded = src.split(",", 1)
            raw_data = base64.b64decode(encoded)
            if len(raw_data) > 5000:
                data = raw_data
        elif src.startswith(("blob:", "http", "/")):
            for frame in page.frames:
                try:
                    b64_url = frame.evaluate(
                        "async (url) => {\n                        try {\n                            const resp = await fetch(url, { credentials: 'include' });\n                            if (!resp.ok) return null;\n                            const blob = await resp.blob();\n                            return new Promise((resolve) => {\n                                const reader = new FileReader();\n                                reader.onloadend = () => resolve(reader.result);\n                                reader.onerror = () => resolve(null);\n                                reader.readAsDataURL(blob);\n                            });\n                        } catch (e) {\n                            return null;\n                        }\n                    }",
                        src,
                    )
                    if b64_url and "," in b64_url:
                        _header, encoded = b64_url.split(",", 1)
                        raw_data = base64.b64decode(encoded)
                        if len(raw_data) > 5000:
                            data = raw_data
                            break
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
            if data is None and src.startswith("http"):
                try:
                    req = urllib.request.Request(
                        src, headers={"User-Agent": "Mozilla/5.0"}
                    )
                    with urllib.request.urlopen(req, timeout=30) as response:
                        http_data = response.read()
                        if len(http_data) > 5000:
                            data = http_data
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
        if data:
            with open(tmp_filename, "wb") as f:
                f.write(data)
            tmp_filename.replace(filename)
            logger.info(
                "🎙️ Áudio de narração gravado com sucesso: %s (%d KB)",
                filename.name,
                len(data) // 1024,
            )
            return filename.name
    except Exception as e:  # noqa: BLE001
        logger.error("Erro ao salvar áudio de '%s': %s", src[:60], e)
        if tmp_filename.exists():
            try:
                tmp_filename.unlink()
            except Exception as _rh_exc:  # noqa: BLE001
                logger.debug(f"RunningHub operation notice: {_rh_exc}")
    return None


def close_unwanted_tabs(browser: Any, workflow_id: str) -> None:
    """Fecha abas secundárias promocionais ou de marketing que o RunningHub possa abrir ao carregar."""
    try:
        pages = []
        if hasattr(browser, "pages"):
            pages = list(browser.pages)
        elif hasattr(browser, "contexts") and browser.contexts:
            for ctx in browser.contexts:
                pages.extend(list(ctx.pages))
        if len(pages) > 1:
            for p in pages:
                try:
                    url = p.url.lower()
                    if (
                        workflow_id not in p.url
                        and "task" not in url
                        and ("workbench" not in url)
                    ):
                        logger.info(
                            f"🛡️ [Anti-Popup] Fechando aba secundária/propaganda: {p.url}"
                        )
                        p.close()
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
    except Exception as _rh_exc:  # noqa: BLE001
        logger.debug(f"RunningHub operation notice: {_rh_exc}")


def dismiss_runninghub_popups(page: Page) -> bool:
    """Detecta e fecha automaticamente popups de marketing, avisos e modais promocionais do RunningHub."""
    dismissed = False
    try:
        page.keyboard.press("Escape")
    except Exception as _rh_exc:  # noqa: BLE001
        logger.debug(f"RunningHub operation notice: {_rh_exc}")
    close_selectors = [
        ".ant-modal-close",
        ".ant-modal-close-x",
        ".el-dialog__headerbtn",
        ".el-dialog__close",
        "xpath=//*[contains(text(), 'Node threw an error')]/ancestor::div//button",
        "xpath=//*[contains(text(), 'Incorrect values') or contains(text(), 'Custom validation failed')]/ancestor::div//button",
        "xpath=//*[contains(text(), 'Incorrect values') or contains(text(), 'Custom validation failed')]/ancestor::*[contains(@class, 'modal') or contains(@class, 'dialog') or position()<=3]//*[contains(@class, 'close') or text()='×' or text()='X']",
        "xpath=//*[contains(text(), 'Custom validation failed')]/following-sibling::*[contains(@class, 'close')]",
        "button[aria-label='Close']",
        "button[aria-label='close']",
        "button:has-text('Close')",
        "button:has-text('Fechar')",
        "button:has-text('Cancel')",
        "button:has-text('Dismiss')",
        "button:has-text('Got it')",
        "button:has-text('I know')",
        "button:has-text('我知道了')",
        "button:has-text('关闭')",
        "button:has-text('Skip')",
        "button:has-text('Remind me later')",
        "button:has-text('以后再说')",
        "button:has-text('×')",
        ".close-icon",
        ".modal-close",
        "[class*='close-btn']",
        "[class*='CloseBtn']",
        "[class*='closeBtn']",
        "[class*='dialog-close']",
        "[class*='modal-close']",
        ".comfy-modal-close",
        ".comfy-modal button",
        ".comfy-modal svg",
        "xpath=//*[contains(text(), 'Node threw an error')]/ancestor::div//button",
    ]
    for sel in close_selectors:
        try:
            loc = page.locator(sel)
            count = loc.count()
            if count > 0:
                for i in range(count):
                    el = loc.nth(i)
                    if el.is_visible():
                        el.click(timeout=1000, force=True)
                        dismissed = True
                        logger.info(
                            f"🛡️ [Anti-Popup] Fechou modal de marketing via seletor: {sel}"
                        )
                        time.sleep(0.3)
                        break
        except Exception as _rh_exc:  # noqa: BLE001
            logger.debug(f"RunningHub operation notice: {_rh_exc}")
    try:
        removed = page.evaluate(
            "() => {\n            let count = 0;\n            const selectors = [\n                '.ant-modal-root:not(.comfy-modal)',\n                '.ant-modal-wrap:not(.comfy-modal)',\n                '.ant-modal-mask',\n                '.el-overlay',\n                '.v-modal',\n                '[class*=\"marketing-modal\"]',\n                '[class*=\"banner-modal\"]',\n                '[class*=\"promotion-modal\"]',\n                '[class*=\"notice-modal\"]',\n                '[class*=\"activity-dialog\"]',\n                '[class*=\"guide-modal\"]'\n            ];\n            for (let sel of selectors) {\n                const els = document.querySelectorAll(sel);\n                els.forEach(el => {\n                    if (!el.querySelector('#graph-canvas') && !el.id.includes('canvas')) {\n                        el.style.display = 'none';\n                        el.remove();\n                        count++;\n                    }\n                });\n            }\n            return count;\n        }"
        )
        if removed and removed > 0:
            logger.info(
                f"🛡️ [Anti-Popup] Removidos {removed} overlays de marketing/bloqueio via DOM."
            )
            dismissed = True
    except Exception as _rh_exc:  # noqa: BLE001
        logger.debug(f"RunningHub operation notice: {_rh_exc}")
    return dismissed


def click_runninghub_execute(page: Page, mode: str = "lite_plus") -> bool:
    """
    Localiza e aciona o botão de execução correto no RunningHub:
    - 'lite_plus': Botão do meio (Lite/Plus - cor dourada/ouro), mandatório para TODOS os workflows (Contas 4, 5 e 7).
    - 'ultra': Botão da direita (Ultra-6000D - cor vermelha/laranja - 48GB VRAM).
    - 'standard': TERMINANTEMENTE PROIBIDO. Se fornecido, é automaticamente redirecionado para 'lite_plus'.
    """
    if not mode or mode.strip().lower() == "standard":
        if mode and mode.strip().lower() == "standard":
            logger.warning(
                "⚠️ Botão 'Standard' está PROIBIDO por diretriz operacional. Forçando 'Lite/Plus' para o workflow."
            )
        mode = "lite_plus"
    logger.info(f"🎯 Acionando botão de execução RunningHub [Modo: {mode.upper()}]...")
    clicked = False
    try:
        res = page.evaluate(
            "(targetMode) => {\n            let mode = (targetMode || 'lite_plus').toLowerCase().trim();\n            if (mode === 'standard') {\n                mode = 'lite_plus';\n            }\n            const isUltra = mode.includes('ultra');\n            const isPlus = mode === 'lite_plus' || mode.includes('plus') || !isUltra;\n            const targetBadgeText = isUltra ? 'Ultra' : 'Lite/Plus';\n\n            // 1. Localizar elemento badge com o texto do modo\n            const allElements = Array.from(document.querySelectorAll(\"*\"));\n            const badgeEl = allElements.find(el => {\n                const t = (el.innerText || el.textContent || '').trim();\n                return t === targetBadgeText || t.includes(targetBadgeText);\n            });\n\n            // Coletar todos os botões de execução visíveis na barra superior\n            const allBtns = Array.from(document.querySelectorAll(\"button, [role='button'], .run-btn, .beveled-btn-left, .beveled-btn-middle, .beveled-btn-center, .beveled-btn-right\"));\n            const runBtns = allBtns.filter(b => {\n                if (b.offsetParent === null && b.offsetWidth === 0) return false;\n                const txt = (b.innerText || b.textContent || '').trim();\n                const rect = b.getBoundingClientRect();\n                return rect.top < 200 && rect.width > 20 && (txt.includes('Executar') || txt.includes('Run') || b.className.includes('run-btn') || b.className.includes('beveled-btn'));\n            });\n\n            // Se encontramos o badge, encontrar o botão correspondente\n            if (badgeEl) {\n                // Caso A: O próprio badge está dentro do botão\n                const parentBtn = badgeEl.closest(\"button, [role='button'], .run-btn\");\n                if (parentBtn) {\n                    parentBtn.click();\n                    const r = parentBtn.getBoundingClientRect();\n                    return { success: true, method: 'closest_button', x: r.left + r.width / 2, y: r.top + r.height / 2 };\n                }\n\n                // Caso B: O botão é irmão ou filho do mesmo container pai (até 4 níveis)\n                let parent = badgeEl.parentElement;\n                for (let i = 0; i < 4 && parent; i++) {\n                    const btn = parent.querySelector(\"button, [role='button'], .run-btn\");\n                    if (btn && (btn.innerText || btn.textContent || '').includes('Executar')) {\n                        btn.click();\n                        const r = btn.getBoundingClientRect();\n                        return { success: true, method: 'container_button', x: r.left + r.width / 2, y: r.top + r.height / 2 };\n                    }\n                    parent = parent.parentElement;\n                }\n\n                // Caso C: Proximidade geométrica (o botão imediatamente abaixo do badge)\n                const badgeRect = badgeEl.getBoundingClientRect();\n                let closest = null;\n                let minDist = Infinity;\n                for (const b of runBtns) {\n                    const bRect = b.getBoundingClientRect();\n                    const dx = (bRect.left + bRect.width / 2) - (badgeRect.left + badgeRect.width / 2);\n                    const dy = bRect.top - badgeRect.bottom;\n                    const dist = Math.sqrt(dx * dx + dy * dy);\n                    if (dist < minDist) {\n                        minDist = dist;\n                        closest = b;\n                    }\n                }\n                if (closest && minDist < 200) {\n                    closest.click();\n                    const r = closest.getBoundingClientRect();\n                    return { success: true, method: 'geometrical_closest_to_badge', x: r.left + r.width / 2, y: r.top + r.height / 2, dist: minDist };\n                }\n            }\n\n            // 2. Se tivermos botões na barra superior:\n            // Ordenar da esquerda para a direita\n            if (runBtns.length >= 3) {\n                runBtns.sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);\n                // runBtns[0] = Standard (esquerda) - TERMINANTEMENTE PROIBIDO\n                // runBtns[1] = Lite/Plus (MEIO) - MANDATÓRIO\n                // runBtns[2] = Ultra 6000D (DIREITA)\n                const targetBtn = isUltra ? runBtns[2] : runBtns[1];\n                targetBtn.click();\n                const r = targetBtn.getBoundingClientRect();\n                return { success: true, method: 'segmented_order_' + (isUltra ? 'ultra' : 'lite_plus'), index: isUltra ? 2 : 1, x: r.left + r.width / 2, y: r.top + r.height / 2 };\n            } else if (runBtns.length === 2) {\n                // Se só tem 2 (Standard na esq e Lite/Plus na dir/meio), Lite/Plus é o segundo (runBtns[1])\n                runBtns.sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);\n                const targetBtn = runBtns[1];\n                targetBtn.click();\n                const r = targetBtn.getBoundingClientRect();\n                return { success: true, method: 'second_of_two_lite_plus', x: r.left + r.width / 2, y: r.top + r.height / 2 };\n            }\n\n            // 3. Classes específicas do RunningHub para Lite/Plus (botão do meio)\n            if (!isUltra) {\n                for (const sel of [\n                    '.beveled-btn-center',\n                    '.beveled-btn-middle',\n                    '.beveled-btn-mid',\n                    '[class*=\"btn-center\"]',\n                    '[class*=\"btn-middle\"]'\n                ]) {\n                    const el = document.querySelector(sel);\n                    if (el && el.offsetParent !== null) {\n                        el.click();\n                        const r = el.getBoundingClientRect();\n                        return { success: true, method: 'class_' + sel, x: r.left + r.width / 2, y: r.top + r.height / 2 };\n                    }\n                }\n            }\n\n            return { success: false };\n        }",
            mode,
        )
        if res and res.get("success"):
            logger.info(
                f"✅ Botão Executar [{mode.upper()}] acionado via DOM evaluate ({res.get('method')})!"
            )
            clicked = True
            if "x" in res and "y" in res and (res["x"] > 0) and (res["y"] > 0):
                try:
                    page.mouse.click(res["x"], res["y"])
                    logger.info(
                        f"🖱️ Clique físico de mouse enviado nas coordenadas ({res['x']:.0f}, {res['y']:.0f})."
                    )
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Aviso no clique evaluate do botão de execução: {e}")
    if not clicked:
        if "ultra" in mode:
            ultra_selectors = [
                "xpath=//*[contains(text(), 'Ultra')]/ancestor::*[contains(@class, 'btn') or self::button]",
                "xpath=//*[contains(text(), 'Ultra')]/following::button[1]",
                "xpath=//*[contains(text(), 'Ultra')]/parent::*//button",
                "xpath=//*[contains(text(), '6000D')]/ancestor::*[contains(@class, 'btn') or self::button]",
                "button.beveled-btn-right.run-btn",
                "button.beveled-btn-right",
            ]
            for sel in ultra_selectors:
                try:
                    candidates = page.locator(sel)
                    for c_idx in range(candidates.count()):
                        item = candidates.nth(c_idx)
                        if item.is_visible():
                            item.click(timeout=3000)
                            logger.info(
                                f"✅ Botão Executar Ultra 6000D acionado via seletor: {sel}"
                            )
                            clicked = True
                            break
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
                if clicked:
                    break
            if not clicked:
                try:
                    exec_btns = page.locator(
                        "button:has-text('Executar'), [role='button']:has-text('Executar')"
                    )
                    cnt = exec_btns.count()
                    if cnt >= 3:
                        ultra_btn = exec_btns.nth(2)
                        if ultra_btn.is_visible():
                            ultra_btn.click(timeout=3000)
                            logger.info(
                                "✅ Botão Executar Ultra 6000D (da direita - índice 2) acionado com sucesso!"
                            )
                            clicked = True
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
        else:
            plus_selectors = [
                "xpath=//*[contains(text(), 'Lite/Plus')]/ancestor::*[contains(@class, 'btn') or self::button]",
                "xpath=//*[contains(text(), 'Lite/Plus')]/following::button[1]",
                "xpath=//*[contains(text(), 'Lite/Plus')]/parent::*//button",
                "xpath=//*[contains(text(), 'Lite/Plus')]/ancestor::*[position()<=3]//button",
                "button.beveled-btn-center.run-btn",
                "button.beveled-btn-middle.run-btn",
                "button.beveled-btn-center",
                "button.beveled-btn-middle",
            ]
            for sel in plus_selectors:
                try:
                    candidates = page.locator(sel)
                    for c_idx in range(candidates.count()):
                        item = candidates.nth(c_idx)
                        if item.is_visible():
                            item.click(timeout=3000)
                            logger.info(
                                f"✅ Botão Executar Lite/Plus (do meio) acionado via seletor: {sel}"
                            )
                            clicked = True
                            break
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
                if clicked:
                    break
            if not clicked:
                try:
                    exec_btns = page.locator(
                        "button:has-text('Executar'), [role='button']:has-text('Executar')"
                    )
                    cnt = exec_btns.count()
                    if cnt >= 2:
                        middle_btn = exec_btns.nth(1)
                        if middle_btn.is_visible():
                            middle_btn.click(timeout=3000)
                            logger.info(
                                "✅ Botão Executar Lite/Plus (do meio - índice 1) acionado com sucesso!"
                            )
                            clicked = True
                    elif cnt == 1:
                        exec_btns.first.click(timeout=3000)
                        clicked = True
                except Exception as e:  # noqa: BLE001
                    logger.debug(f"Aviso no fallback de índice para Lite/Plus: {e}")
    if not clicked:
        logger.warning(
            f"⚠️ Não foi possível localizar o botão {mode.upper()} via seletores; disparando atalho Control+Enter..."
        )
        page.keyboard.press("Control+Enter")
        clicked = True
    return clicked


def ensure_chrome_cdp_desktop(account: int, workflow_url: str) -> bool:
    """
    Garante que uma instância do Google Chrome esteja em execução na área de trabalho
    interativa do Windows (WinSta0\\Default) com a porta de depuração 9222 ativa e pronta
    para conexões CDP sem falhas de desktop isolado.
    """
    import urllib.request

    try:
        with urllib.request.urlopen("http://localhost:9222/json/version", timeout=1):
            logger.info("⚡ Porta 9222 já está ativa e pronta para conexão CDP!")
            return True
    except Exception as _rh_exc:  # noqa: BLE001
        logger.debug(f"RunningHub operation notice: {_rh_exc}")
    if sys.platform != "win32":
        return False
    chrome_candidates = [
        Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
        Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
    ]
    chrome_path = next((p for p in chrome_candidates if p.exists()), None)
    if not chrome_path:
        return False
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if not local_app_data:
        local_app_data = str(Path.home() / "AppData" / "Local")
    base_user_data = Path(local_app_data) / "Google" / "Chrome" / "User Data"
    debug_user_data = Path(local_app_data) / "Google" / "Chrome" / "User Data Debug"
    if base_user_data.exists() and (not debug_user_data.exists()):
        try:
            import shutil

            debug_user_data.mkdir(parents=True, exist_ok=True)
            for item in ["Local State", "Default"]:
                s = base_user_data / item
                d = debug_user_data / item
                if s.exists() and (not d.exists()):
                    if s.is_dir():
                        shutil.copytree(
                            s,
                            d,
                            ignore=shutil.ignore_patterns(
                                "Cache*", "Code Cache*", "GPUCache*"
                            ),
                        )
                    else:
                        shutil.copy2(s, d)
            logger.info(
                f"📂 Perfil do Chrome clonado com sucesso para ambiente CDP ({debug_user_data})"
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Aviso ao clonar perfil do Chrome: {e}")
    singleton_lock = debug_user_data / "SingletonLock"
    if singleton_lock.exists():
        try:
            singleton_lock.unlink()
        except Exception as _rh_exc:  # noqa: BLE001
            logger.debug(f"RunningHub operation notice: {_rh_exc}")
    si = subprocess.STARTUPINFO()
    try:
        import ctypes

        user32 = ctypes.windll.user32
        hdesk = user32.OpenDesktopW("Default", 0, False, 511)
        if hdesk:
            si.lpDesktop = "WinSta0\\Default"  # type: ignore[attr-defined]
    except Exception as _rh_exc:  # noqa: BLE001
        logger.debug(f"RunningHub operation notice: {_rh_exc}")
    unified_rh_session = BASE_DIR / "chrome_session" / "runninghub"
    if (
        unified_rh_session.exists()
        and (unified_rh_session / "storage_state.json").exists()
    ):
        target_profile = unified_rh_session
        logger.info(f"📂 Usando perfil autenticado do RunningHub: {target_profile}")
    elif debug_user_data.exists():
        target_profile = debug_user_data
    else:
        target_profile = BASE_DIR / "data" / "sessions" / f"chrome_cdp_acc{account}"
    target_profile.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(chrome_path),
        "--remote-debugging-port=9222",
        "--remote-allow-origins=*",
        f"--user-data-dir={target_profile}",
        workflow_url,
    ]
    try:
        flags = 8 | 512
        proc = subprocess.Popen(cmd, startupinfo=si, creationflags=flags)
        logger.info(
            f"🚀 Chrome iniciado na área de trabalho interativa (WinSta0\\Default) com porta 9222 (PID: {proc.pid})!"
        )
        for _ in range(15):
            time.sleep(1)
            try:
                with urllib.request.urlopen(
                    "http://localhost:9222/json/version", timeout=1
                ):
                    logger.info("⚡ Porta 9222 confirmada online via CDP!")
                    return True
            except Exception as _rh_exc:  # noqa: BLE001
                logger.debug(f"RunningHub operation notice: {_rh_exc}")
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Falha ao iniciar Chrome interativo com porta 9222: {e}")
    return False


def resolve_execution_mode(
    execute_mode: str | None, cfg: dict[str, Any] | None = None
) -> str:
    """Resolve effective RunningHub execution mode, enforcing Lite/Plus over prohibited Standard."""
    effective = execute_mode or (cfg or {}).get("execute_mode", "lite_plus")
    if not effective or effective.strip().lower() == "standard":
        if effective and effective.strip().lower() == "standard":
            logger.warning(
                "⚠️ Modo 'standard' bloqueado por diretriz: Lite/Plus é mandatório em todos os workflows do RunningHub. Redirecionando para 'lite_plus'."
            )
        return "lite_plus"
    return effective


def run_factory_bot(
    account: int | str = DEFAULT_ACCOUNT,
    output_node_id: int | None = None,
    max_batches: int = 1,
    all_batches: bool = False,
    batch_size: int | None = None,
    prompt_nodes: list[int] | None = None,
    destination_dir: Path | None = None,
    session_dir: Path | None = None,
    input_image_path: str | Path | None = None,
    custom_prompt_text: str | None = None,
    custom_script_text: str | None = None,
    custom_emotion_text: str | None = None,
    custom_speed: float | None = None,
    custom_music_style: str | None = None,
    custom_music_structure: str | None = None,
    custom_music_duration: float | None = None,
    custom_video_duration: float | None = None,
    upload_wait_sec: int | None = None,
    execute_mode: str | None = None,
) -> dict[str, Any]:
    """
    Executa a Fábrica RPA DarkFactory entre CosyVoice (#4), MiniMax Music 3 (#5) e MiniMax H3 Cinematic (#7):
    - CosyVoice (Conta 4): Roteiro no Nó #345, Emoção no Nó #355, e captura direta no SaveAudio #346.
    - MiniMax Music (Conta 5): Estilo no Nó #15, Estrutura no Nó #16, Duração no Nó #14 e captura no SaveAudio #7.
    - MiniMax H3 Cinematic (Conta 7): Ingestão de imagem no Nó #48 (图1), prompt no Nó #35, duração no Nó #66 e saída sem watermark no Nó #107 FeiHou.
    """
    if isinstance(account, str):
        if account.isdigit():
            account = int(account)
        elif account.lower() in ("cosyvoice", "audio", "narration"):
            account = 4
        elif account.lower() in ("minimax_music", "minimax", "music", "soundtrack"):
            account = 5
        elif account.lower() in (
            "minimax_h3",
            "minimax_video",
            "h3",
            "h3_cinematic",
            "video_minimax_h3_cinematic",
        ):
            account = 7
    cfg = get_account_config(account)
    account = cfg["account"]
    out_node = output_node_id if output_node_id is not None else cfg["output_node"]
    input_node = cfg.get("input_node", 48)
    batch_size if batch_size is not None else cfg["default_batch_size"]
    prompt_nodes if prompt_nodes is not None else cfg["prompt_nodes"]
    target_dir = (
        destination_dir if destination_dir is not None else cfg["destination_dir"]
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    save_mode = cfg["save_mode"]
    effective_execute_mode = resolve_execution_mode(execute_mode, cfg)
    workflow_url = cfg["workflow_url"]
    workflow_id = cfg["workflow_id"]
    from src.factory.stealth_profile import (
        build_stealth_init_script,
        get_playwright_launch_options,
        get_stealth_fingerprint,
    )

    fp = get_stealth_fingerprint(account)
    stealth_script = build_stealth_init_script(fp)
    launch_kwargs = get_playwright_launch_options(account=account, base_dir=BASE_DIR)
    if session_dir:
        launch_kwargs["user_data_dir"] = session_dir
    else:
        unified_rh_session = BASE_DIR / "chrome_session" / "runninghub"
        if (
            unified_rh_session.exists()
            and (unified_rh_session / "storage_state.json").exists()
        ):
            launch_kwargs["user_data_dir"] = str(unified_rh_session)
    user_data_dir = Path(launch_kwargs["user_data_dir"])
    logger.info("=" * 65)
    role = cfg.get("role", "")
    if role == "audio_narration_cosyvoice" or "cosyvoice" in role:
        logger.info("🎙️ INICIANDO FÁBRICA RPA — CONTA 1 (COSYVOICE AUDIO NARRATION)")
        logger.info(f"  • Modo de Salvamento: AUDIO OUTPUT (Nó #{out_node})")
        logger.info(f"  • Nó Roteiro / Fala:  #{cfg.get('script_node', 345)}")
        logger.info(f"  • Nó Emoção / Tom:    #{cfg.get('emotion_node', 355)}")
    elif role == "soundtrack_minimax_music" or "music" in role:
        logger.info(
            "🎼 INICIANDO FÁBRICA RPA — CONTA 1 (MINIMAX MUSIC 3 TRILHA SONORA CINEMATOGRÁFICA)"
        )
        logger.info(f"  • Modo de Salvamento: AUDIO FLAC/WAV (Nó #{out_node})")
        logger.info(f"  • Nó Estilo Musical:  #{cfg.get('style_node', 15)}")
        logger.info(f"  • Nó Estrutura/Letra: #{cfg.get('structure_node', 16)}")
        logger.info(f"  • Nó Duração:         #{cfg.get('duration_node', 14)}")
    else:
        logger.info(
            "🎬 INICIANDO FÁBRICA RPA — CONTA 1 (MINIMAX H3 CINEMÁTICO V2 TURBO)"
        )
        logger.info(
            f"  • Modo de Salvamento: VÍDEO SEM WATERMARK (Nó #{out_node} FeiHou)"
        )
        logger.info(f"  • Nó Ingestão Imagem: #{input_node} (Load Image)")
        logger.info(
            f"  • Nó Injeção Prompt:  #{cfg.get('prompt_node', 238)} (PrimitiveStringMultiline)"
        )
        logger.info(
            f"  • Nó Duração Vídeo:   #{cfg.get('duration_node', 227)} (PrimitiveFloat)"
        )
    gpu_label = (
        fp.webgl_renderer.split("(")[1].split(")")[0]
        if "(" in fp.webgl_renderer
        else "Spoofed GPU"
    )
    logger.info(f"  • Stealth Fingerprint: GPU {gpu_label}")
    logger.info(
        f"  • Stealth Hardware:    {fp.hardware_concurrency} cores | {fp.device_memory} GB RAM | {fp.screen_width}x{fp.screen_height}"
    )
    logger.info(f"  • Workflow URL:       {workflow_url}")
    logger.info(f"  • Workflow ID:        {workflow_id}")
    logger.info(f"  • Sessão Browser:     {user_data_dir.name}")
    logger.info(f"  • Pasta Destino:      {target_dir}")
    logger.info("=" * 65)
    benchmark_stats = {
        "account": account,
        "role": cfg["role"],
        "batches_completed": 0,
        "total_images_saved": 0,
        "total_duration_sec": 0.0,
        "avg_sec_per_image": 0.0,
        "saved_files": [],
    }
    ensure_chrome_cdp_desktop(account, workflow_url)
    with sync_playwright() as p:
        browser: Any = None
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            logger.info("⚡ Conectado ao Chrome existente via porta 9222!")
        except Exception as _rh_exc:  # noqa: BLE001
            logger.debug(f"RunningHub operation notice: {_rh_exc}")
        if not browser:
            browser = p.chromium.launch_persistent_context(**launch_kwargs)
        state_file = Path(launch_kwargs.get("user_data_dir", "")) / "storage_state.json"
        if not state_file.exists():
            state_file = (
                BASE_DIR / "chrome_session" / "runninghub" / "storage_state.json"
            )
        if state_file.exists():
            try:
                state_data = json.loads(state_file.read_text(encoding="utf-8"))
                cookies = state_data.get("cookies", [])
                if cookies:
                    if hasattr(browser, "add_cookies"):
                        browser.add_cookies(cookies)
                    elif hasattr(browser, "contexts") and browser.contexts:
                        for ctx in browser.contexts:
                            ctx.add_cookies(cookies)
            except Exception as e:  # noqa: BLE001
                logger.debug(f"Aviso ao injetar cookies: {e}")
        try:
            if hasattr(browser, "add_init_script"):
                browser.add_init_script(stealth_script)
            elif hasattr(browser, "contexts") and browser.contexts:
                for ctx in browser.contexts:
                    ctx.add_init_script(stealth_script)
            logger.info(
                f"🛡️ Script stealth ativado com sucesso para Conta {account} ({fp.screen_width}x{fp.screen_height})!"
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Aviso ao injetar script stealth no contexto: {e}")
        try:
            target_page = None
            all_pages: list[Any] = []
            if hasattr(browser, "contexts") and browser.contexts:
                for ctx in browser.contexts:
                    all_pages.extend(ctx.pages)
            elif hasattr(browser, "pages"):
                all_pages.extend(browser.pages)
            for p_cand in all_pages:
                try:
                    if "runninghub" in p_cand.url:
                        target_page = p_cand
                        logger.info(
                            f"🎯 Aba existente do RunningHub encontrada ({p_cand.url})!"
                        )
                        break
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
            if target_page:
                page = target_page
                try:
                    page.evaluate(stealth_script)
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
                try:
                    page.bring_to_front()
                    if workflow_id not in page.url:
                        logger.info(f"Navegando para o workflow {workflow_id}...")
                        page.goto(
                            workflow_url, wait_until="domcontentloaded", timeout=60000
                        )
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
            else:
                page = all_pages[0] if all_pages else browser.new_page()
                try:
                    page.evaluate(stealth_script)
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
                logger.info(f"Abrindo workflow ({workflow_id})...")
                try:
                    page.goto(
                        workflow_url, wait_until="domcontentloaded", timeout=60000
                    )
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Aviso ao abrir RunningHub ({e}). Prosseguindo...")
            time.sleep(1.5)
            close_unwanted_tabs(browser, workflow_id)
            dismiss_runninghub_popups(page)
            logger.info("Aguardando carregamento completo do workflow ComfyUI...")
            comfy_frame: Any = None
            loaded = False
            for step in range(120):
                if step % 2 == 0:
                    dismiss_runninghub_popups(page)
                    close_unwanted_tabs(browser, workflow_id)
                if step < 10 or step % 5 == 0:
                    wf_err = detect_runninghub_workflow_error(page)
                    if wf_err:
                        logger.error(
                            f"🛑 [FATAL] {wf_err} (Workflow ID: {workflow_id})"
                        )
                        raise RunningHubWorkflowNotFoundError(workflow_id, wf_err)
                try:
                    is_login = page.evaluate(
                        "() => window.location.href.includes('/login') || !!document.querySelector('.login-modal, .login-container, .ant-modal-content form input[type=\"password\"]')"
                    )
                    if is_login and step % 5 == 0:
                        logger.info(
                            f"🔑 [Conta {account}] Aguardando login do usuário na janela do navegador... (step {step + 1}/120)"
                        )
                except Exception as _rh_exc:  # noqa: BLE001
                    logger.debug(f"RunningHub operation notice: {_rh_exc}")
                for f in page.frames:
                    try:
                        cnt = f.evaluate(
                            "() => window.app && window.app.graph && window.app.graph._nodes ? window.app.graph._nodes.length : 0"
                        )
                        if cnt and cnt >= 5:
                            comfy_frame = f
                            loaded = True
                            logger.info(
                                f"✅ Workflow carregado! Total de nós no grafo: {cnt}"
                            )
                            break
                    except Exception:  # noqa: BLE001, S112
                        continue
                if loaded:
                    break
                time.sleep(2)
                if step % 5 == 0 and (not is_login):
                    logger.info(f"⏳ Aguardando nós ({step + 1}/120)...")
            if not loaded:
                logger.error(
                    f"Tempo limite atingido aguardando o workflow {workflow_id}. Encerrando."
                )
                return benchmark_stats
            batch_count = 0
            while True:
                if not all_batches and batch_count >= max_batches:
                    break
                v_item = None
                ref_img = None
                p_text_video = ""
                batch_prompts: list[str] = []
                if (
                    account in (7, "minimax_h3")
                    or cfg.get("role") == "video_minimax_h3_cinematic"
                ):
                    p_text_video = custom_prompt_text or ""
                    if not p_text_video:
                        v_item = _load_next_pending_minimax_prompt()
                        if v_item:
                            p_text_video = v_item["prompt"]
                    if input_image_path and Path(input_image_path).exists():
                        ref_img = Path(input_image_path)
                batch_count += 1
                expected_images = 1
                close_unwanted_tabs(browser, workflow_id)
                dismiss_runninghub_popups(page)
                time.sleep(0.5)
                if account in (4, 1, "cosyvoice") and (
                    cfg.get("role") == "audio_narration_cosyvoice"
                    or "cosyvoice" in str(cfg.get("role"))
                ):
                    s_node = cfg.get("script_node", 345)
                    e_node = cfg.get("emotion_node", 355)
                    sp_node = cfg.get("speed_node", 352)
                    s_text = (
                        custom_script_text
                        or custom_prompt_text
                        or (
                            batch_prompts[0]
                            if batch_prompts
                            else "At 12:15 AM on September 26, 1983, a red siren illuminated a top-secret Soviet bunker outside Moscow..."
                        )
                    )
                    e_text = (
                        custom_emotion_text
                        or "Speak with controlled urgency and rising dread, deep baritone documentary tone, sharp articulation."
                    )
                    logger.info(
                        f"🎙️ [CosyVoice] Injetando roteiro no Nó #{s_node} e emoção no Nó #{e_node}..."
                    )
                    inject_video_prompt_to_node(comfy_frame, s_node, s_text)
                    inject_video_prompt_to_node(comfy_frame, e_node, e_text)
                    if custom_speed is not None:
                        try:
                            comfy_frame.evaluate(
                                "({nodeId, speed}) => {\n                                if (typeof window.app !== 'undefined' && window.app.graph) {\n                                    const node = window.app.graph.getNodeById(nodeId);\n                                    if (node && node.widgets) {\n                                        const spW = node.widgets.find(w => w.name === 'speed');\n                                        if (spW) {\n                                            spW.value = speed;\n                                            if (spW.callback) spW.callback(speed);\n                                        }\n                                    }\n                                }\n                            }",
                                {"nodeId": sp_node, "speed": custom_speed},
                            )
                        except Exception as _rh_exc:  # noqa: BLE001
                            logger.debug(f"RunningHub operation notice: {_rh_exc}")
                    time.sleep(1.0)
                elif (
                    account in (5, "minimax_music")
                    or cfg.get("role") == "soundtrack_minimax_music"
                ):
                    st_node = cfg.get("style_node", 15)
                    struct_node = cfg.get("structure_node", 16)
                    dur_node = cfg.get("duration_node", 14)
                    st_text = (
                        custom_music_style
                        or custom_prompt_text
                        or "### Global Metadata\n[Instrumental track, purely orchestral score, no vocals, non-vocal, cinematic background soundtrack]\n### Vocal Details\n[No vocals, instrumental only, no singing, no voice, no choir, no humming]\n### Style Description\nHans Zimmer style dark cinematic tension soundtrack, 60 BPM pulse, analog synthesizer drones, cello swells, subtle acoustic ticking, sub-bass rumble, Nolan thriller soundscape"
                    )
                    struct_text = (
                        custom_music_structure
                        or "[Instrumental]\n[Intro: Instrumental]\n[Tension: Instrumental]\n[Climax: Instrumental]\n[Outro: Instrumental]"
                    )
                    dur_val = float(custom_music_duration or 180.0)
                    logger.info(
                        f"🎼 [MiniMax Music] Injetando estilo no Nó #{st_node} e estrutura no Nó #{struct_node}..."
                    )
                    inject_video_prompt_to_node(comfy_frame, st_node, st_text)
                    inject_video_prompt_to_node(comfy_frame, struct_node, struct_text)
                    try:
                        comfy_frame.evaluate(
                            "({nodeId, dur}) => {\n                            if (typeof window.app !== 'undefined' && window.app.graph) {\n                                const node = window.app.graph.getNodeById(nodeId);\n                                if (node && node.widgets) {\n                                    const w = node.widgets.find(w => w.name === 'value') || node.widgets[0];\n                                    if (w) {\n                                        w.value = dur;\n                                        if (w.callback) w.callback(dur);\n                                    }\n                                }\n                            }\n                        }",
                            {"nodeId": dur_node, "dur": dur_val},
                        )
                        logger.info(
                            f"⏱️ [MiniMax Music] Duração configurada para {dur_val}s no Nó #{dur_node}."
                        )
                    except Exception as e:  # noqa: BLE001
                        logger.warning(
                            f"⚠️ Aviso ao configurar duração no Nó #{dur_node}: {e}"
                        )
                    time.sleep(1.0)
                elif (
                    account in (7, "minimax_h3")
                    or cfg.get("role") == "video_minimax_h3_cinematic"
                ):
                    in_img_node = cfg.get("input_image_node", 199)
                    p_node = cfg.get("prompt_node", 238)
                    dur_node = cfg.get("duration_node", 227)
                    dur_val = float(custom_video_duration or 10.0)
                    if ref_img and ref_img.exists():
                        target_ar = "16:9"
                        upload_ref = optimize_reference_image_for_video(
                            ref_img, aspect_ratio=target_ar
                        )
                        logger.info(
                            f"📤 [MiniMax H3] Modo I2V/REF2V: Injetando imagem de referência ({upload_ref.name}) no Nó #{in_img_node} (Load Image 图1)..."
                        )
                        upload_image_to_node(page, comfy_frame, in_img_node, upload_ref)
                        effective_wait = (
                            upload_wait_sec
                            if upload_wait_sec is not None
                            else cfg.get(
                                "upload_wait_sec", DEFAULT_IMAGE_UPLOAD_WAIT_SEC
                            )
                        )
                        logger.info(
                            f"⏳ [MiniMax H3] Aguardando {effective_wait}s para o servidor carregar a imagem no Nó #{in_img_node}..."
                        )
                        for s in range(effective_wait, 0, -5):
                            chunk = min(5, s)
                            logger.info(
                                f"⏳ [Nó #{in_img_node} Load Image] Carregando imagem... {s}s restantes"
                            )
                            time.sleep(chunk)
                        logger.info(f"✅ [Nó #{in_img_node} Load Image] Imagem pronta.")
                    else:
                        logger.info(
                            "🎬 [MiniMax H3] Modo T2V (Text-to-Video) ativo: Geração 100% por prompt, sem injeção de imagem."
                        )
                    if p_text_video:
                        logger.info(
                            f"📝 [MiniMax H3] Injetando prompt cinemático no Nó #{p_node}..."
                        )
                        inject_video_prompt_to_node(comfy_frame, p_node, p_text_video)
                        time.sleep(1.0)
                    try:
                        comfy_frame.evaluate(
                            "({nodeId, dur}) => {\n                            if (typeof window.app !== 'undefined' && window.app.graph) {\n                                const node = window.app.graph.getNodeById(nodeId);\n                                if (node && node.widgets) {\n                                    const w = node.widgets.find(w => w.name === 'value') || node.widgets[0];\n                                    if (w) {\n                                        w.value = dur;\n                                        if (w.callback) w.callback(dur);\n                                    }\n                                }\n                            }\n                        }",
                            {"nodeId": dur_node, "dur": dur_val},
                        )
                        logger.info(
                            f"⏱️ [MiniMax H3] Duração configurada para {dur_val}s no Nó #{dur_node}."
                        )
                    except Exception as e:  # noqa: BLE001
                        logger.warning(
                            f"⚠️ Aviso ao configurar duração no Nó #{dur_node}: {e}"
                        )
                initial_node_videos: list[str] = []
                initial_node_audios: list[str] = []
                if account in (4, 5) or cfg.get("role") in (
                    "audio_narration_cosyvoice",
                    "soundtrack_minimax_music",
                ):
                    initial_node_audios = get_node_audios(page, out_node)
                    logger.info(
                        f"🚫 [{cfg['role']}] Registrados {len(initial_node_audios)} áudios pré-existentes na blacklist antes da execução no Nó #{out_node}."
                    )
                if (
                    account in (7, "minimax_h3")
                    or cfg.get("role") == "video_minimax_h3_cinematic"
                ):
                    tag_v = "MiniMax H3"
                    initial_node_videos = get_node_videos(page, out_node)
                    for f in page.frames:
                        try:
                            dom_vids = f.evaluate(
                                "() => {\n                                const vEls = Array.from(document.querySelectorAll('video'));\n                                return vEls.map(v => v.src || v.currentSrc).filter(Boolean);\n                            }"
                            )
                            if dom_vids:
                                initial_node_videos.extend(dom_vids)
                        except Exception as _rh_exc:  # noqa: BLE001
                            logger.debug(f"RunningHub operation notice: {_rh_exc}")
                    initial_node_videos = list(dict.fromkeys(initial_node_videos))
                    logger.info(
                        f"🚫 [{tag_v}] Registrados {len(initial_node_videos)} vídeos pré-existentes na blacklist antes da execução no Nó #{out_node}."
                    )
                    try:
                        comfy_frame.evaluate(
                            "(id) => {\n                            if (typeof window.app !== 'undefined' && window.app.graph) {\n                                const node = window.app.graph.getNodeById(id);\n                                if (node) {\n                                    if (node.video) {\n                                        if (node.video.setAttribute) node.video.setAttribute('data-pre-existing', 'true');\n                                        node.video.src = '';\n                                    }\n                                    node.video = null;\n                                    node.imgs = [];\n                                    if (node.widgets) {\n                                        for (const w of node.widgets) {\n                                            if (w.element && (w.element.tagName === 'VIDEO' || (w.element.querySelector && w.element.querySelector('video')))) {\n                                                const v = w.element.tagName === 'VIDEO' ? w.element : w.element.querySelector('video');\n                                                if (v) {\n                                                    if (v.setAttribute) v.setAttribute('data-pre-existing', 'true');\n                                                    v.src = '';\n                                                }\n                                            }\n                                            if (w.value && typeof w.value === 'string' && (w.value.endsWith('.mp4') || w.value.endsWith('.webm') || w.value.endsWith('.mov'))) {\n                                                w.value = '';\n                                            }\n                                        }\n                                    }\n                                }\n                            }\n                            const allVids = Array.from(document.querySelectorAll('video'));\n                            allVids.forEach(v => { if (v.setAttribute) v.setAttribute('data-pre-existing', 'true'); });\n                        }",
                            out_node,
                        )
                        logger.info(
                            f"🧹 [{tag_v}] Nó #{out_node} limpo e isolado no ComfyUI. Nenhum vídeo antigo será aceito."
                        )
                    except Exception as e:  # noqa: BLE001
                        logger.debug(f"Aviso ao limpar Nó #{out_node}: {e}")
                logger.info(
                    f"Acionando botão de Execução ({effective_execute_mode.upper()})..."
                )
                try:
                    clicked = click_runninghub_execute(
                        page, mode=effective_execute_mode
                    )
                    if clicked:
                        logger.info(
                            f"✅ Geração iniciada no RunningHub via botão {effective_execute_mode.upper()}!"
                        )
                    time.sleep(1.5)
                    has_val_err = False
                    for f in page.frames:
                        try:
                            val_err = f.evaluate(
                                "() => {\n                                const bodyText = document.body ? document.body.innerText : '';\n                                if (bodyText.includes('Custom validation failed for node') || bodyText.includes('Incorrect values in the current workflow')) {\n                                    return true;\n                                }\n                                return false;\n                            }"
                            )
                            if val_err:
                                has_val_err = True
                                break
                        except Exception as _rh_exc:  # noqa: BLE001
                            logger.debug(f"RunningHub operation notice: {_rh_exc}")
                    if has_val_err:
                        logger.warning(
                            "⚠️ Detectado alerta de validação no ComfyUI pós-execução. Fechando modal..."
                        )
                        dismiss_runninghub_popups(page)
                except Exception as e:  # noqa: BLE001
                    logger.error(f"Erro ao clicar em Executar: {e}")
                batch_saved_files: list[str] = []
                batch_start_time = time.time()
                images_saved = 0
                if (
                    save_mode == "video_output"
                    or account in (7, "minimax_h3")
                    or cfg.get("role") == "video_minimax_h3_cinematic"
                ):
                    tag_v = "MiniMax H3"
                    default_wait = 1800
                    max_wait_video = int(
                        os.getenv(
                            "RUNNINGHUB_MINIMAX_H3_MAX_WAIT_SEC", str(default_wait)
                        )
                    )
                    logger.info(
                        f"⏳ [{tag_v}] Monitorando renderização no Nó #{out_node} (aguardando conclusão da geração no RunningHub)..."
                    )
                    video_saved = False
                    video_wait_start = time.time()
                    last_heartbeat = video_wait_start
                    generation_started = False
                    while True:
                        page.keyboard.press("Escape")
                        task_state = {
                            "isGenerating": False,
                            "timer": None,
                            "hasFailed": False,
                        }
                        try:
                            task_state = page.evaluate(
                                "() => {\n                                const bodyText = document.body ? document.body.innerText : '';\n                                const isGenerating = /Gerando\\s+\\d{1,2}:\\d{2}/i.test(bodyText) ||\n                                                     /Gerando\\s*\\.{0,3}/i.test(bodyText) ||\n                                                     /Fila/i.test(bodyText);\n                                const timerMatch = bodyText.match(/Gerando\\s+(\\d{1,2}:\\d{2})/);\n                                const timer = timerMatch ? timerMatch[1] : null;\n                                const activeError = document.querySelector('.ant-modal-confirm-error, .ant-notification-notice-error, .ant-message-error');\n                                const hasFailed = !!activeError && !isGenerating;\n                                return { isGenerating, timer, hasFailed };\n                            }"
                            )
                        except Exception as _rh_exc:  # noqa: BLE001
                            logger.debug(f"RunningHub operation notice: {_rh_exc}")
                        is_generating = task_state.get("isGenerating", False)
                        timer_str = task_state.get("timer")
                        has_failed = task_state.get("hasFailed", False)
                        if is_generating:
                            generation_started = True
                        now = time.time()
                        elapsed_sec = int(now - video_wait_start)
                        if now - last_heartbeat >= 20:
                            elapsed_min = elapsed_sec // 60
                            elapsed_rem = elapsed_sec % 60
                            if is_generating:
                                status_info = f"Gerando {timer_str or f'{elapsed_min}m {elapsed_rem}s'}"
                                logger.info(
                                    f"⏳ [{tag_v}] Renderização em andamento no RunningHub ({status_info})..."
                                )
                            elif generation_started:
                                logger.info(
                                    f"⏳ [{tag_v}] Tarefa finalizada no RunningHub! Coletando novo vídeo no Nó #{out_node} ({elapsed_min}m {elapsed_rem}s decorridos)..."
                                )
                            else:
                                logger.info(
                                    f"⏳ [{tag_v}] Aguardando início do processamento no servidor ({elapsed_sec}s decorridos)..."
                                )
                            last_heartbeat = now
                        if (
                            not is_generating
                            and generation_started
                            or (elapsed_sec >= 180 and (not is_generating))
                        ):
                            current_node_videos = get_node_videos(page, out_node)
                            new_vids = [
                                v
                                for v in current_node_videos
                                if v not in initial_node_videos
                            ]
                            if new_vids:
                                for candidate_vid in new_vids:
                                    logger.info(
                                        f"🎥 Novo vídeo [{tag_v}] detectado no Nó #{out_node} ({candidate_vid})! Extraindo arquivo final..."
                                    )
                                    saved_name = save_video_from_src(
                                        page,
                                        candidate_vid,
                                        destination_dir=target_dir,
                                        prefix=cfg["prefix"],
                                    )
                                    if saved_name:
                                        saved_path = target_dir / saved_name
                                        if (
                                            saved_path.exists()
                                            and saved_path.stat().st_size > 100000
                                        ):
                                            images_saved += 1
                                            batch_saved_files.append(saved_name)
                                            video_saved = True
                                            elapsed_total_min = elapsed_sec // 60
                                            elapsed_total_sec = elapsed_sec % 60
                                            logger.info(
                                                f"✅ Novo vídeo [{tag_v}] gravado com sucesso: {saved_name} ({elapsed_total_min}m {elapsed_total_sec}s decorridos, {saved_path.stat().st_size // 1024} KB) em {target_dir.name}!"
                                            )
                                            if (
                                                v_item
                                                and isinstance(v_item, dict)
                                                and ("index" in v_item)
                                            ):
                                                _mark_minimax_prompt_generated(
                                                    v_item["index"], saved_name
                                                )
                                            logger.info(
                                                "🛑 Cancelando tarefa ativa no RunningHub pós-salvamento para economizar créditos GPU..."
                                            )
                                            cancel_runninghub_task(page)
                                            break
                                if video_saved:
                                    break
                        if has_failed and generation_started:
                            logger.error(
                                "❌ Tarefa reportou erro ativo no painel do RunningHub!"
                            )
                            break
                        if elapsed_sec > max_wait_video:
                            logger.warning(
                                f"⚠️ Limite máximo de espera por renderização de vídeo atingido ({max_wait_video // 60} min)."
                            )
                            break
                        time.sleep(4)
                elif save_mode == "audio_output" or account in (4, 5):
                    max_wait_audio = int(
                        os.getenv("RUNNINGHUB_AUDIO_MAX_WAIT_SEC", "300")
                    )
                    pipeline_tag = (
                        "MiniMax Music"
                        if account == 5 or cfg.get("role") == "soundtrack_minimax_music"
                        else "CosyVoice Narração"
                    )
                    logger.info(
                        f"⏳ [{pipeline_tag}] Monitorando geração de áudio no Nó #{out_node}..."
                    )
                    audio_saved = False
                    audio_wait_start = time.time()
                    last_heartbeat = audio_wait_start
                    while True:
                        page.keyboard.press("Escape")
                        now = time.time()
                        elapsed_sec = int(now - audio_wait_start)
                        if now - last_heartbeat >= 10:
                            logger.info(
                                f"⏳ [{pipeline_tag}] Monitorando Nó #{out_node}... ({elapsed_sec}s decorridos)"
                            )
                            last_heartbeat = now
                        current_node_audios = get_node_audios(page, out_node)
                        new_auds = [
                            a
                            for a in current_node_audios
                            if a not in initial_node_audios
                        ]
                        if new_auds:
                            for cand in new_auds:
                                logger.info(
                                    f"🎵 Novo áudio detectado no Nó #{out_node}! Extraindo arquivo final..."
                                )
                                saved_name = save_audio_from_src(
                                    page,
                                    cand,
                                    destination_dir=target_dir,
                                    prefix=cfg["prefix"],
                                )
                                if saved_name:
                                    saved_path = target_dir / saved_name
                                    if (
                                        saved_path.exists()
                                        and saved_path.stat().st_size > 1000
                                    ):
                                        images_saved += 1
                                        batch_saved_files.append(saved_name)
                                        audio_saved = True
                                        logger.info(
                                            f"✅ [{pipeline_tag}] Áudio salvo com sucesso: {saved_name} ({saved_path.stat().st_size} bytes) em {target_dir.name}!"
                                        )
                                        cancel_runninghub_task(page)
                                        break
                                    else:
                                        logger.warning(
                                            "⚠️ Arquivo de áudio temporário ou incompleto detectado. Continuando monitoramento..."
                                        )
                        if audio_saved:
                            break
                        if elapsed_sec > max_wait_audio:
                            logger.warning(
                                f"⚠️ Limite máximo de espera por áudio ({pipeline_tag}) atingido ({max_wait_audio}s)."
                            )
                            break
                        time.sleep(2)
                total_duration = time.time() - batch_start_time
                avg_sec = total_duration / max(images_saved, 1)
                mins = int(total_duration // 60)
                secs = int(total_duration % 60)
                proj_40m = int(40 * 60 / max(avg_sec, 1))
                print("\n" + "=" * 65)
                print(
                    f"🏁 RELATÓRIO DE BENCHMARK — CONTA {account} ({cfg['role'].upper()}):"
                )
                print(f"  • Imagens Salvas:       {images_saved}/{expected_images}")
                print(f"  • Modo de Captura:      {save_mode.upper()}")
                print(
                    f"  • Tempo Total do Lote:  {mins}m {secs}s ({total_duration:.1f}s)"
                )
                print(f"  • Tempo Médio por Img:  {avg_sec:.1f}s/imagem")
                print(f"  • Projeção em 40 min:   ~{proj_40m} imagens por sessão")
                print(f"  • Pasta Destino:        {target_dir}")
                print("=" * 65 + "\n")
                benchmark_stats["batches_completed"] += 1
                benchmark_stats["total_images_saved"] += images_saved
                benchmark_stats["total_duration_sec"] += total_duration
                benchmark_stats["avg_sec_per_image"] = avg_sec
                benchmark_stats["saved_files"].extend(batch_saved_files)
                if images_saved >= expected_images:
                    cancel_runninghub_task(page)
                if images_saved == 0:
                    break
            return benchmark_stats
        finally:
            try:
                browser.close()
            except Exception as _rh_exc:  # noqa: BLE001
                logger.debug(f"RunningHub operation notice: {_rh_exc}")


def run_narration_bot(
    script: str,
    emotion: str | None = None,
    speed: float = 1.0,
    destination_dir: Path | None = None,
    timeout_sec: int = 300,
) -> dict[str, Any]:
    """Dispara a geração de áudio no CosyVoice via RunningHub (Conta 1) e retorna os metadados do áudio gerado."""
    return run_factory_bot(
        account=1,
        destination_dir=destination_dir or FINAL_AUDIO_DIR,
        custom_script_text=script,
        custom_emotion_text=emotion,
        custom_speed=speed,
    )


def run_minimax_music_bot(
    style: str | None = None,
    structure: str | None = None,
    duration_sec: float = 180.0,
    destination_dir: Path | None = None,
    timeout_sec: int = 300,
) -> dict[str, Any]:
    """Dispara a geração de trilha sonora no MiniMax Music 3 via RunningHub (Conta 1) e retorna metadados."""
    return run_factory_bot(
        account="minimax_music",
        destination_dir=destination_dir or FINAL_AUDIO_DIR,
        custom_music_style=style,
        custom_music_structure=structure,
        custom_music_duration=duration_sec,
    )


def run_minimax_h3_video_bot(
    prompt: str,
    reference_image_path: str | Path | None = None,
    duration_sec: float = 10.0,
    destination_dir: Path | None = None,
    timeout_sec: int = 1800,
) -> dict[str, Any]:
    """Dispara a geração de vídeo via MiniMax H3 Cinemático V2 Turbo no RunningHub (Conta 1) e salva no Nó #107 FeiHou sem marca d'água."""
    return run_factory_bot(
        account="minimax_h3",
        destination_dir=destination_dir or FINAL_VIDEOS_DIR,
        custom_prompt_text=prompt,
        input_image_path=reference_image_path,
        custom_video_duration=duration_sec,
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="DarkFactory RunningHub ComfyUI Automation Bot (Conta 1 Unificada)"
    )
    parser.add_argument(
        "--account",
        default="1",
        help="DarkFactory RunningHub Account (Padrão: 1 Unificada)",
    )
    parser.add_argument(
        "--node",
        type=int,
        default=None,
        help="Output Node ID (default: 121 for Conta 1, 55 for Conta 2, 346 for CosyVoice, 7 for Music, 107 for H3)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=210,
        help="Number of images per batch (default: 210)",
    )
    parser.add_argument(
        "--batches",
        type=int,
        default=1,
        help="Number of consecutive batches (default: 1)",
    )
    parser.add_argument(
        "--all-batches", action="store_true", help="Run until queue is exhausted"
    )
    parser.add_argument(
        "--script", type=str, default=None, help="Script text for CosyVoice narration"
    )
    parser.add_argument(
        "--emotion",
        type=str,
        default=None,
        help="Emotion and tone instruction for CosyVoice",
    )
    parser.add_argument(
        "--speed", type=float, default=1.0, help="Voice speed (default: 1.0)"
    )
    parser.add_argument(
        "--music-style",
        type=str,
        default=None,
        help="Style description for MiniMax Music 3",
    )
    parser.add_argument(
        "--music-structure",
        type=str,
        default=None,
        help="Structure/lyrics prompt for MiniMax Music 3",
    )
    parser.add_argument(
        "--music-duration",
        type=float,
        default=180.0,
        help="Music duration in seconds (default: 180.0)",
    )
    parser.add_argument(
        "--ref-image",
        type=str,
        default=None,
        help="Reference image path for MiniMax H3 / Video",
    )
    parser.add_argument(
        "--video-duration",
        type=float,
        default=10.0,
        help="Video duration in seconds for MiniMax H3",
    )
    args = parser.parse_args()
    run_factory_bot(
        account=args.account,
        output_node_id=args.node,
        batch_size=args.batch_size,
        max_batches=args.batches,
        all_batches=args.all_batches,
        input_image_path=args.ref_image,
        custom_script_text=args.script,
        custom_emotion_text=args.emotion,
        custom_speed=args.speed,
        custom_music_style=args.music_style,
        custom_music_structure=args.music_structure,
        custom_music_duration=args.music_duration,
        custom_video_duration=args.video_duration,
    )
