# Registro de Ferramentas e CLI (`tool-registry.md`)

> **Catálogo de Ferramentas Nativas, CLI e Automações**  
> *Mapeamento detalhado das ferramentas disponíveis no ecossistema Antigravity e na CLI `corporate-engineer` instalada no `venv` do DarkFactory.*

---

## 1. Ferramentas Nativas da Plataforma Antigravity

| Ferramenta | Categoria | Finalidade | Cuidados / Diretrizes |
|---|---|---|---|
| `read_file` | Sistema de Arquivos | Leitura de arquivos (código, markdown, logs, imagens, pdfs). | Respeita limite de 800 linhas / 46KB por leitura; use `ByteOffset`/`StartLine`. |
| `write_file` | Sistema de Arquivos | Criação ou sobrescrita atômica de arquivos no workspace ou artefatos. | Obrigatório `ArtifactMetadata` apenas ao gerar artefatos em `<appDataDir>\brain`. |
| `edit_file` | Sistema de Arquivos | Edição cirúrgica pontual de blocos de texto por substituição exata. | O alvo (`Target`) deve ser idêntico (incluindo espaços e quebras de linha). |
| `run_command` | Shell Execution | Execução de comandos PowerShell no ambiente Windows do workspace. | Comandos que excedem `WaitMsBeforeAsync` viram tarefas em background. |
| `invoke_subagent` | Multi-Agente | Inicialização de subagentes especialistas com prompts e papéis isolados. | Sistema notifica reativamente no retorno — sem necessidade de polling. |
| `define_subagent` | Multi-Agente | Criação dinâmica de novos tipos de subagentes para o escopo da sessão. | Use quando uma especialização nova for requerida para múltiplas tarefas. |
| `manage_subagents`| Multi-Agente | Listagem e finalização (`kill`) de subagentes da sessão. | Usar com parcimônia para desalocar recursos. |
| `send_message` | Multi-Agente | Canal de comunicação estruturado entre agentes (NUNCA com o usuário). | O usuário recebe output textual padrão, não `send_message`. |
| `run_workflow` | Orquestração | Execução de scripts Python de automação e fanning out de agentes. | Use para pipelines complexos baseados em código. |
| `schedule` | Automação | Agendamento de timers pontuais ou rotinas cron em background. | Notificação reativa por prompt quando o timer dispara. |
| `manage_task` | Tarefas em Fundo | Monitoramento, inspeção de logs e envio de input para tarefas ativas. | Usar TaskId retornado pelo sistema. |
| `ask_question` | Interação Humana | Apresentação de menus de múltipla escolha interativos para o usuário. | Ideal para alinhamento de requisitos e escolhas do `/grill-v2`. |
| `search_marketplace`| Extensibilidade | Busca de novos plugins e skills no catálogo oficial da plataforma. | Sugira através de `<plugin-card catalog-id="...">`. |
| `search_web` | Inteligência | Pesquisa na web para obtenção de documentações e dados externos. | Usar para referências públicas e bibliotecas de terceiros. |
| `list_plugin_accounts`| Autenticação | Lista status de login e contas conectadas para plugins instalados. | Verificação prévia antes de chamar CLIs de plugins integrados. |
| `swarm` | Colaboração | Orquestração de múltiplos agentes em quadro de mensagens compartilhado. | Adequado para tarefas com múltiplos ângulos de revisão concorrente. |

---

## 2. Ferramentas da CLI `corporate-engineer` (no `venv` do DarkFactory)

```powershell
# Execução recomendada via ambiente virtual do DarkFactory (venv)
venv\Scripts\python.exe -m corporate_engineer.cli <subcomando>
# Ou diretamente:
venv\Scripts\corporate-engineer.exe <subcomando>
```

