# Registro de Integrações e MCPs (`integration-registry.md`)

> **Catálogo de Clientes MCP, Plugin Workspace e Integrações Externas**  
> *Mapeamento de protocolos de integração, transportes, autenticação e fronteiras de permissão no DarkFactory.*

---

## 1. Plugin Workspace MCP (`corporate-engineer`)

- **Localização**: `.agents/plugins/corporate-engineer/` (`plugin.json`, `mcp_config.json`, `launch_mcp.mjs`, `launch_mcp.py`, `assets/logo.svg`).
- **Launcher Resiliente**: `launch_mcp.mjs` e `launch_mcp.py` resolvem automaticamente o interpretador `venv\Scripts\python.exe` (e `.venv`) do DarkFactory antes de qualquer fallback para Python do sistema.
- **Servidor**: `corporate_engineer.cli mcp serve --workspace ../../..` (JSON-RPC 2.0 sobre `stdio`, `allow_mutations=False` por padrão).
- **Ferramentas Principais**: `sysinit_probe`, `env_doctor`, `frontier_advise`, `staff_brief`, `dialectic`, `blast_radius`, `eval_scorecard`, `audit_wiring`, `secret_scan`, `surgical_tests_plan`, `ast_symbols`, `pipeline_checkpoint`, `swarm_consensus`, `quality_gate`, `skill_route`, `eval_holdout`.

---

## 2. Conectores e Clientes MCP Programáticos (`corporate_engineer.mcp`)

| Conector / Transporte | Classe de Implementação | Protocolo Suportado | Status Operacional | Recursos & Segurança |
|---|---|---|---|---|
| **MCP Stdio Local** | `StdioMCPClient` | JSON-RPC 2.0 via `stdin`/`stdout` de subprocessos | `AVAILABLE` | Isolamento em processo filho (`shell=False`); timeout configurável; extração tipada de schemas. |
| **MCP SSE Remoto** | `RemoteMCPSSEClient` | HTTP / JSON-RPC 2.0 com Bearer auth & `CircuitBreaker` | `AVAILABLE` | Injeção de Bearer Tokens e headers corporativos; circuit breaker integrado. |

### Validação de Conectividade MCP via CLI:
```powershell
venv\Scripts\python.exe -m corporate_engineer.cli mcp ping --transport stdio --command "python -m dummy_server"
venv\Scripts\python.exe -m corporate_engineer.cli mcp list-tools --transport stdio
```

---

## 3. Plugins e Integrações Externas do DarkFactory

1. **Google Flow / RunningHub / Flow Music**: Gerenciados via `src/auth_gate.py` e `src/mcp/google_flow_server.py`.
2. **Git & GitHub CLI**:
   - **Repositório Remoto**: `origin` (`https://github.com/jonatanciamarro/darkfactory-generative-core.git`).
   - **Automação de PR**: `.agents/skills/corp-pipeline/scripts/pr_automator.py` e `venv\Scripts\corporate-engineer.exe pr-link`.
   - **Regra de Proteção**: Proibido commit ou push direto na branch `main`/`master` (protegido por `.git/hooks/pre-commit`, `.git/hooks/pre-push` e `.agents/scripts/stop_gate.py`).
