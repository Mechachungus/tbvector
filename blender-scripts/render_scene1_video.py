"""
Render Scene 1 animation (frames 109-216, 4.5s at 24 fps) from master.blend (read-only) with
Camera_1_Wide (109-129) and Camera_2_Cough (130-216), overriding Scene 2's Camera_3_Zoom marker
and keeping the 'Cough detected' badge visible through frame 216. Then freeze the last frame
for 1.0s via ffmpeg tpad into scene1.mp4 and scene1.webm (~5.5s total, under 2 MB each), plus
scene1-poster.jpg at frame 170.
Also hides Hallway_Accent_Stripe in memory so no teal stripe tangents the man's shoulder.
Never saves over master.blend or any original file.
"""

import json
import os
import subprocess
import time
import bpy

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

ROOT = config.PROJECT_ROOT
MASTER_BLEND = os.path.join(config.MASTER_OUTPUT_DIR, "master.blend")
VIDEO_DIR = os.path.join(ROOT, "website", "public", "video")
RAW_MP4_PATH = os.path.join(config.MASTER_OUTPUT_DIR, "_scene1_raw_109_216.mp4")
MP4_PATH = os.path.join(VIDEO_DIR, "scene1.mp4")
WEBM_PATH = os.path.join(VIDEO_DIR, "scene1.webm")
POSTER_PATH = os.path.join(VIDEO_DIR, "scene1-poster.jpg")
REPORT_PATH = os.path.join(config.MASTER_OUTPUT_DIR, "scene1_video_report.json")

START_FRAME = 109
CUT_CAM2_FRAME = 130
POSTER_FRAME = 170
END_FRAME = 216
HOLD_SECONDS = 1.0


def iter_fcurves(action):
    """Yield FCurves across both legacy and Blender 5.x layered Action APIs."""
    if action is None:
        return
    if hasattr(action, "fcurves"):
        for fc in action.fcurves:
            yield fc
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", []):
                for cb in getattr(strip, "channelbags", []):
                    for fc in getattr(cb, "fcurves", []):
                        yield fc


def trim_keyframes_after(obj, min_frame, data_paths=None):
    """Remove keyframes at frame >= min_frame in memory without modifying source files."""
    if not obj or not obj.animation_data or not obj.animation_data.action:
        return
    for fc in iter_fcurves(obj.animation_data.action):
        if data_paths and fc.data_path not in data_paths:
            continue
        to_del = [kp for kp in fc.keyframe_points if kp.co[0] >= min_frame]
        for kp in reversed(to_del):
            fc.keyframe_points.remove(kp)
        fc.update()


def strip_jpeg_com_segments(path):
    """Losslessly strip JPEG COM (0xFFFE) comment segments containing Blender local paths."""
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 4 or data[:2] != b"\xFF\xD8":
        return
    out = bytearray(data[:2])
    i = 2
    while i < len(data) - 1:
        if data[i] != 0xFF:
            out.extend(data[i:])
            break
        marker = data[i + 1]
        if marker == 0xDA:  # Start of Scan -> copy remainder untouched
            out.extend(data[i:])
            break
        seg_len = int.from_bytes(data[i + 2 : i + 4], "big")
        if marker != 0xFE:
            out.extend(data[i : i + 2 + seg_len])
        i += 2 + seg_len
    with open(path, "wb") as f:
        f.write(out)


