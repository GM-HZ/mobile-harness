# Patch convergence

Use the [framework](framework.md) to choose between an upstream extension,
a [package patch](../../patches/AGENTS.md) and a [Host hook](../../packages/dsh-host/AGENTS.md).
Every runtime rewrite also needs a [seam contract](seams/README.md).

Migrate P1 anchors first (highest download and upstream upgrade risk), then
P2 compatibility modules, then platform bindings. Track each decision and
target in [the ranked inventory](../../adaptation/convergence.json).

## Migration checklist

- [ ] verify the extension seam or rehearse the package patch against the pinned tarball with `python3 scripts/adaptation/patch_rehearsal.py`
- [ ] remove the superseded runtime hook from its owning module and update the anchor inventory
- [ ] mark the migration `converged` and regenerate the manifest
- [ ] add or update the G1 contract that proves the new path
- [ ] run G0/G1/G2 and a bump rehearsal (`scripts/adaptation/bump.py`)
