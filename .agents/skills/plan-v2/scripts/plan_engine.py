"""
Plan-v2 Engine (Corporate Autonomous Planner)
Computes blast-radius, topological execution DAG, expand/contract strategies,
and produces executable TDD-seeded markdown plans for enterprise environments.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class BlastRadiusReport:
    target_files: list[str]
    impacted_dependents: list[str] = field(default_factory=list)
    risk_score: int = 1
    complexity_tier: str = "Small"


@dataclass
class DAGTask:
    id: str
    title: str
    dependencies: list[str] = field(default_factory=list)
    affected_components: list[str] = field(default_factory=list)
    validation_cmd: str = "pytest"
    rollback_action: str = "git checkout HEAD -- ."


@dataclass
class ExecutionPlanDAG:
    feature_slug: str
    summary: str
    blast_radius: BlastRadiusReport
    tasks: list[DAGTask]
    tdd_contract_seeds: list[str] = field(default_factory=list)
    expand_contract_strategy: str | None = None
    plan_markdown: str = ""


class PlanV2Engine:
    """Motor de Planejamento Avançado com Análise de Impacto e Grafo DAG."""

    def __init__(self, workspace_path: str = ".") -> None:
        self.workspace = Path(workspace_path)

    def analyze_blast_radius(self, target_files: list[str]) -> BlastRadiusReport:
        """Mapeia os arquivos consumidores e calcula o score de impacto no workspace."""
        impacted: set[str] = set()

        for target in target_files:
            stem = Path(target).stem
            # Procura referências no workspace
            for root, dirs, files in os.walk(self.workspace):
                dirs[:] = [
                    d
                    for d in dirs
                    if d
                    not in {
                        ".git",
                        ".pytest_cache",
                        "venv",
                        "node_modules",
                        "__pycache__",
                    }
                ]
                for file_name in files:
                    full_path = Path(root) / file_name
                    # Não analisa o próprio arquivo alvo
                    try:
                        rel_path = str(full_path.relative_to(self.workspace)).replace(
                            "\\", "/"
                        )
                    except ValueError:
                        rel_path = str(full_path).replace("\\", "/")

                    if rel_path in target_files or full_path.suffix not in {
                        ".py",
                        ".ts",
                        ".js",
                        ".go",
                        ".json",
                    }:
                        continue

                    try:
                        content = full_path.read_text(encoding="utf-8", errors="ignore")
                    except OSError:
                        continue
                    if stem in content:
                        impacted.add(rel_path)

        impacted_list = sorted(impacted)
        raw_score = max(1, len(impacted_list) * 2 + len(target_files))
        risk_score = min(10, raw_score)

        if risk_score <= 2:
            tier = "Small"
        elif risk_score <= 5:
            tier = "Medium"
        elif risk_score <= 8:
            tier = "High"
        else:
            tier = "Critical-Systemic"

        return BlastRadiusReport(
            target_files=target_files,
            impacted_dependents=impacted_list,
            risk_score=risk_score,
            complexity_tier=tier,
        )

    def topological_sort_tasks(self, tasks: list[DAGTask]) -> list[DAGTask]:
        """Ordena as tarefas do plano topologicamente de acordo com suas dependências."""
        task_map = {t.id: t for t in tasks}
        in_degree = {t.id: 0 for t in tasks}
        adj: dict[str, list[str]] = {t.id: [] for t in tasks}

        for t in tasks:
            for dep in t.dependencies:
                if dep in adj:
                    adj[dep].append(t.id)
                    in_degree[t.id] += 1

        queue = [t_id for t_id, deg in in_degree.items() if deg == 0]
        ordered = []

        while queue:
            curr = queue.pop(0)
            ordered.append(task_map[curr])
            for neighbor in adj.get(curr, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(ordered) != len(tasks):
            # Fallback seguro caso haja dependência circular
            return tasks

        return ordered

    def generate_plan_markdown(self, plan: ExecutionPlanDAG) -> str:
        """Gera o documento do plano estruturado nos 5 pilares de engenharia corporativa."""
        target_files_str = "\n".join(f"- `{f}`" for f in plan.blast_radius.target_files)
        impacted_str = (
            "\n".join(f"- ⚠️ `{f}`" for f in plan.blast_radius.impacted_dependents)
            or "- Nenhum consumidor externo detectado (módulo isolado)."
        )

        tasks_formatted = []
        for i, t in enumerate(plan.tasks, 1):
            deps = (
                ", ".join(f"`{d}`" for d in t.dependencies)
                if t.dependencies
                else "Nenhuma (Execução Imediata)"
            )
            tasks_formatted.append(f"""### Tarefa {i}: {t.title} (`{t.id}`)
- **Componentes**: {", ".join(f"`{c}`" for c in t.affected_components)}
- **Dependências Pré-Requisito**: {deps}
- **Validação Automatizada**: `{t.validation_cmd}`
- **Ação de Rollback**: `{t.rollback_action}`
""")

        tasks_str = "\n".join(tasks_formatted)
        tdd_str = "\n".join(f"- [ ] `{seed}`" for seed in plan.tdd_contract_seeds)
        expand_contract_str = (
            plan.expand_contract_strategy
            or "N/A (Alteração sem quebra de compatibilidade em banco/API)."
        )

        return f"""# Corporate Implementation Plan (DAG): {plan.feature_slug}

