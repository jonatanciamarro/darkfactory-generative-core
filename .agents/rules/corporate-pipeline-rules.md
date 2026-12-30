# Corporate Engineering Pipeline Rules (`corp-pipeline`)

This rule governs software engineering standards, quality gates, and git workflow for corporate and enterprise development.

---

## 1. Mandatory 0–6 Development Lifecycle (with 1.5–1.7)

Every engineering request (feature, bugfix, refactoring) MUST follow this pipeline:

```text
[Demand/Ticket]
      │
      ▼
0. Context Init (/sysinit) ─────────────► [state.md + sysinit READY/REMEDIATED]
      │
      ▼
1. Alignment, Contracts & Scope ────────► [grill-v2 ADR + plan-v2 DAG + routing]
      │
      ├─ 1.5 Red Team / Dialectic
      ├─ 1.6 Transcendence / Hardening
      └─ 1.7 Re-verify + Chaos Matrix ──► [🔴 Gate 1: Human confirmation]
      │
      ▼
2. Shift-Left TDD ─────────────────────► [RED tests fail for expected reason]
      │
      ▼
3. Surgical Implementation ────────────► [Minimal GREEN, max 3 auto-debug attempts]
      │
      ▼
4. Pre-Flight Gate & Audit ────────────► [Ruff + Mypy + Secret Scan + Pytest (+audit/eval)]
      │
      ▼
5. Corporate Delivery ─────────────────► [🔴 Gate 2: Human confirmation] ──► [Feature branch + PR]
      │
      ▼
6. Continuous Improvement / Turnover ──► [state.md + backlog with consent]
```

---

## 2. Gate Specifications

### Gate 1 (Post-Scope & Pre-Implementation)
- **Trigger**: End of alignment/planning (ADR + plan + dialectic/Chaos as applicable).
- **Action**: Present ADR, plan/DAG, blast radius, risks, DTO/contracts, dialectic verdict and `gate-advise`/`staff-brief` summaries.
- **Constraint**: Do NOT create or modify production code before explicit human approval (`proceed`/`sim`).

### Gate 2 (Post-Audit & Pre-Commit/PR)
- **Trigger**: End of local pre-flight audit (all gates green).
- **Action**: Present diff, test/lint/type/secret evidence, residual risk/rollback, `gate-advise`/`staff-brief` summaries.
- **Constraint**: Do NOT push or open PR before explicit human approval.

---

## 3. Shift-Left TDD & Surgical Debugging

- **RED before GREEN**: Tests must be written from Phase 1 contracts and must fail for the expected reason before implementation.
- **Surgical Auto-Recovery (Max 3 Attempts)**: limited to the specific failing traceback.
  1. Attempt 1: logic/import fix.
  2. Attempt 2: type/contract/mock adjustment.
  3. Attempt 3: fine runtime adjustment.
- **Stop Condition**: If it still fails after 3 attempts, stop and report the exact diagnostic/log.

---

## 4. Git & Traceability Standards

- **No Direct Push to Main**: Never commit or push directly to `main`/`master`.
- **Branch Naming**: `feat/<ticket-id>-<short-slug>` or `fix/<ticket-id>-<short-slug>`.
- **Conventional Commits**: `feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:` (include ticket when available).
- **Phase 0 first**: run `corporate-engineer sysinit --format markdown` before planning/implementation.
- **State turnover**: update `state.md` before ending the session.