| Subcomando | Opções Principais | Finalidade |
|---|---|---|
| `sysinit` | `--no-fix`, `--no-cache`, `--skip-mcp-probe`, `--timeout`, `--strict`, `--format [text\|json\|markdown]` | Wake-up universal multi-harness (`/sysinit`) com sondas de Git/`state.md`, `EnvironmentDoctor`, ONNX NLI, handshake MCP e fast gate. |
| `doctor` | `--fix`, `--no-cache`, `--format [text\|json\|markdown]` | Diagnóstico fechado `Probe -> Remediate (SAFE_LOCAL) -> Re-Verify` do ambiente local. |
| `audit` | `--strict`, `--wiring`, `--test-marker`, `--format [text\|json]` | Auditoria Pre-Flight (Pytest, Secret Scanner, Ruff/Wiring quando aplicável). |
| `eval` | `<target_path>`, `--format [text\|json]` | Scorecard semântico em 5 eixos corporativos (0 a 100). |
| `fix` | `--auto`, `--path <dir>` | Auto-remediação AST determinística e segura. |
| `index` | `<path>`, `--output <file>`, `--format [text\|json]` | Indexação AST extraindo classes, herança e grafos de chamada. |
| `blast-radius` | `--target <file>` | Grafo de impacto reverso e testes dependentes. |
| `test-surgical` | `--base <branch>` | Execução cirúrgica apenas dos testes afetados pelo `git diff`. |
| `dialectic` | `--task <desc>`, `--evidence-from-git` | Loop adversarial Red Team (5 eixos) + Transcendência + Chaos Matrix. |
| `gate-advise` | `--phase [gate1\|gate2]` | Parecer consultivo `o-que-voce-faria` nos Gates 1 e 2 (`CONFIRM` / `DENY` / `REPROMPT`). |
| `staff-brief` | `<topic>`, `--risk-level`, `--quiz-answer`, `--format` | Dossiê adaptativo Senior/Staff (analogia, macetes, STAR + avaliação de quiz). |
| `dag` | `--show-phases`, `--checkpoints`, `--format [text\|json]` | Inspeção da máquina de estados (FSM) do DAG e checkpoints. |
| `mcp` | `serve\|ping\|list-tools\|call\|hub-list` | Servidor stdio JSON-RPC 2.0 (`.agents/plugins/corporate-engineer/`) e cliente MCP. |
| `lora` | `generate\|validate\|export` | Geração sintética, validação AST e exportação Vertex AI SFT (ADR-020). |
| `anticipate` | `<prompt>` | Motor tático de antecipação 2 passos à frente e blast radius (IMP-0025). |
| `pr-link` | `--base <branch>` | Geração de URL 1-clique para abertura de PR no GitHub pós-push. |

---

## 3. Scripts Utilitários Corporativos (`.agents/skills/corp-pipeline/scripts/`)

| Script | Execução Recomendada | Finalidade |
|---|---|---|
| `secret_scanner.py` | `venv\Scripts\python.exe .agents/skills/corp-pipeline/scripts/secret_scanner.py .` | Scanner corporativo de 10 assinaturas de alta confiança (`CanonicalSecretScanner`). Retorna 0 se limpo, 1 se vazado. |
| `stack_detector.py` | `venv\Scripts\python.exe .agents/skills/corp-pipeline/scripts/stack_detector.py .` | Detector de stack (`detect_stack` / `StackDetector`), `BranchPolicyValidator` e `CorporatePRGenerator`. |
| `pr_automator.py` | `venv\Scripts\python.exe .agents/skills/corp-pipeline/scripts/pr_automator.py --ticket-id ... --slug ... --title ... --body-file ...` | Criação de branch de feature (`feat/`), commit semântico, push remoto e abertura de PR via GitHub CLI. |

## 4. Ferramentas da Superfície Agent-Native (IMP-0036 / ADR-028)

| Ferramenta | Domínio | Lado-Efeito | Finalidade |
|---|---|---|---|
| `system_doctor` | `system` | `read_only` | Diagnóstico read-only do ambiente DarkFactory (Python, venv, FFmpeg, branches). |
| `pipeline_steps` | `pipeline` | `read_only` | Catálogo canônico de 17 steps e 9 phases do `run_pilot_pipeline.py`. |
| `pipeline_run` | `pipeline` | `external_action` | Execução de step/phase via `run_pilot_pipeline.py` (requer `--allow-mutations` ou `--dry-run`). |
| `qa_editorial` | `editorial` | `read_only` | Gate editorial determinístico sobre shotlist/timeline (mojibake, timeline sound-first). |
