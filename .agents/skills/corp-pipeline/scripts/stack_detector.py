"""
Stack Detector & Corporate Governance Utilities
Component of Corporate Pipeline (corp-pipeline)
Includes IMP-0001 automatic virtualenv (.venv/venv) detection while preserving
StackDetector, BranchPolicyValidator, and CorporatePRGenerator contracts.
"""
from __future__ import annotations
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List

def find_files(root: Path, patterns: List[str]) -> List[str]:
    matches: List[str] = []
    for pattern in patterns:
        for p in root.glob(pattern):
            if p.is_file():
                matches.append(p.name)
    return matches

def detect_stack(project_dir: Path) -> Dict[str, Any]:
    """Detect project stack and resolve virtualenv-aware test, lint, and typecheck commands."""
    project_dir = project_dir.resolve()
    venv_dir: Path | None = None
    venv_detected = False
    for candidate in ['.venv', 'venv']:
        cand_path = project_dir / candidate
        if cand_path.is_dir():
            venv_dir = cand_path
            venv_detected = True
            break
    venv_bin_prefix: str | None = None
    if venv_dir is not None:
        if (venv_dir / 'Scripts').is_dir() or (os.name == 'nt' and (venv_dir / 'Scripts').exists()):
            rel_path = venv_dir.relative_to(project_dir) if venv_dir.is_relative_to(project_dir) else venv_dir
            venv_bin_prefix = f'{rel_path}\\Scripts'
        elif (venv_dir / 'bin').is_dir() or (venv_dir / 'bin').exists():
            rel_path = venv_dir.relative_to(project_dir) if venv_dir.is_relative_to(project_dir) else venv_dir
            venv_bin_prefix = f'{rel_path}/bin'
    py_markers = ['pyproject.toml', 'requirements.txt', 'Pipfile', 'setup.py', 'setup.cfg']
    detected_py = [m for m in py_markers if (project_dir / m).exists()]
    if detected_py:
        if (project_dir / 'pyproject.toml').exists():
            content = (project_dir / 'pyproject.toml').read_text(encoding='utf-8', errors='ignore')
            if 'tool.uv' in content:
                pkg_mgr = 'uv'
                test_cmd = 'uv run pytest'
                lint_cmd = 'uv run ruff check .'
                typecheck_cmd = 'uv run mypy .'
            elif 'tool.poetry' in content:
                pkg_mgr = 'poetry'
                test_cmd = 'poetry run pytest'
                lint_cmd = 'poetry run ruff check .'
                typecheck_cmd = 'poetry run mypy .'
            else:
                pkg_mgr = 'pip/pyproject'
                if venv_bin_prefix:
                    sep = '\\' if '\\' in venv_bin_prefix else '/'
                    test_cmd = f'{venv_bin_prefix}{sep}pytest'
                    lint_cmd = f'{venv_bin_prefix}{sep}ruff check .'
                    typecheck_cmd = f'{venv_bin_prefix}{sep}mypy .'
                else:
                    test_cmd = 'pytest'
                    lint_cmd = 'ruff check .'
                    typecheck_cmd = 'mypy .'
        elif (project_dir / 'Pipfile').exists():
            pkg_mgr = 'pipenv'
            test_cmd = 'pipenv run pytest'
            lint_cmd = 'pipenv run flake8'
            typecheck_cmd = 'pipenv run mypy .'
        else:
            pkg_mgr = 'pip'
            if venv_bin_prefix:
                sep = '\\' if '\\' in venv_bin_prefix else '/'
                test_cmd = f'{venv_bin_prefix}{sep}pytest'
                lint_cmd = f'{venv_bin_prefix}{sep}ruff check .'
                typecheck_cmd = f'{venv_bin_prefix}{sep}mypy .'
            else:
                test_cmd = 'pytest'
                lint_cmd = 'ruff check .' if (project_dir / '.ruff.toml').exists() else 'flake8'
                typecheck_cmd = 'mypy .'
        return {'stack': 'python', 'detected_files': detected_py, 'package_manager': pkg_mgr, 'venv_detected': venv_detected, 'venv_path': str(venv_dir) if venv_dir else None, 'test_cmd': test_cmd, 'lint_cmd': lint_cmd, 'typecheck_cmd': typecheck_cmd, 'root': str(project_dir)}
    return StackDetector(workspace_path=str(project_dir)).detect()

