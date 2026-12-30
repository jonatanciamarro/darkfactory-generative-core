"""
Grill-Me-v2 Core Analyzer & Socratic Engine
Grounds architectural context, formulates opinionated inquiry across the 4 quadrants,
and exports executable ADRs + TDD Seeds for Corporate Pipeline.
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass
class CodebaseContext:
    stack: str
    existing_patterns: list[str] = field(default_factory=list)
    identified_risks: list[str] = field(default_factory=list)
    suggested_dto_types: list[str] = field(default_factory=list)


@dataclass
class SocraticQuestion:
    quadrant: Literal[
        "contracts", "failure_modes", "security_compliance", "pragmatism_yagni"
    ]
    question: str
    opinionated_recommendation: str
    tradeoffs: dict[str, str]
    options: list[str]


@dataclass
class GrillSessionResult:
    feature_slug: str
    business_context: str
    decisions_matrix: dict[str, str]
    contracts_schema: dict[str, str]
    edge_cases: list[str]
    tdd_scenarios: list[str]
    adr_markdown: str


class ADRGenerator:
    """Gera Architectural Decision Records (ADRs) executáveis enriquecidos com cenários TDD."""

    @classmethod
    def create_adr(
        cls,
        title: str,
        feature_slug: str,
        context: str,
        decisions: dict[str, str],
        failure_modes: list[str],
        tdd_scenarios: list[str],
    ) -> str:
        decisions_formatted = "\n".join(f"- **{k}**: {v}" for k, v in decisions.items())
        failures_formatted = "\n".join(f"- ⚠️ {f}" for f in failure_modes)
        tdd_formatted = "\n".join(f"- [ ] `{scenario}`" for scenario in tdd_scenarios)

        return f"""# ADR: {title}

> **Status**: Accepted (Decidido via Grill-v2 Socrático)  
> **Feature Slug**: `{feature_slug}`  
> **Framework**: Corporate 5-Phase Engineering Pipeline

---

## 1. Context & Business Drivers
{context}

---

## 2. The Socratic Decisions Matrix
{decisions_formatted}

---

## 3. Failure Modes & Resilience Architecture
{failures_formatted}

---

