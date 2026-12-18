"""Gjenkjenner bilder som ikke viser varen (merkelapper og «bilde mangler»-ikoner), se scripts/plassholdere/."""
import glob, os
from PIL import Image, ImageChops, ImageStat


def _v(im):
    """Beskjært motiv på hvit bunn, 32x32 gråtoner – så samme motiv kjennes igjen uansett størrelse og marg."""
    im = im.convert('L')
    box = im.point(lambda x: 255 if x < 235 else 0).getbbox()
    return (im.crop(box) if box else im).resize((32, 32))


REF = [_v(Image.open(f)) for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'plassholdere', '*.webp')))]


def er_plassholder(im):
    v = _v(im)
    return any(ImageStat.Stat(ImageChops.difference(v, r)).mean[0] < 10 for r in REF)
