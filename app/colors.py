"""Color utilities: HEX normalization, CSS export, and WCAG contrast ratio."""

from __future__ import annotations

import re

HEX_COLOR_RE = re.compile(r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def normalize_hex(raw: str) -> str:
    """Normalize a 3- or 6-digit hex color string to uppercase #RRGGBB."""
    if not isinstance(raw, str):
        raise ValueError("Color value must be a string")
    value = raw.strip()
    if not HEX_COLOR_RE.match(value):
        raise ValueError(f"Invalid HEX color: {raw!r}")
    digits = value.lstrip("#").upper()
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return f"#{digits}"


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    """Convert normalized #RRGGBB color to an (R, G, B) tuple in 0..255."""
    normalized = normalize_hex(color)
    return (
        int(normalized[1:3], 16),
        int(normalized[3:5], 16),
        int(normalized[5:7], 16),
    )


def _channel_luminance(channel: int) -> float:
    srgb = channel / 255.0
    if srgb <= 0.03928:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    """Compute WCAG 2.1 relative luminance for a HEX color."""
    r, g, b = hex_to_rgb(color)
    return (
        0.2126 * _channel_luminance(r)
        + 0.7152 * _channel_luminance(g)
        + 0.0722 * _channel_luminance(b)
    )


def contrast_ratio(fg: str, bg: str) -> dict[str, object]:
    """Calculate WCAG 2.1 contrast ratio and compliance flags."""
    fg_norm = normalize_hex(fg)
    bg_norm = normalize_hex(bg)
    l1 = relative_luminance(fg_norm)
    l2 = relative_luminance(bg_norm)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    ratio = round((lighter + 0.05) / (darker + 0.05), 2)
    return {
        "foreground": fg_norm,
        "background": bg_norm,
        "ratio": ratio,
        "wcag_aa_normal": ratio >= 4.5,
        "wcag_aa_large": ratio >= 3.0,
        "wcag_aaa_normal": ratio >= 7.0,
        "wcag_aaa_large": ratio >= 4.5,
    }


def slugify_name(name: str) -> str:
    """Create a safe CSS variable prefix from palette name."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", name.strip().lower()).strip("-")
    return cleaned or "palette"


def export_palette_css(name: str, colors: list[str]) -> str:
    """Format a palette as CSS custom properties."""
    slug = slugify_name(name)
    lines = [f"/* Palette: {name} */", ":root {"]
    for index, color in enumerate(colors, start=1):
        lines.append(f"  --{slug}-{index}: {color};")
    lines.append("}")
    return "\n".join(lines) + "\n"