## 4. Shift-Left TDD Seeds (Executable Specs)
{tdd_formatted}
"""


class GrillAnalyzer:
    """Motor de Deep Grounding e Questionamento Socrático Multidimensional."""

    def __init__(self, workspace_path: str = ".") -> None:
        self.workspace = Path(workspace_path)

    def analyze_codebase(self) -> CodebaseContext:
        """Inspeciona o repositório para capturar contexto arquitetural antes de questionar."""
        stack = "unknown"
        patterns: list[str] = []
        risks: list[str] = []
        suggested_dtos: list[str] = []

        # Detecção de Stack e Frameworks
        if (self.workspace / "pyproject.toml").exists() or (
            self.workspace / "requirements.txt"
        ).exists():
            stack = "python"
            patterns.append("python-poetry-or-pip")
        elif (self.workspace / "package.json").exists():
            stack = "node"
            patterns.append("node-npm-ecosystem")
        elif (self.workspace / "go.mod").exists():
            stack = "go"
            patterns.append("go-modules")

        # Varredura rasa de modelos e convenções
        for root, dirs, files in os.walk(self.workspace):
            # Ignora pastas de cache e ambiente virtual
            dirs[:] = [
                d
                for d in dirs
                if d
                not in {".git", ".pytest_cache", "venv", "node_modules", "__pycache__"}
            ]
            for f in files:
                lower_f = f.lower()
                if "model" in lower_f or "schema" in lower_f:
                    patterns.append(f"data-models-found:{f}")
                if "test" in lower_f:
                    patterns.append(f"test-suite-found:{f}")
                if f.endswith((".py", ".ts", ".go")):
                    suggested_dtos.append(Path(f).stem)

        return CodebaseContext(
            stack=stack,
            existing_patterns=patterns or ["standard-project-layout"],
            identified_risks=risks,
            suggested_dto_types=list(set(suggested_dtos))[:5],
        )

    def formulate_socratic_inquiry(self, demand: str) -> list[SocraticQuestion]:
        """Gera perguntas de alto impacto cobrindo os 4 quadrantes socráticos de Staff Engineer."""
        questions = [
            SocraticQuestion(
                quadrant="contracts",
                question=f"Como devemos modelar os contratos de dados e interfaces estritas para '{demand}'?",
                opinionated_recommendation="Contratos tipados com schemas imutáveis (dataclass/Pydantic) e validação em tempo de fronteira.",
                tradeoffs={
                    "Contratos Estritos (Recomendado)": "Prós: Zero type drifts, autocompletion e validação em tempo de compilação. Contras: Leve overhead de tipagem inicial.",
                    "Tipos Flexíveis/Dicionários": "Prós: Rápido de rascunhar. Contras: Erros silenciosos em runtime e quebras em produção.",
                },
                options=[
                    "(Recomendado) Schemas imutáveis tipados e DTOs explícitos",
                    "Dicionários soltos com acesso dinâmico por chaves",
                ],
            ),
            SocraticQuestion(
                quadrant="failure_modes",
                question="Quais são os principais modos de falha e como o sistema deve reagir a indisponibilidades parciais?",
                opinionated_recommendation="Estratégia de degradação graciosa com Circuit Breakers, timeouts agressivos e fallbacks assíncronos.",
                tradeoffs={
                    "Resiliência com Fallback (Recomendado)": "Prós: Sistema não trava o usuário final se um serviço externo cair. Contras: Necessita gerenciar estados intermediários.",
                    "Fail-Fast Imediato": "Prós: Implementação trivial. Contras: Falhas em cascata que derrubam o fluxo completo.",
                },
                options=[
                    "(Recomendado) Degradação graciosa com fallback e circuit breaker",
                    "Fail-fast com interrupção e log de exceção direta",
                ],
            ),
            SocraticQuestion(
                quadrant="security_compliance",
                question="Quais são os vetores de segurança, vazamento de credenciais e compliance regulatório aplicáveis?",
                opinionated_recommendation="Zero secrets em disco/repositório, injeção estrita via variáveis de ambiente e validação de tokens com expiração curta.",
                tradeoffs={
                    "Segurança Corporativa Estrita (Recomendado)": "Prós: Compliance total SOC2/ISO27001 e zero risco de vazamento de credenciais. Contras: Exige configuração prévia de env.",
                    "Configuração Simplificada": "Prós: Fácil de rodar local. Contras: Risco crítico de exposição acidental de credenciais.",
                },
                options=[
                    "(Recomendado) Injeção dinâmica de credenciais via ENV e sanitização prévia",
                    "Armazenamento local em arquivo de configuração sem sanitização",
                ],
            ),
            SocraticQuestion(
                quadrant="pragmatism_yagni",
                question="Qual é o trade-off de pragmatismo versus complexidade (YAGNI) para esta entrega?",
                opinionated_recommendation="Implementar a solução mínima arquiteturalmente elegante que atenda os requisitos sem introduzir microsserviços ou filas prematuras.",
                tradeoffs={
                    "Pragmatismo Cirúrgico (Recomendado)": "Prós: Entrega rápida, código testável e fácil manutenção. Contras: Pode exigir refatoração se o volume escalar 100x.",
                    "Arquitetura Hiper-Genérica": "Prós: Suporta teoricamente qualquer escala futura. Contras: Overengineering severo e lentidão de entrega.",
                },
                options=[
                    "(Recomendado) Implementação modular cirúrgica focada nos requisitos atuais",
                    "Arquitetura distribuída complexa antecipando escala massiva hipotética",
                ],
            ),
        ]

        return questions


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "feature"


def _default_decisions(questions: list[SocraticQuestion]) -> dict[str, str]:
    decisions: dict[str, str] = {}
    for q in questions:
        decisions[q.quadrant] = q.opinionated_recommendation
    return decisions


def _default_contracts(demand: str) -> dict[str, str]:
    return {
        "Demand": demand,
        "Scope": "Automacao deterministica do corp-pipeline (Fase 0 -> Gate 2) sem pular gates humanos.",
        "Invariants": "Fase 0 obrigatoria; Gates 1/2 exigem confirmacao humana; nenhum push direto na main.",
        "Acceptance": "Workflow/regras/hooks/scripts/CLIs atualizados; testes de contrato verdes; state.md atualizado no turnover.",
    }


def _default_edge_cases() -> list[str]:
    return [
        "Sysinit indisponivel ou DEGRADED: bloquear avanço e reportar diagnostico.",
        "Ambiente sem venv/.venv: fallback documentado para python do sistema apenas quando seguro.",
        "Mudanca de docs/hooks sem mudanca de runtime: ainda exige RED->GREEN nos testes de contrato.",
        "Tentativa de pular Gate 1/2: workflow deve parar e aguardar confirmacao explicita.",
    ]


def _default_tdd_scenarios(demand: str) -> list[str]:
    slug = _slugify(demand)[:40]
    return [
        f"test_contract_{slug}_workflow_mentions_phase_0_and_gates",
        "test_grill_v2_cli_generates_adr_markdown",
        "test_plan_v2_cli_generates_plan_markdown",
        "test_session_start_hook_enforces_sysinit_phase0",
    ]


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Grill-v2: gera ADR/contrato deterministico para o corp-pipeline."
    )
    parser.add_argument(
        "--demand", required=True, help="Demanda/ticket a ser analisado"
    )
    parser.add_argument(
        "--slug", default="", help="Slug do ADR/feature (default: derivado da demanda)"
    )
    parser.add_argument("--adr-number", default="000", help="Numero do ADR (ex: 032)")
    parser.add_argument("--workspace", default=".", help="Workspace para grounding")
    parser.add_argument(
        "--out",
        default="",
        help="Arquivo de saida (.md ou .json). Se omitido, imprime no stdout",
    )
    parser.add_argument(
        "--format", choices=["md", "json"], default="md", help="Formato de saida"
    )
    parser.add_argument(
        "--business-context", default="", help="Contexto de negocio (opcional)"
    )
    args = parser.parse_args(argv)

    demand = args.demand.strip()
    slug = _slugify(args.slug or demand)
    analyzer = GrillAnalyzer(workspace_path=args.workspace)
    codebase = analyzer.analyze_codebase()
    questions = analyzer.formulate_socratic_inquiry(demand)
    decisions = _default_decisions(questions)
    contracts = _default_contracts(demand)
    edge_cases = _default_edge_cases()
    tdd = _default_tdd_scenarios(demand)
    business_context = args.business_context.strip() or (
        f"Demanda: {demand}. Stack detectada: {codebase.stack}. "
        f"Padroes: {', '.join(codebase.existing_patterns[:5])}."
    )

    adr_md = ADRGenerator.create_adr(
        title=f"IMP-{args.adr_number} / {demand}"
        if str(args.adr_number).isdigit()
        else demand,
        feature_slug=slug,
        context=business_context,
        decisions={**decisions, **{f"contract:{k}": v for k, v in contracts.items()}},
        failure_modes=edge_cases,
        tdd_scenarios=tdd,
    )
    adr_md = adr_md.replace("ADR-XXX", f"ADR-{args.adr_number}", 1)

    payload = {
        "demand": demand,
        "slug": slug,
        "adr_number": args.adr_number,
        "business_context": business_context,
        "codebase": {
            "stack": codebase.stack,
            "existing_patterns": codebase.existing_patterns,
            "identified_risks": codebase.identified_risks,
        },
        "decisions": decisions,
        "contracts": contracts,
        "edge_cases": edge_cases,
        "tdd_scenarios": tdd,
        "questions": [q.__dict__ for q in questions],
        "adr_markdown": adr_md,
    }

    output = (
        json.dumps(payload, ensure_ascii=False, indent=2)
        if args.format == "json"
        else adr_md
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
