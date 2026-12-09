# TBVector Showcase Website

A single-page interactive 3D showcase and business pitch for **TBVector**, built for a Computer Graphics class project using Vite, React, TypeScript, `@react-three/fiber`, `@react-three/drei`, GSAP + `ScrollTrigger`, and self-hosted fonts and Draco decoders.

## Setup & Commands

Run commands inside the `website/` folder:

```bash
npm install
npm run dev      # starts local Vite dev server (http://localhost:5173)
npm run build    # type-checks with tsc -b and produces production bundle in dist/
npm run preview  # previews the production dist/ build locally
```

## Editing Copy

All headings, part explanations, deployment venue cards, making-of captions, and footer credits live in one file:

- `src/content.ts`

Each part in `PARTS` includes a comment noting its original Indonesian object name from `TBVector - 3D Slicing.blend`.

## Swapping Assets

- **Device 3D Model:** `public/models/tbvector.glb` (re-generated via `../blender-scripts/export_tbvector_glb.py`). Expected part nodes: `part_05_arm_mount`, `part_06_top_cover`, `part_rpi`, `part_07_front_module`, `part_electronics`, `part_body`, `part_08_bottom_plate`, plus `section_05..08_shown/removed`.
- **Interactive Scene 1 Room & Character:** `public/models/scene1-env.glb` and `public/models/scene1-env-meta.json` (re-generated via `../blender-scripts/export_scene1_env.py`).
- **Cut-View Cameras:** `public/models/cut-cameras.json` (re-generated via `../blender-scripts/export_cut_cameras.py`).
- **Decoders:** `public/draco/` (copied from `node_modules/three/examples/jsm/libs/draco/gltf/`). Zero runtime CDNs are used.
- **Making-Of Rig Image:** `public/img/making/rig.webp` (rendered from `lowpoly_dude_batuk.blend` via `../blender-scripts/render_making_stills.py`).
- **WebGL / Fallback Assets:** `public/img/exploded-fallback.webp` and `public/video/scene1-poster.jpg`.

## Custom GLSL Shader

- `src/shaders/coughRingShader.ts` renders the illustrative expanding acoustic rings in front of `part_07_front_module` using fragment-space signed radial rings (`fract` phases and `smoothstep` attenuation) rather than tessellated ring geometry.
