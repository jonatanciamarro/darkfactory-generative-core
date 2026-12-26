# ADR-025: Required checks na `main` + ratchet de CI que não se auto-pula

- **Status**: Aceito e aplicado (2026-12-26, IMP-0032)
- **Contexto**: PR #58 (IMP-0022/0023) — o auto-merge mergeou 7s após o CI iniciar
  (`mergedAt` 02:53:28Z; conclusão do run 51886694532 às 02:55:40Z), porque a `main`
  não tinha required status checks. Na mesma execução, os steps bloqueantes de
  ruff/mypy por diff foram **pulados**: a coleta usava
  `git fetch origin main --depth=1` + `git diff origin/main...HEAD`, que sem
  merge-base no clone shallow produz lista vazia (`count=0`), com `|| true`
  mascarando qualquer falha.

## Decisão

### 1. Branch protection clássica na `main` (via API, verificada por GET)
Aplicada com `gh api -X PUT .../branches/main/protection`:

```json
{
  "required_status_checks": {
    "strict": false,
    "contexts": ["Quality gates (diff ratchet)"]
  },
  "enforce_admins": false,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": true,
    "require_code_owner_reviews": false,
    "required_approving_review_count": 0
  },
  "restrictions": null,
  "required_conversation_resolution": false,
  "allow_force_pushes": false,
  "allow_deletions": false
}
```

- O merge (manual ou auto-merge) só ocorre com o check **concluído e verde** —
  foi exatamente o comportamento ausente no PR #58.
- `strict: false`: o check roda sobre o merge commit do PR
  (`pull_request` event), então exigir branch atualizada (`strict: true`)
  travaria o auto-merge a cada merge na `main` sem ganho proporcional.
- `enforce_admins: false`: escape de emergência do owner em repo solo;
  o fluxo normal continua barrado para pushes diretos e merges com CI vermelho/pendente.
- `required_approving_review_count: 0`: PR é obrigatório, mas o autor (solo dev)
  não precisa de aprovação de terceiros para mergear o próprio PR.
- **Settings do repo** (`PATCH /repos/...`): `allow_auto_merge: true` e
  `delete_branch_on_merge: true`. Descoberta no PR #59: sem `allow_auto_merge`,
  `gh pr merge --auto` retorna `enablePullRequestAutoMerge` e nem enfileira —
  ou seja, o merge do PR #58 não passou pelo auto-merge de verdade. A deleção
  automática da branch pós-merge evita branches órfãs (padrão já feito à mão).

### 2. Ratchet por diff robusto (`.github/workflows/ci.yml`)
- Diff calculado de **`$BASE_SHA` do evento**
  (`github.event.pull_request.base.sha || github.event.before`) até `HEAD`,
  sobre o histórico completo do `actions/checkout` com `fetch-depth: 0`.
- **Fail loud**: `git cat-file -e "$BASE_SHA^{commit}"` derruba o job se o base
  sumir — nunca mais diff vazio silencioso com `|| true`.
- Fallback para `HEAD~1` quando o base SHA vem ausente/zerado (push inaugural).

## Alternativas consideradas
- **Rulesets**: equivalentes; a proteção clássica é suficiente e mais simples de auditar via GET.
- **`strict: true`**: rejeitado — auto-merge travaria em branch desatualizada sem `update-branch` manual.
- **Manter o ratchet mas só advisory**: rejeitado — o baseline full-repo já é advisory; o ratchet é o gate bloqueante por diff (ADR-023).

## Consequências
- Renomear o job `Quality gates (diff ratchet)` quebra a proteção (o nome do
  check é contrato) — qualquer rename exige atualizar a protection na mesma mudança.
- `gh pr merge --auto` passa a enfileirar até o CI concluir verde; merges com CI
  pendente/vermelho são recusados pelo GitHub.
- Emergências continuam possíveis via bypass de admin (`enforce_admins: false`),
  deixando rastro no audit log.
