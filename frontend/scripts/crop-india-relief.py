import sys
from PIL import Image, ImageEnhance
Image.MAX_IMAGE_PIXELS = None
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
# pixel edges: lon = -180 + col/30, lat = 90 - row/30 (Natural Earth 1:50m, 1/30 degree pixels)
LON0, LON1, LAT0, LAT1 = 66.0, 99.0, 5.5, 37.5  # = frontend/lib/map/indiaGeo.ts
box = (round((LON0 + 180) * 30), round((90 - LAT1) * 30), round((LON1 + 180) * 30), round((90 - LAT0) * 30))
crop = im.crop(box)
print("crop", box, crop.size)
crop = crop.resize((1000, 1046), Image.LANCZOS)   # same aspect as MAP_W x MAP_H (equirectangular at 22 N)
# grade for a night-navy page (decorative look only): olive greens, warm plateaus, snow kept white, darker mids
from PIL import ImageOps
lum = ImageOps.grayscale(crop)
r, g, b = crop.split()
r = r.point(lambda v: min(255, int(255 * (v / 255) ** 1.22 * 1.03)))
g = g.point(lambda v: min(255, int(255 * (v / 255) ** 1.30 * 0.97)))
b = b.point(lambda v: min(255, int(255 * (v / 255) ** 1.50 * 0.86)))
graded = ImageEnhance.Color(Image.merge("RGB", (r, g, b))).enhance(1.05)
snow = lum.point(lambda v: 0 if v < 205 else min(255, (v - 205) * 6))   # keep the brightest (snow/ice) near-white
crop = Image.composite(crop, graded, snow)
crop = ImageEnhance.Contrast(crop).enhance(1.08)
crop.save(out, "WEBP", quality=82, method=6)
print("saved", out)
