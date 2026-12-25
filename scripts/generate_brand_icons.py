#!/usr/bin/env python3
"""Generate the Home Assistant brand icons for sonoff_power_refresh.

The design is the SVG sources in ``custom_components/sonoff_power_refresh/
brand_sources/``: a blue cloud with a white ``S`` in the centre. PNG variants
are written to ``brand/`` (the only files Home Assistant uses), and are
rendered with the ``resvg`` CLI (``pip install resvg``), which is the
deterministic rasteriser for SVG. Requires a ``resvg`` executable on PATH
or in the project ``.venv``.
"""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = ROOT / "custom_components" / "sonoff_power_refresh" / "brand"
SOURCES_DIR = ROOT / "custom_components" / "sonoff_power_refresh" / "brand_sources"

# (SVG source, PNG stem) for light and dark mode.
SOURCES = [
    ("icon.svg", ""),
    ("dark_icon.svg", "dark_"),
]


def find_resvg() -> str:
    """Locate the resvg executable."""
    found = shutil.which("resvg")
    if found:
        return found
    venv = ROOT / ".venv" / "Scripts" / "resvg.exe"
    if venv.exists():
        return str(venv)
    raise SystemExit("resvg executable not found; run: pip install resvg")


def render(resvg: str, source: Path, output: Path, size: int) -> None:
    """Render one SVG source to a square PNG of the given size."""
    subprocess.run(
        [resvg, "-w", str(size), "-h", str(size), str(source), str(output)],
        check=True,
    )
    print(f"{source.name} -> {output.name} ({size}x{size})")


def main() -> None:
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    resvg = find_resvg()
    for source_name, stem in SOURCES:
        source = SOURCES_DIR / source_name
        if not source.exists():
            raise SystemExit(f"missing SVG source: {source}")
        render(resvg, source, BRAND_DIR / f"{stem}icon.png", 256)
        render(resvg, source, BRAND_DIR / f"{stem}icon@2x.png", 512)


if __name__ == "__main__":
    main()