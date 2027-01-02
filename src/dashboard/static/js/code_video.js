/* Code Video Generator tab (IMP-0037) — vanilla JS, sem dependências. */
(function () {
  "use strict";

  const API = "/api/v1/code-video";
  let scripts = [];
  let pollTimer = null;

  function $(id) {
    return document.getElementById(id);
  }

  function setStatus(message, kind) {
    const el = $("cv-status");
    if (!el) return;
    el.textContent = message || "";
    el.dataset.kind = kind || "info";
  }

  async function loadScripts() {
    const select = $("cv-script");
    if (!select) return;
    try {
      const res = await fetch(`${API}/scripts`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      scripts = data.scripts || [];
      select.innerHTML = '<option value="">Selecione um roteiro…</option>';
      scripts.forEach((item) => {
        const opt = document.createElement("option");
        opt.value = item.filename;
        opt.textContent = `${item.filename} — ${item.scene_count} cenas`;
        select.appendChild(opt);
      });
    } catch (err) {
      select.innerHTML = '<option value="">Falha ao listar roteiros</option>';
      setStatus(`Erro ao listar roteiros: ${err.message}`, "error");
    }
  }

  function fillScenes() {
    const scriptSelect = $("cv-script");
    const sceneSelect = $("cv-scene");
    if (!scriptSelect || !sceneSelect) return;
    const item = scripts.find((s) => s.filename === scriptSelect.value);
    sceneSelect.innerHTML = "";
    if (!item) {
      sceneSelect.disabled = true;
      sceneSelect.innerHTML = '<option value="">Selecione um roteiro</option>';
      return;
    }
    sceneSelect.disabled = false;
    (item.scenes || []).forEach((scene) => {
      const opt = document.createElement("option");
      opt.value = String(scene.scene_id);
      const label = scene.title ? `${scene.scene_id}. ${scene.title}` : `Cena ${scene.scene_id}`;
      const dur = scene.duration_sec ? ` (${Math.round(scene.duration_sec)}s)` : "";
      opt.textContent = `${label}${dur}`;
      sceneSelect.appendChild(opt);
    });
  }

  function buildPayload() {
    const prompt = $("cv-prompt").value.trim();
    const narration = $("cv-narration").value.trim();
    const payload = {
      profile: $("cv-profile").value,
      aspect: $("cv-aspect").value,
      voice: $("cv-voice").value.trim() || "pf_dora",
      audio_enabled: $("cv-audio").checked,
      prompt: prompt,
      narration: narration,
    };
    const filename = $("cv-script").value;
    const sceneId = $("cv-scene").value;
    if (!prompt && filename && sceneId) {
      payload.script_filename = filename;
      payload.scene_id = Number(sceneId);
    }
    return payload;
  }

  function validate(payload) {
    if (payload.prompt) return true;
    if (payload.script_filename && payload.scene_id) return true;
    setStatus("Selecione roteiro+cena ou escreva um prompt visual.", "error");
    return false;
  }

  function renderResult(job) {
    const result = job.result || {};
    const panel = $("cv-result-panel");
    const player = $("cv-player");
    const download = $("cv-download");
    const meta = $("cv-meta");
    panel.style.display = "block";
    if (result.artifact_url) {
      player.src = result.artifact_url;
      download.href = result.artifact_url;
    }
    const lines = [
      `status: ${job.status}`,
      `cena: ${result.scene_id ?? "-"} · tentativas LLM: ${result.llm_attempts ?? "-"}`,
      `duração: ${result.render ? result.render.duration_sec + "s" : "-"} · frames: ${
        result.render ? result.render.frame_count : "-"
      }`,
      result.video_path ? `arquivo: ${result.video_path}` : "",
      (result.warnings || []).length ? `avisos: ${result.warnings.join(" | ")}` : "",
      job.error ? `erro: ${job.error}` : "",
    ].filter(Boolean);
    meta.textContent = lines.join("\n");
  }

  async function pollJob(jobId) {
    const started = Date.now();
    const MAX_MS = 20 * 60 * 1000;
    if (pollTimer) clearTimeout(pollTimer);

    const tick = async () => {
      try {
        const res = await fetch(`${API}/jobs/${jobId}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const job = await res.json();
        if (job.status === "success") {
          setStatus("Cena gerada com sucesso.", "success");
          $("cv-generate").disabled = false;
          renderResult(job);
          return;
        }
        if (job.status === "error") {
          setStatus(`Falha: ${job.error || "erro desconhecido"}`, "error");
          $("cv-generate").disabled = false;
          renderResult(job);
          return;
        }
        const elapsed = Math.round((Date.now() - started) / 1000);
        setStatus(`Gerando cena por código… job ${jobId} · ${elapsed}s (LLM + render + áudio)`);
        if (Date.now() - started > MAX_MS) {
          setStatus("Tempo limite de acompanhamento atingido; o job pode continuar no servidor.", "error");
          $("cv-generate").disabled = false;
          return;
        }
        pollTimer = setTimeout(tick, 2000);
      } catch (err) {
        setStatus(`Erro de status: ${err.message}`, "error");
        pollTimer = setTimeout(tick, 4000);
      }
    };
    tick();
  }

  async function generate() {
    const payload = buildPayload();
    if (!validate(payload)) return;
    const button = $("cv-generate");
    button.disabled = true;
    setStatus("Enviando pedido…");
    try {
      const res = await fetch(`${API}/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      setStatus(`Job ${data.job_id} enfileirado…`);
      pollJob(data.job_id);
    } catch (err) {
      setStatus(`Erro ao gerar: ${err.message}`, "error");
      button.disabled = false;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const scriptSelect = $("cv-script");
    if (!scriptSelect) return; // aba ausente
    scriptSelect.addEventListener("change", fillScenes);
    $("cv-generate").addEventListener("click", generate);
    loadScripts();
  });
})();
