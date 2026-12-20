"""
Utility to generate sample synthetic fingerprint images for demonstration and testing.
Generates:
- samples/sample_ref.png (reference fingerprint pattern)
- samples/sample_same.png (same fingerprint with slight spatial variation)
- samples/sample_diff.png (different fingerprint pattern)
"""

import math
from pathlib import Path
from PIL import Image, ImageDraw


def generate_synthetic_fingerprint(
    center_x: float,
    center_y: float,
    frequency: float = 0.08,
    angle: float = 0.0,
    width: int = 380,
    height: int = 480
) -> Image.Image:
    """Creates a synthetic fingerprint ridge impression image with 500 DPI."""
    img = Image.new("L", (width, height), color=255)
    pixels = img.load()

    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    for y in range(height):
        for x in range(width):
            # Centered coordinates
            dx = (x - center_x) * cos_a - (y - center_y) * sin_a
            dy = (x - center_x) * sin_a + (y - center_y) * cos_a

            # Elliptical distance from core
            r = math.sqrt(dx * dx + 1.6 * dy * dy)
            
            # Ridge wave pattern
            ridge = math.sin(r * frequency + 0.3 * math.sin(dx * 0.03))
            
            # Soft circular mask for fingertip boundary
            norm_dist = math.sqrt(((x - center_x) / (width * 0.42)) ** 2 + ((y - center_y) / (height * 0.44)) ** 2)
            
            if norm_dist < 1.0:
                # Ridge value with gentle boundary falloff
                val = int(128 + 110 * ridge)
                # Add boundary vignette
                vignette = (1.0 - norm_dist ** 3)
                final_val = int(255 - (255 - val) * vignette)
                pixels[x, y] = max(0, min(255, final_val))
            else:
                pixels[x, y] = 255

    return img


def main():
    import urllib.request
    import io

    samples_dir = Path(__file__).parent / "samples"
    samples_dir.mkdir(exist_ok=True)

    print("Fetching authentic benchmark fingerprint impressions for 'samples/' directory...")

    # Real benchmark fingerprint pairs (FVC benchmark)
    benchmark_urls = {
        "sample_ref.png": "https://raw.githubusercontent.com/kjanko/python-fingerprint-recognition/master/database/101_1.tif",
        "sample_same.png": "https://raw.githubusercontent.com/kjanko/python-fingerprint-recognition/master/database/101_2.tif",
        "sample_diff.png": "https://raw.githubusercontent.com/kjanko/python-fingerprint-recognition/master/database/102_1.tif"
    }

    downloaded = False
    try:
        for name, url in benchmark_urls.items():
            req = urllib.request.urlopen(url, timeout=10)
            data = req.read()
            target_path = samples_dir / name
            with Image.open(io.BytesIO(data)) as im:
                im.convert("L").save(target_path, "PNG", dpi=(500, 500))
            print(f" * Downloaded benchmark sample: {target_path}")
        downloaded = True
    except Exception as e:
        print(f" * Network unavailable ({e}). Falling back to synthetic pattern generation.")

    if not downloaded:
        # Sample 1 (Reference)
        ref_img = generate_synthetic_fingerprint(center_x=190, center_y=240, frequency=0.085, angle=0.05)
        ref_path = samples_dir / "sample_ref.png"
        ref_img.save(ref_path, dpi=(500, 500))
        print(f" * Created: {ref_path}")

        # Sample 1 Probe (Genuine mate - same fingerprint pattern with minor shift)
        same_img = generate_synthetic_fingerprint(center_x=192, center_y=238, frequency=0.085, angle=0.06)
        same_path = samples_dir / "sample_same.png"
        same_img.save(same_path, dpi=(500, 500))
        print(f" * Created: {same_path}")

        # Sample 2 Probe (Impostor - different fingerprint pattern and frequency)
        diff_img = generate_synthetic_fingerprint(center_x=205, center_y=255, frequency=0.12, angle=-0.25)
        diff_path = samples_dir / "sample_diff.png"
        diff_img.save(diff_path, dpi=(500, 500))
        print(f" * Created: {diff_path}")

    print("Done! Fingerprint samples are ready.")


if __name__ == "__main__":
    main()
