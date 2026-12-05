# TBVector — Early Cough-Detection Showcase & CG Pipeline

Interactive product showcase website and Blender production pipeline for **TBVector**, a wall/glass-mounted concept device that detects sickness from coughs in shared public spaces. Built as a Computer Graphics class project demonstrating real-time Three.js WebGL rendering alongside a headless Blender Python asset pipeline.

## Repository Layout

```text
├── website/              # Vite + React + TypeScript + Three.js web app
│   ├── public/           # Self-hosted GLB, Draco WASM/JS, MP4/WebM video, WebP stills
│   └── src/              # Components, custom GLSL ring shader, content & styles
├── blender-scripts/      # Path-independent Blender Python scripts + sanitized JSON reports
│   ├── config.py         # Portable path/tool config (PROJECT_ROOT, BLENDER_EXE, FFMPEG_EXE)
│   └── *.py / *.json     # Master build, GLB export, video & making-of render scripts
├── docs/reference/       # CAD exploded-view diagram, cross-section PNGs, transform notes
├── ASSETS.md             # Excluded .blend/.obj/.fbx source archive guide & asset licenses
├── CONTRIBUTING.md       # Branch & PR workflow
└── LICENSE               # MIT License (code only; see License section below)
```

## Running & Building the Website

Requirements: **Node.js 18+** and **npm**.

```bash
cd website
npm install
npm run dev      # Local dev server at http://localhost:5173
```

To typecheck (`tsc -b`) and build the production bundle (`dist/`):

```bash
cd website
npm run build
```

Everything is self-hosted (`@fontsource-variable/plus-jakarta-sans`, `@fontsource/jetbrains-mono`, local `/draco/` WASM decoders, `/models/tbvector.glb`, `/video/scene1.*`, `/img/*`) — no external CDNs are called at runtime.

## Rebuilding Web Assets from Blender

Large `.blend`, `.obj`, and `.fbx` source files are excluded from Git. Download them per [ASSETS.md](ASSETS.md) and place them under the repo root before running Blender.

Requirements: **Blender 5.x** (`blender` on PATH or `BLENDER_EXE`) and **ffmpeg** (`ffmpeg` on PATH or `FFMPEG_EXE`) for video encoding/padding.

Optional environment overrides (defaults resolve automatically relative to the repo root):

- `PROJECT_ROOT` — repository root directory
- `BLENDER_EXE` — path to Blender executable
- `FFMPEG_EXE` — path to `ffmpeg` executable
- `TBVECTOR_WORK_DIR` — intermediate `.blend` and render directory (defaults to `master_output/`)

Run the scripts in order from the repository root:

1. **Optional source & offset verification (read-only):**
   ```bash
   blender -b -P blender-scripts/verify_assembled_offsets.py
   blender -b -P blender-scripts/inspect_slicing.py
   ```
2. **Build Scene 1 (`master_before_scene2.blend` / `master.blend`) & Scene 2 (`master.blend`):**
   ```bash
   blender -b -P blender-scripts/build_master.py
   blender -b -P blender-scripts/build_scene2.py
   ```
   *(You can skip step 2 if using the prebuilt `master_output/master.blend` from the source archive.)*
3. **Export Draco-compressed web GLB (`website/public/models/tbvector.glb`):**
   ```bash
   blender -b -P blender-scripts/export_tbvector_glb.py
   ```
4. **Render Scene 1 demo video (`scene1.mp4`, `scene1.webm`, `scene1-poster.jpg`):**
   ```bash
   blender -b -P blender-scripts/render_scene1_video.py
   ```
5. **Render Making-Of gallery stills & matched CAD-vs-shaded comparison:**
   ```bash
   blender -b -P blender-scripts/render_making_stills.py
   blender -b -P blender-scripts/render_making_comparison.py
   ```
6. **Optional GLB close-up & cutaway verification renders:**
   ```bash
   blender -b -P blender-scripts/verify_glb_details.py
   ```

## Deployment (Vercel)

Because the web app lives in the `website/` subfolder, Vercel Git auto-deploy must be configured with:

- **Framework Preset:** `Vite`
- **Root Directory:** `website`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`

`website/vercel.json` configures 1-year `immutable` caching for hashed `/assets/*`, 1-day `must-revalidate` caching for `/models/*`, `/video/*`, `/img/*`, `/draco/*`, and `application/wasm` MIME type for `/draco/*.wasm`.

> Before final public launch, remove `<meta name="robots" content="noindex, nofollow" />` from `website/index.html` and redeploy.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for branch/PR workflow and rules against committing `node_modules/`, `dist/`, secrets, or binary `.blend`/`.obj`/`.fbx` assets.

## License

- **Code (`website/src/`, `blender-scripts/`, configuration):** Licensed under the [MIT License](LICENSE).
- **Device 3D model and rendered media in `website/public/` (`models/`, `video/`, `img/`):** **(c) the TBVector team, all rights reserved.** These assets are **not** covered by the MIT License.
- **Third-party source assets (low-poly human character & Mixamo walk animation):** Not included in this repository; governed by their respective third-party terms (see [ASSETS.md](ASSETS.md)).