> **Complexity Tier**: `{plan.blast_radius.complexity_tier}` (Risk Score: {plan.blast_radius.risk_score}/10)  
> **Framework**: Corporate 5-Phase Engineering Pipeline  
> **Status**: Pronto para Fase 2 (Shift-Left TDD)

---

## 1. Blast Radius & System Impact Analysis
**Arquivos Alvo**:
{target_files_str}

**Consumidores Impactados (Blast Radius)**:
{impacted_str}

---

## 2. Dependency Graph & Execution DAG
{tasks_str}

---

## 3. Zero-Downtime & Expand/Contract Strategy
{expand_contract_str}

---

## 4. Shift-Left TDD Contracts Matrix
{tdd_str}

---

## 5. Rollback & Disaster Recovery Procedures
Para cada tarefa com falha irremediável:
- Reverta o componente afetado usando a respectiva ação de rollback definida acima.
- Nenhuma alteração incompleta deve permanecer em estado bloqueante no working tree.
"""


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _default_tasks(slug: str, target_files: list[str]) -> list[DAGTask]:
    targets = target_files or [".agents/workflows/corp-pipeline.md"]
    return [
        DAGTask(
            id="T1",
            title="Fase 0/1 - Atualizar contratos e automacao de workflow",
            dependencies=[],
            affected_components=targets,
            validation_cmd="venv\\Scripts\\python.exe -m pytest tests/test_corp_pipeline_automation_contract.py -q",
            rollback_action="git restore --source=HEAD -- .agents/workflows/corp-pipeline.md .agents/rules/corporate-pipeline-rules.md .agents/orchestration/hooks/session_start.py",
        ),
        DAGTask(
            id="T2",
            title="Fase 2 - Shift-Left TDD (RED->GREEN) para CLIs grill-v2/plan-v2",
            dependencies=["T1"],
            affected_components=[
                ".agents/skills/grill-v2/scripts/grill_analyzer.py",
                ".agents/skills/plan-v2/scripts/plan_engine.py",
                "tests/test_corp_pipeline_automation_contract.py",
            ],
            validation_cmd="venv\\Scripts\\python.exe -m pytest tests/test_grill_v2.py tests/test_plan_v2.py tests/test_corp_pipeline_automation_contract.py -q",
            rollback_action="git restore --source=HEAD -- .agents/skills/grill-v2/scripts/grill_analyzer.py .agents/skills/plan-v2/scripts/plan_engine.py",
        ),
        DAGTask(
            id="T3",
            title="Fase 4/5 - Pre-flight, state.md e PR",
            dependencies=["T2"],
            affected_components=["state.md", "docs/adr", "docs/plans"],
            validation_cmd="venv\\Scripts\\python.exe -m pytest -q",
            rollback_action="git restore --source=HEAD -- state.md docs/adr docs/plans",
        ),
    ]


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="Plan-v2: gera plano DAG deterministico para o corp-pipeline."
    )
    parser.add_argument("--slug", required=True, help="Slug da feature/ticket")
    parser.add_argument(
        "--target-files", default="", help="Arquivos alvo separados por virgula"
    )
    parser.add_argument("--workspace", default=".", help="Workspace para blast radius")
    parser.add_argument(
        "--out",
        default="",
        help="Arquivo de saida (.md ou .json). Se omitido, imprime no stdout",
    )
    parser.add_argument(
        "--format", choices=["md", "json"], default="md", help="Formato de saida"
    )
    parser.add_argument("--summary", default="", help="Resumo do plano")
    args = parser.parse_args(argv)

    slug = args.slug.strip()
    target_files = _split_csv(args.target_files) or [
        ".agents/workflows/corp-pipeline.md"
    ]
    engine = PlanV2Engine(workspace_path=args.workspace)
    blast = engine.analyze_blast_radius(target_files)
    tasks = engine.topological_sort_tasks(_default_tasks(slug, target_files))
    tdd_seeds = [
        "tests/test_corp_pipeline_automation_contract.py::test_corp_pipeline_workflow_is_full_phase_and_automated",
        "tests/test_corp_pipeline_automation_contract.py::test_session_start_hook_enforces_sysinit_phase0",
        "tests/test_corp_pipeline_automation_contract.py::test_grill_v2_cli_generates_adr_markdown",
        "tests/test_corp_pipeline_automation_contract.py::test_plan_v2_cli_generates_plan_markdown",
    ]
    plan = ExecutionPlanDAG(
        feature_slug=slug,
        summary=args.summary.strip() or f"Plano deterministico para {slug}.",
        blast_radius=blast,
        tasks=tasks,
        tdd_contract_seeds=tdd_seeds,
        expand_contract_strategy="N/A (mudanca de automacao/docs/scripts; sem migracao de banco).",
    )
    plan.plan_markdown = engine.generate_plan_markdown(plan)

    payload = {
        "feature_slug": plan.feature_slug,
        "summary": plan.summary,
        "blast_radius": {
            "target_files": plan.blast_radius.target_files,
            "impacted_dependents": plan.blast_radius.impacted_dependents,
            "risk_score": plan.blast_radius.risk_score,
            "complexity_tier": plan.blast_radius.complexity_tier,
        },
        "tasks": [t.__dict__ for t in plan.tasks],
        "tdd_contract_seeds": plan.tdd_contract_seeds,
        "plan_markdown": plan.plan_markdown,
    }
    output = (
        json.dumps(payload, ensure_ascii=False, indent=2)
        if args.format == "json"
        else plan.plan_markdown
    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(str(out_path))
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
