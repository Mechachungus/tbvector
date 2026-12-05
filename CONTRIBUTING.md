# Contributing to TBVector

Thanks for helping maintain the TBVector website and Blender asset pipeline!

## Branch & Pull Request Workflow

1. Sync `main` before starting new work:
   ```bash
   git checkout main
   git pull origin main
   ```
2. Create a short, descriptive branch for your change:
   ```bash
   git checkout -b feat/my-change
   # or: fix/explorer-hotspot-offset
   ```
3. Keep changes focused and test locally (`cd website && npm run build`) before committing.
4. Open a Pull Request targeting `main` with a brief summary of what changed and screenshots/clips if UI or 3D behavior changed. Never force-push directly to `main`.

## What Never to Commit

This repository uses an **allowlist `.gitignore`** at the root (`*` ignored by default, only approved paths un-ignored). Even so, verify `git status` before pushing and **never** force-add (`git add -f`):

- `website/node_modules/`
- `website/dist/`
- `website/.env*` or `website/.vercel/`
- `.blend`, `.blend1`, `.obj`, `.fbx` files
- Intermediate render PNGs or debug outputs in `master_output/`

## Website Guidelines

- Keep all marketing copy, part specs, exploded offsets, and section metadata centralized in `website/src/content.ts`.
- Keep all fonts, Draco decoders, models, videos, and images self-hosted under `website/public/` or npm `@fontsource*` packages (no runtime CDNs).
- Verify TypeScript and production bundle cleanly before pushing:
  ```bash
  cd website
  npm run build
  ```

## Blender Pipeline Guidelines

- Add or update scripts inside `blender-scripts/` rather than hard-coding local machine paths.
- Always import `config` from `blender-scripts/config.py` so `PROJECT_ROOT`, `BLENDER_EXE`, `FFMPEG_EXE`, and `MASTER_OUTPUT_DIR` stay portable across teammates' machines.
- Use `config.repo_relpath(...)` for any path written into JSON reports so machine-specific paths never leak into tracked files.
- Never modify source `.blend` files destructively during render/export scripts (operate on read-only opens or copies in memory).