def main():
    os.makedirs(VIDEO_DIR, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene

    # 1. Override timeline markers: ONLY Cam1_Wide (f109) and Cam2_Cough (f130)
    cam1 = bpy.data.objects.get("Camera_1_Wide")
    cam2 = bpy.data.objects.get("Camera_2_Cough")
    if not cam1 or not cam2:
        raise RuntimeError("Missing Camera_1_Wide or Camera_2_Cough in master.blend")

    scene.timeline_markers.clear()
    m1 = scene.timeline_markers.new("Cam1_Wide", frame=START_FRAME)
    m1.camera = cam1
    m2 = scene.timeline_markers.new("Cam2_Cough", frame=CUT_CAM2_FRAME)
    m2.camera = cam2
    scene.camera = cam1

    # 2. Hide Hallway_Accent_Stripe in memory so it doesn't poke behind man's shoulder
    stripe = bpy.data.objects.get("Hallway_Accent_Stripe")
    if stripe:
        trim_keyframes_after(stripe, -999, {"hide_render", "hide_viewport"})
        stripe.hide_render = True
        stripe.hide_viewport = True

    # 3. Keep Cough_Detected_Anchor + badge visible & full-scale through END_FRAME
    for name in ("Cough_Detected_Anchor", "Cough_Detected_Badge", "Text_Cough_Detected"):
        obj = bpy.data.objects.get(name)
        if obj:
            trim_keyframes_after(obj, 185, {"scale", "hide_render", "hide_viewport"})
            obj.hide_render = False
            obj.hide_viewport = False

    # 4. Configure render engine & frames 109..216 (Scene 2 world/lights do not shift until 242)
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 16
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    scene.frame_start = START_FRAME
    scene.frame_end = END_FRAME
    scene.frame_step = 1

    img_settings = scene.render.image_settings
    img_settings.media_type = "VIDEO"
    img_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.gopsize = 24
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = RAW_MP4_PATH
    scene.render.use_file_extension = False

    print(f"Rendering Scene 1 frames {START_FRAME}..{END_FRAME} -> {RAW_MP4_PATH}")
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    render_elapsed = time.time() - t0
    print(f"Blender animation finished in {render_elapsed:.2f}s")

    # 5. Render poster still at detection moment (badge + acoustic rings visible)
    scene.frame_set(POSTER_FRAME)
    scene.camera = cam2
    img_settings.media_type = "IMAGE"
    img_settings.file_format = "JPEG"
    img_settings.quality = 90
    scene.render.filepath = POSTER_PATH
    bpy.ops.render.render(write_still=True)
    strip_jpeg_com_segments(POSTER_PATH)

    # 6. Pad last frame by HOLD_SECONDS using ffmpeg tpad into scene1.mp4 & scene1.webm
    mp4_cmd = [
        config.FFMPEG_EXE,
        "-y",
        "-i",
        RAW_MP4_PATH,
        "-an",
        "-vf",
        f"tpad=stop_mode=clone:stop_duration={HOLD_SECONDS}",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "23",
        "-preset",
        "medium",
        "-movflags",
        "+faststart",
        MP4_PATH,
    ]
    res_mp4 = subprocess.run(mp4_cmd, capture_output=True, text=True, check=True)
    print("MP4 tpad ok:", res_mp4.returncode)

    t1 = time.time()
    webm_cmd = [
        config.FFMPEG_EXE,
        "-y",
        "-i",
        MP4_PATH,
        "-an",
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "32",
        "-b:v",
        "0",
        "-deadline",
        "good",
        "-cpu-used",
        "4",
        WEBM_PATH,
    ]
    res_webm = subprocess.run(webm_cmd, capture_output=True, text=True, check=True)
    webm_elapsed = time.time() - t1
    print("WebM transcode ok:", res_webm.returncode)

    # Clean up temporary raw mp4 inside master_output
    if os.path.exists(RAW_MP4_PATH):
        os.remove(RAW_MP4_PATH)

    rendered_seconds = (END_FRAME - START_FRAME + 1) / 24.0
    total_seconds = round(rendered_seconds + HOLD_SECONDS, 2)
    report = {
        "mp4_path": config.repo_relpath(MP4_PATH),
        "mp4_bytes": os.path.getsize(MP4_PATH),
        "mp4_render_seconds": round(render_elapsed, 2),
        "poster_path": config.repo_relpath(POSTER_PATH),
        "poster_bytes": os.path.getsize(POSTER_PATH),
        "webm_path": config.repo_relpath(WEBM_PATH),
        "webm_bytes": os.path.getsize(WEBM_PATH),
        "webm_transcode_seconds": round(webm_elapsed, 2),
        "frames": f"{START_FRAME}-{END_FRAME} + {HOLD_SECONDS:.1f}s tpad hold",
        "duration_seconds": total_seconds,
        "markers": [(m.name, m.frame, m.camera.name) for m in scene.timeline_markers],
        "resolution": "1280x720",
        "fps": 24,
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("Report:", json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
