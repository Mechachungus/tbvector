"""Portable path and tool configuration for TBVector Blender scripts.

Override any path or executable via environment variables:
  PROJECT_ROOT       Repository root (defaults to parent of blender-scripts/)
  BLENDER_EXE        Path to the Blender binary (defaults to PATH lookup)
  FFMPEG_EXE         Path to the ffmpeg binary (defaults to PATH lookup)
  TBVECTOR_WORK_DIR  Working/render output directory (defaults to <PROJECT_ROOT>/master_output)
  GLB_VERIFY_DIR     Output directory for verify_glb_details.py renders
"""

import os
import shutil

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(
    os.environ.get("PROJECT_ROOT") or os.path.dirname(SCRIPTS_DIR)
)

BLENDER_EXE = (
    os.environ.get("BLENDER_EXE")
    or shutil.which("blender")
    or "blender"
)
FFMPEG_EXE = (
    os.environ.get("FFMPEG_EXE")
    or shutil.which("ffmpeg")
    or "ffmpeg"
)

MASTER_OUTPUT_DIR = os.path.abspath(
    os.environ.get("TBVECTOR_WORK_DIR")
    or os.path.join(PROJECT_ROOT, "master_output")
)
SLICING_DIR = os.path.join(PROJECT_ROOT, "TBVector - Exploded View")
WEBSITE_DIR = os.path.join(PROJECT_ROOT, "website")
WEBSITE_PUBLIC_DIR = os.path.join(WEBSITE_DIR, "public")
GLB_VERIFY_DIR = os.path.abspath(
    os.environ.get("GLB_VERIFY_DIR")
    or os.path.join(MASTER_OUTPUT_DIR, "glb_verify")
)


def repo_relpath(path: str) -> str:
    """Return a normalized forward-slash path relative to PROJECT_ROOT."""
    return os.path.relpath(os.path.abspath(path), PROJECT_ROOT).replace("\\", "/")
