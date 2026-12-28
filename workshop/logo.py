"""The logo of a site: where it lies and which colours it has. Only looked for when he speaks of a logo, or when the project has one. Nothing is changed on it."""
import json
import os
import re
import subprocess

from body.common import HOME, read

ENDS = (".svg", ".png", ".webp", ".jpg", ".jpeg")
PLACES = [f"{HOME}/{p}" for p in ("Pictures", "Downloads", "Desktop", "Documents")]
_COUNT = """import json, sys, collections
from PIL import Image
image = Image.open(sys.argv[1]).convert('RGBA'); image.thumbnail((120, 120))
seen = collections.Counter((r // 24, g // 24, b // 24) for r, g, b, a in image.getdata() if a > 128)
print(json.dumps([['#%02x%02x%02x' % tuple(min(255, c * 24 + 12) for c in k), n] for k, n in seen.most_common(40)]))"""


def chroma(colour):
    """0 = grey, black or white; 1 = as strong as it can be."""
    parts = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    return (max(parts) - min(parts)) / 255


def find(name):
    """A picture called logo AND like the site, else "". The newest one."""
    words, found = [w for w in re.split(r"\W+|_", name.lower()) if len(w) > 2], []
    for place in PLACES:
        for one in os.listdir(place) if os.path.isdir(place) else ():
            low = one.lower()
            if "logo" in low and low.endswith(ENDS) and any(w in low for w in words) and os.path.isfile(path := f"{place}/{one}") and not os.path.islink(path) and os.path.getsize(path) < 2_000_000:
                found.append(path)
    return max(found, key=os.path.getmtime, default="")


def colours(path):
    """Its strong colours, the most used first, three at most. Black, white and grey are left out."""
    if path.endswith(".svg"):
        seen = [c.lower() if len(c) == 7 else "#" + "".join(x * 2 for x in c[1:].lower()) for c in re.findall(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", read(path))]
        ranked = sorted(set(seen), key=lambda c: -seen.count(c))
    else:
        done = subprocess.run(["/usr/bin/python3", "-I", "-c", _COUNT, path], capture_output=True, text=True, timeout=20)
        ranked = [c for c, _ in json.loads(done.stdout)] if not done.returncode else []
    out = []
    for c in ranked:
        if chroma(c) > 0.2 and all(sum(abs(int(c[i:i + 2], 16) - int(o[i:i + 2], 16)) for i in (1, 3, 5)) > 120 for o in out):
            out.append(c)
    return out[:3]
