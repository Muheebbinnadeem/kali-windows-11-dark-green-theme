#!/usr/bin/env python3
"""
Render Clean Windows 11 Dark Green & Light Emerald 1920x1080 Wallpapers.
Authentic Windows 11 3D Bloom look without intrusive text banners.
"""
import os
import cairo
from PIL import Image

ARTIFACT_DIR = "/home/muheeb/.gemini/antigravity/brain/5edef011-1d37-45de-a6eb-870e242fcc6b"
REPO_WALLS = "/home/muheeb/projects/Window Theme Repo/wallpapers"


def grade_to_dark_green(img: Image.Image, dark_mode: bool) -> Image.Image:
    rgb = img.convert("RGB").resize((1920, 1080), Image.Resampling.LANCZOS)
    r_ch, g_ch, b_ch = rgb.split()
    r_b = r_ch.tobytes()
    g_b = g_ch.tobytes()
    b_b = b_ch.tobytes()
    out = bytearray(len(r_b) * 3)

    if dark_mode:
        for i in range(len(r_b)):
            rv = r_b[i] / 255.0
            gv = g_b[i] / 255.0
            bv = b_b[i] / 255.0
            lum_green = min(1.0, (0.68 * bv + 0.36 * gv) ** 1.12 * 0.88)
            jade_blue = min(1.0, (0.30 * gv + 0.16 * bv) ** 1.18 * 0.78)
            deep_red = min(1.0, (0.22 * rv + 0.05 * gv) ** 1.15 * 0.65)
            j = i * 3
            out[j] = int(deep_red * 255 + 0.5)
            out[j + 1] = int(lum_green * 255 + 0.5)
            out[j + 2] = int(jade_blue * 255 + 0.5)
    else:
        for i in range(len(r_b)):
            rv = r_b[i] / 255.0
            gv = g_b[i] / 255.0
            bv = b_b[i] / 255.0
            nr = min(1.0, 0.72 * rv + 0.18 * gv)
            ng = min(1.0, 0.25 * gv + 0.75 * bv)
            nb = min(1.0, 0.55 * gv + 0.32 * bv)
            j = i * 3
            out[j] = int(nr * 255 + 0.5)
            out[j + 1] = int(ng * 255 + 0.5)
            out[j + 2] = int(nb * 255 + 0.5)

    return Image.frombytes("RGB", rgb.size, bytes(out))


def render_wallpaper(src_jpg, dst_png, is_dark):
    os.makedirs(os.path.dirname(dst_png), exist_ok=True)
    graded = grade_to_dark_green(Image.open(src_jpg), dark_mode=is_dark)
    graded.save(dst_png, "PNG")
    print(f"Rendered clean Windows 11 Wallpaper: {dst_png}")


if __name__ == "__main__":
    render_wallpaper(
        os.path.join(ARTIFACT_DIR, "win11_bloom_dark_base_v3_1795630297568.jpg"),
        os.path.join(REPO_WALLS, "win11-muheeb-dark.png"),
        True,
    )
    render_wallpaper(
        os.path.join(ARTIFACT_DIR, "win11_bloom_light_base_1795630236743.jpg"),
        os.path.join(REPO_WALLS, "win11-muheeb-light.png"),
        False,
    )