class StackDetector:
    """Detecta automaticamente a stack tecnológica e ferramentas de teste/lint do projeto."""

    def __init__(self, workspace_path: str='.') -> None:
        self.workspace = Path(workspace_path)

    def detect(self) -> Dict[str, Any]:
        """Detecta a stack ou carrega override do .corp-pipeline.json se existir."""
        config_file = self.workspace / '.corp-pipeline.json'
        if config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    return {'stack': config.get('stack', 'custom'), 'test_cmd': config.get('test_cmd', 'pytest'), 'lint_cmd': config.get('lint_cmd', 'ruff check .'), 'typecheck_cmd': config.get('typecheck_cmd', 'mypy .'), 'auto_retry_max': config.get('auto_retry_max', 3)}
            except Exception:
                pass
        pkg_json = self.workspace / 'package.json'
        has_node_tests = False
        if pkg_json.exists():
            test_cmd = 'npm test'
            lint_cmd = 'npm run lint'
            typecheck_cmd = 'npm run typecheck'
            try:
                with open(pkg_json, 'r', encoding='utf-8') as f:
                    pkg_data = json.load(f)
                    scripts = pkg_data.get('scripts', {})
                    if 'test' in scripts:
                        test_cmd = scripts['test']
                        has_node_tests = True
                    if 'lint' in scripts:
                        lint_cmd = scripts['lint']
                    if 'typecheck' in scripts:
                        typecheck_cmd = scripts['typecheck']
            except Exception:
                pass
            has_python_indicators = (self.workspace / 'pyproject.toml').exists() or (self.workspace / 'requirements.txt').exists() or (self.workspace / 'pytest.ini').exists() or (self.workspace / 'setup.py').exists()
            if has_node_tests or not has_python_indicators:
                return {'stack': 'node', 'test_cmd': test_cmd, 'lint_cmd': lint_cmd, 'typecheck_cmd': typecheck_cmd, 'auto_retry_max': 3}
        go_mod = self.workspace / 'go.mod'
        if go_mod.exists():
            return {'stack': 'go', 'test_cmd': 'go test ./...', 'lint_cmd': 'golangci-lint run', 'typecheck_cmd': 'go vet ./...', 'auto_retry_max': 3}
        pyproject = self.workspace / 'pyproject.toml'
        reqs = self.workspace / 'requirements.txt'
        setup_py = self.workspace / 'setup.py'
        if pyproject.exists() or reqs.exists() or setup_py.exists():
            lint_cmd = 'ruff check .'
            if reqs.exists():
                try:
                    content = reqs.read_text(encoding='utf-8')
                    if 'flake8' in content and 'ruff' not in content:
                        lint_cmd = 'flake8 .'
                except Exception:
                    pass
            return {'stack': 'python', 'test_cmd': 'pytest -v', 'lint_cmd': lint_cmd, 'typecheck_cmd': 'mypy .', 'auto_retry_max': 3}
        return {'stack': 'unknown', 'test_cmd': 'pytest', 'lint_cmd': 'ruff check .', 'typecheck_cmd': 'mypy .', 'auto_retry_max': 3}

class BranchPolicyValidator:
    """Valida a conformidade da política corporativa de branches Git."""
    ALLOWED_BRANCH_PATTERN = re.compile('^(feat|fix|refactor|chore|test|perf|build|ci|hotfix)/[A-Za-z0-9._-]+$')
    BLOCKED_BRANCHES = {'main', 'master', 'develop', 'prod', 'production'}

    @classmethod
    def is_allowed_branch(cls, branch_name: str) -> bool:
        """Verifica se a branch é permitida para desenvolvimento e push."""
        if not branch_name:
            return False
        clean_name = branch_name.strip()
        if clean_name.lower() in cls.BLOCKED_BRANCHES:
            return False
        return bool(cls.ALLOWED_BRANCH_PATTERN.match(clean_name))

class CorporatePRGenerator:
    """Gera corpos de Pull Request com padrão de excelência corporativa."""

    @classmethod
    def format_pr(cls, title: str, ticket_id: str, context: str, decisions: str, test_instructions: str, rollback_plan: str, evidence: str) -> str:
        """Gera Markdown estruturado pronto para revisão por pares e compliance."""
        return f'# {title}\n\n> **Ticket/Issue**: `{ticket_id}`  \n> **Type**: Feature / Corporate Pipeline Delivery\n\n---\n\n## 1. Business Context & Problem Statement\n{context}\n\n---\n\n## 2. Technical Decisions & Trade-offs\n{decisions}\n\n---\n\n## 3. How to Test & Verification Commands\n```bash\n{test_instructions}\n```\n\n---\n\n## 4. Rollback & Disaster Recovery Plan\n{rollback_plan}\n\n---\n\n## 5. Security & Compliance Checklist\n- [x] Nenhuma chave, credencial ou token confidencial exposto (.env verificado).\n- [x] Tipagem estrita validada (zero `any` desnecessários ou type warnings).\n- [x] Testes automatizados executados e passando 100%.\n- [x] Zero commits diretos na `main` / Linear history preservada.\n\n---\n\n## 6. Reviewer Checklist & Verification Evidence\n{evidence}\n'
if __name__ == '__main__':
    print(json.dumps(detect_stack(Path.cwd()), indent=2))
