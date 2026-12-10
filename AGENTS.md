# Project working agreement

- Develop for practical, stable use on real multilingual pages. Preserve the conservative default DOM behavior and privacy guarantees unless the product decision is explicit.
- Inspect Git status, worktrees and `PROJECT_STATUS.md` before making changes. Preserve other agents' uncommitted work and ignored evidence; coordinate before changing a shared worktree.
- Work in meaningful batches, use isolated browser profiles, and run risk-appropriate automated checks. Report failures, blocked cases and limitations distinctly from passes.
- Keep this repository and `PROJECT_STATUS.md` useful for handoff between agents. Commit and push development work when appropriate; do not force-push or discard others' work.
- Before a release, inspect the package, version, privacy and permissions, and complete the relevant release checks. Do not publish to a browser store without separate user authorization.
- `dist/` and `evidence/` are local generated data. Source ZIPs contain tracked or staged files using working-tree contents; review them before distribution.
