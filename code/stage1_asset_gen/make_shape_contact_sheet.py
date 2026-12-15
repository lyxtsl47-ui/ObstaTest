#!/usr/bin/env python3
import sys as _sys
from pathlib import Path as _Path
_COMMON_DIR = str(_Path(__file__).resolve().parents[1] / "common")
if _COMMON_DIR not in _sys.path:
    _sys.path.insert(0, _COMMON_DIR)
from obstatest_paths import *  # noqa: F401,F403
import csv
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

with (PHASE05_DIR / "generation-attempt-manifest-v1.csv").open(newline="", encoding="utf-8") as handle:
    rows = [row for row in csv.DictReader(handle) if row["status"] == "shape_complete"]
cell_w, cell_h, label_h = 260, 220, 28
sheet = Image.new("RGB", (cell_w * 4, (cell_h + label_h) * len(rows)), "white")
draw = ImageDraw.Draw(sheet)
font = ImageFont.load_default()
for row_index, row in enumerate(rows):
    base = PHASE05_DIR / "generated-assets" / row["attempt_id"] / "shape-preview"
    for view in range(4):
        image = Image.open(base / f"view_{view:02d}.png").convert("RGB")
        image.thumbnail((cell_w - 8, cell_h - 8))
        x = view * cell_w + (cell_w - image.width) // 2
        y = row_index * (cell_h + label_h) + (cell_h - image.height) // 2
        sheet.paste(image, (x, y))
        draw.text((view * cell_w + 8, row_index * (cell_h + label_h) + cell_h + 5), f"{row['attempt_id']} view {view}", fill="black", font=font)
output = PHASE05_DIR / "shape-contact-sheet-pending-review.jpg"
sheet.save(output, quality=92)
print(output)
