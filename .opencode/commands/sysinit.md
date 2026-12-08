---
description: Universal Corp-Pipeline wake-up (/sysinit) — Git/state.md, EnvironmentDoctor, ONNX NLI, MCP handshake, fast gate.
---

# /sysinit

Execute o protocolo canônico em `.agents/workflows/sysinit.md`:

1. Leia `state.md` para recuperar contexto, saúde dos testes e backlog.
2. Rode a sonda real (Windows):

   ```powershell
   venv\Scripts\corporate-engineer.exe sysinit --format markdown
   ```

   Fallback: `.venv\Scripts\python.exe -m corporate_engineer.cli sysinit --format markdown`.

3. Compare `mcp_tools_count` com as ferramentas MCP visíveis na sessão; se divergirem, avise `MCP_CACHE_STALE`.
4. Reporte o resultado **honesto** (`READY` | `REMEDIATED` | `DEGRADED`): branch vs `state.md`, doctor, System-One ONNX, handshake MCP, fast gate e próximo passo.
