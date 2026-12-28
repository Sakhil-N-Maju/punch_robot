"""Download the best photos on the college website for the kiosk.

Home and header photos go to public/assets/hd/, department photos to
public/assets/departments/. Large originals are shrunk so the robot does not
have to decode them. Run get_college_photos.bat.
"""
import io
import sys
import urllib.request
from pathlib import Path

SITE = "https://adishankara.ac.in/images/"
ASSETS = Path(__file__).resolve().parent / "public" / "assets"

# file to save: (path on the site, widest it may be, fraction of the width to
# keep from the left). The department banners carry an "ASIET" text panel on the
# right, which the fraction cuts off.
PHOTOS = {
    "hd/academics": ("departments/banner7.jpg", 1400, 0.62),
    "hd/campus": ("banner-images/contact_us.jpg", 1600, 1),
    "hd/about": ("banner-images/about.jpg", 1600, 1),
    "hd/events": ("banner-images/gallery.jpg", 1600, 1),
    "hd/admissions": ("banner-images/admissions.jpg", 1600, 1),
    "hd/library": ("banner-images/library.jpg", 1600, 0.63),
    "departments/ce": ("departments/banner2.jpg", 900, 0.62),
    "departments/cse": ("departments/department11.jpg", 900, 1),
    "departments/ai": ("department-facilities/facility102.jpg", 900, 1),  # Hinton Lab (Deep Learning)
    "departments/ece": ("departments/banner4.jpg", 900, 0.65),
    "departments/eee": ("departments/banner5.jpg", 900, 0.61),
    "departments/me": ("departments/banner6.jpg", 900, 0.60),
    "departments/ra": ("departments/banner12.jpg", 900, 0.65),
    "departments/mca": ("departments/banner15.jpg", 900, 1),
    "departments/mba": ("departments/banner9.jpg", 900, 1),
    "departments/ds": ("departments/department3.jpg", 900, 1),
    # No student photo of their own on the site, so these show a lab.
    "departments/ebe": ("department-facilities/facility64.jpg", 900, 1),
    "departments/mtech-cse": ("department-facilities/facility35.jpg", 900, 1),
    "departments/mtech-power": ("department-facilities/facility27.jpg", 900, 1),
    "departments/mtech-vlsi": ("department-facilities/facility13.jpg", 900, 1),
}


def prepare(data, width, keep):
    """Crop and shrink to JPEG. Without Pillow, only uncropped photos pass through."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        if keep < 1:
            raise RuntimeError("needs Pillow to crop: pip install pillow")
        return data
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    if keep < 1:
        image = image.crop((0, 0, round(image.width * keep), image.height))
    image.thumbnail((width, width))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88)
    return out.getvalue()


def main():
    failed = []
    for name, (source, width, keep) in PHOTOS.items():
        try:
            request = urllib.request.Request(SITE + source, headers={"User-Agent": "punch-kiosk"})
            with urllib.request.urlopen(request, timeout=90) as response:
                if not response.headers.get_content_type().startswith("image/"):
                    raise ValueError("the site did not return an image")
                data = response.read()
            small = prepare(data, width, keep)
            target = ASSETS / f"{name}.jpg"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(small)
            print(f"ok      {name:24} {len(small) // 1024} KB")
        except Exception as error:
            failed.append(name)
            print(f"FAILED  {name:24} {error}")
    print(f"\n{len(PHOTOS) - len(failed)} of {len(PHOTOS)} photos saved in {ASSETS}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
