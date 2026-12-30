"""2.5D Depth-Parallax & Atmospheric Cinema Motion Engine for @culturegatha.

Used as a cinematic fallback whenever remote generative AI Image-to-Video APIs
(HF ZeroGPU / Fal.ai / Runway / Kling / Luma / Veo) are temporarily rate-limited.

Unlike flat 2D Ken Burns slideshows, this renderer computes a smooth foreground/background
depth field from vertical perspective + local subject saliency, displaces near and far
planes at distinct parallax velocities along an eased 3D camera arc, and layers living
atmospheric motion (drifting golden sunbeams, rising dust/incense motes, subtle warm
diya/sunrise glow breathing, and gentle handheld cinema micro-sway).
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def _estimate_depth_field(rgb: np.ndarray) -> np.ndarray:
    """Compute a smooth [0=far sky/bg .. 1=near subject/fg] depth map in pure NumPy + PIL."""
    h, w, _ = rgb.shape
    # 1. Vertical ground-plane perspective prior (lower = closer, upper sky = far)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    persp = np.clip(0.15 + 0.85 * (yy ** 1.15), 0.0, 1.0)

    # 2. Subject center-foreground saliency (local gradient energy + warm/darker subject contrast)
    gray = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]).astype(np.float32) / 255.0
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    edge = np.clip((gx + gy) * 4.2, 0.0, 1.0)

    # Center-weighted foreground focus (portraits/monuments sit near horizontal center, mid-to-lower third)
    center_blob = np.exp(-((xx / 0.62) ** 2 + ((yy - 0.56) / 0.38) ** 2))
    # Bright upper-sky mask stays pushed far back
    sky_mask = np.clip((gray - 0.68) * 3.0, 0.0, 1.0) * np.clip(1.0 - yy * 1.85, 0.0, 1.0)

    raw_depth = 0.55 * persp + 0.30 * (edge * 0.6 + center_blob * 0.4) - 0.45 * sky_mask
    raw_depth = np.clip(raw_depth, 0.0, 1.0)

    # Heavy Gaussian blur so parallax warp is silky smooth with zero tearing artifacts
    d_img = Image.fromarray((raw_depth * 255.0).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=28))
    depth = np.asarray(d_img, dtype=np.float32) / 255.0
    return depth


def _cover_resize(im: Image.Image, target_w: int, target_h: int) -> Image.Image:
    src = im.convert("RGB")
    sr = src.width / src.height
    dr = target_w / target_h
    if sr > dr:
        nh = target_h
        nw = int(round(nh * sr))
    else:
        nw = target_w
        nh = int(round(nw / sr))
    res = src.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - target_w) // 2
    y0 = (nh - target_h) // 2
    return res.crop((x0, y0, x0 + target_w, y0 + target_h))


def render_cinema_motion_clip(
    image_path: Path,
    out_mp4: Path,
    *,
    duration_sec: float = 5.5,
    motion_idx: int = 0,
    fps: int = 30,
) -> Path:
    """Render a 1080x1920 30fps 2.5D depth-parallax + volumetric atmosphere cinema clip."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    # Render parallax at crisp 720x1280 then lanczos-upscale to 1080x1920 in ffmpeg (fast & sharp!)
    rw, rh = 720, 1280
    pad = 72
    sw, sh = rw + pad * 2, rh + pad * 2

    src_im = _cover_resize(Image.open(image_path), sw, sh)
    src_arr = np.asarray(src_im, dtype=np.float32)
    depth = _estimate_depth_field(src_arr)

    n_frames = max(45, int(round(duration_sec * fps)))
    # Base sampling grid in source coordinates
    base_y, base_x = np.mgrid[0:rh, 0:rw].astype(np.float32)
    base_x += pad
    base_y += pad
    depth_view = depth[pad : pad + rh, pad : pad + rw]

    # Pre-seed 28 subtle floating warm golden dust/incense motes
    rng = np.random.default_rng(1000 + motion_idx * 97)
    n_motes = 28
    m_x0 = rng.uniform(0.05 * rw, 0.95 * rw, size=n_motes)
    m_y0 = rng.uniform(0.10 * rh, 0.95 * rh, size=n_motes)
    m_vx = rng.uniform(-10.0, 14.0, size=n_motes)
    m_vy = rng.uniform(-24.0, -9.0, size=n_motes)
    m_rad = rng.uniform(1.8, 4.2, size=n_motes)
    m_amp = rng.uniform(0.16, 0.42, size=n_motes)
    m_phase = rng.uniform(0.0, math.tau, size=n_motes)

    # Diagonal sunbeam basis grid
    ux = np.linspace(0.0, 1.0, rw, dtype=np.float32)[None, :]
    uy = np.linspace(0.0, 1.0, rh, dtype=np.float32)[:, None]
    beam_diag = ux * 0.78 - uy * 0.48
    beam_atten = np.clip(1.0 - uy * 0.92, 0.0, 1.0) ** 1.3

    pattern = motion_idx % 4

    proc = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{rw}x{rh}", "-pix_fmt", "rgb24", "-r", str(fps),
            "-i", "-",
            "-vf", "scale=1080:1920:flags=lanczos,unsharp=5:5:0.35:5:5:0.0,setsar=1,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None

    cx = sw * 0.5
    cy = sh * 0.5
    try:
        for fi in range(n_frames):
            u = fi / max(1.0, float(n_frames - 1))
            # Smooth cinema ease-in-out
            e = u * u * (3.0 - 2.0 * u)
            t = fi / float(fps)

            # Organic subtle handheld camera breathing
            breath_x = math.sin(t * 1.15 + motion_idx) * 2.2
            breath_y = math.cos(t * 0.92 + motion_idx * 0.7) * 1.8

            if pattern == 0:
                # 3D Dolly-In with foreground parallax push
                zoom = 1.0 + 0.085 * e
                shift_x = (-18.0 + 36.0 * e) * (0.35 + 0.85 * depth_view) + breath_x
                shift_y = (8.0 - 18.0 * e) * (0.30 + 0.80 * depth_view) + breath_y
            elif pattern == 1:
                # 3D Horizontal Orbital Drift (foreground moves faster than sky)
                zoom = 1.04 + 0.03 * math.sin(e * math.pi)
                shift_x = (-32.0 + 64.0 * e) * (0.25 + 1.15 * depth_view) + breath_x
                shift_y = (-6.0 + 12.0 * e) * (0.40 + 0.60 * depth_view) + breath_y
            elif pattern == 2:
                # 3D Crane Reveal Pull-Out with depth separation
                zoom = 1.095 - 0.085 * e
                shift_x = (24.0 - 48.0 * e) * (0.30 + 0.95 * depth_view) + breath_x
                shift_y = (16.0 - 30.0 * e) * (0.30 + 0.85 * depth_view) + breath_y
            else:
                # 3D Right-to-Left Sweeping Panorama with gentle upward tilt
                zoom = 1.03 + 0.055 * e
                shift_x = (30.0 - 60.0 * e) * (0.25 + 1.10 * depth_view) + breath_x
                shift_y = (14.0 - 28.0 * e) * (0.30 + 0.85 * depth_view) + breath_y

            # Foreground zooms slightly faster than far background for genuine 2.5D depth expansion
            local_zoom = zoom + (depth_view - 0.5) * (0.045 * (e - 0.5) if pattern != 2 else -0.045 * (e - 0.5))
            map_x = (base_x - cx) / local_zoom + cx + shift_x
            map_y = (base_y - cy) / local_zoom + cy + shift_y

            # Fast bilinear sampling in pure NumPy
            x0 = np.clip(np.floor(map_x).astype(np.int32), 0, sw - 2)
            y0 = np.clip(np.floor(map_y).astype(np.int32), 0, sh - 2)
            wx = (map_x - x0)[:, :, None]
            wy = (map_y - y0)[:, :, None]

            p00 = src_arr[y0, x0]
            p10 = src_arr[y0, x0 + 1]
            p01 = src_arr[y0 + 1, x0]
            p11 = src_arr[y0 + 1, x0 + 1]
            frame = (
                p00 * (1.0 - wx) * (1.0 - wy)
                + p10 * wx * (1.0 - wy)
                + p01 * (1.0 - wx) * wy
                + p11 * wx * wy
            )

            # Moving golden sunbeam / atmospheric volumetric light sweep
            beam_pos = -0.15 + 0.55 * e
            beam_band = np.exp(-(((beam_diag - beam_pos) / 0.16) ** 2)) * beam_atten
            glow_pulse = 1.0 + 0.14 * math.sin(t * 2.2 + motion_idx)
            beam_strength = (14.0 * glow_pulse) * beam_band[:, :, None]
            frame[:, :, 0] += beam_strength[:, :, 0] * 1.15
            frame[:, :, 1] += beam_strength[:, :, 0] * 0.90
            frame[:, :, 2] += beam_strength[:, :, 0] * 0.42

            # Subtle drifting golden dust / incense motes
            for mi in range(n_motes):
                mx = int(round((m_x0[mi] + m_vx[mi] * t + math.sin(t * 1.7 + m_phase[mi]) * 6.0) % rw))
                my = int(round((m_y0[mi] + m_vy[mi] * t) % rh))
                r = int(round(m_rad[mi]))
                if r < mx < rw - r and r < my < rh - r:
                    twinkle = m_amp[mi] * (0.55 + 0.45 * math.sin(t * 3.1 + m_phase[mi]))
                    patch = frame[my - r : my + r + 1, mx - r : mx + r + 1]
                    py_g, px_g = np.ogrid[-r : r + 1, -r : r + 1]
                    kern = np.clip(1.0 - np.sqrt(px_g * px_g + py_g * py_g) / (r + 0.5), 0.0, 1.0) ** 2
                    add = (kern * (twinkle * 160.0))[:, :, None]
                    patch[:, :, 0] += add[:, :, 0] * 1.05
                    patch[:, :, 1] += add[:, :, 0] * 0.88
                    patch[:, :, 2] += add[:, :, 0] * 0.45

            out_u8 = np.clip(frame, 0, 255).astype(np.uint8)
            proc.stdin.write(out_u8.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg cinema_motion failed with exit code {rc}")
    return out_mp4
