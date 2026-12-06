## Summary

<!-- The smallest diagram, tree, diff sketch, or paragraph that makes the change clear. -->

```text
before -> after
```

## Evidence

- **Before:** <!-- failing test, gate value, or missing behaviour -->
- **After:** <!-- exact command and result; link the CI run when available -->

## Merge Danger

**Door:** <!-- one-way or two-way -->

**Blast Radius:** <!-- one word: local, schema, pipeline, release, repository -->

<!-- What breaks if this is wrong? Is rollback a revert, a new pack, or a migration? -->

## Checklist

- [ ] The change is scoped to the issue or request.
- [ ] GPU-free tests cover the changed behaviour; no gate was weakened or skipped.
- [ ] `ruff check .`, `ruff format --check .`, and `mypy` pass.
- [ ] Live GPU evidence is attached if a recipe, model requirement, or ComfyUI contract changed.
- [ ] Model changes include a register row and a verification plan.
- [ ] Docs/site are updated, and generated docs were regenerated rather than hand-edited.
- [ ] No secrets, model weights, training data, absolute paths, or private prompts are included.

## Related

<!-- Closes #... / Part of #... -->
