"""Prepare public reference thumbnails for the workflow research visualization."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "images"
ASSETS.mkdir(exist_ok=True)
REFERENCES = json.loads((ROOT / "references.json").read_text(encoding="utf-8"))


def prepare(reference):
    # Use the Windows certificate store through curl; TLS checks remain enabled.
    result = subprocess.run(["curl.exe", "--fail", "--silent", "--show-error", "--location",
                             "--max-time", "35", reference["image"]], capture_output=True, check=True)
    raw = result.stdout
    with Image.open(BytesIO(raw)) as source:
        source.seek(0)
        image = ImageOps.exif_transpose(source).convert("RGBA")
        background = Image.new("RGBA", image.size, "white")
        background.alpha_composite(image)
        image = background.convert("RGB")
        image.thumbnail((1100, 800), Image.Resampling.LANCZOS)
        path = ASSETS / (reference["id"] + ".jpg")
        image.save(path, quality=76, optimize=True)
    return {**reference, "local": "images/" + path.name,
            "original_sha256": sha256(raw).hexdigest(), "bytes": path.stat().st_size,
            "retrieved": "2026-10-23", "width": image.width, "height": image.height}


def main():
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(prepare, REFERENCES))
    (ROOT / "reference-manifest.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    sheet = Image.new("RGB", (1200, 300 * ((len(results) + 2) // 3)), "#e9e9e9")
    draw = ImageDraw.Draw(sheet)
    for index, result in enumerate(results):
        x, y = (index % 3) * 400, (index // 3) * 300
        with Image.open(ROOT / result["local"]) as image:
            image.thumbnail((380, 250))
            sheet.paste(image, (x + 10, y + 30))
        draw.text((x + 10, y + 8), result["id"], fill="black")
    sheet.save(ROOT / "reference-contact-sheet.jpg", quality=86)
    print(json.dumps([{key: r[key] for key in ("id", "bytes", "width", "height")} for r in results], indent=2))


if __name__ == "__main__":
    main()
