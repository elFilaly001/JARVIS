"""Real photos and SVG icons for the sites, from the internet (user, 27 December: "stop using svg for images look them up in the internet also for SVG", and for the source: "both whatever work with the context").

    fill(folder, searches, about, name)    every search as public/pictures/<its words>.webp; gives back what was not found
    icon(folder, words)                    an SVG icon as public/icons/<its words>.svg
    choose(...) / there(folder) / tidy(folder, before)   for a page that is there: which ones it needs, what lies ready for the coder, away with what no page shows

Photos: Pixabay and Pexels when there is a key in state/pixabay.key or state/pexels.key (made by him, never printed; Pexels gave out no new ones on 27 December), and always Openverse, there only what is in the public domain. Icons: Iconify, three free sets.
Out go only general words ("mechanic repairing car"), never the name of the site or anything about him. What comes in is written anew by an image program, or refused.
"""
import base64
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from body.common import STATE, log, read, read_json, write_json
from brain import llm

KEY, PIXABAY, USED, FOUND = f"{STATE}/pexels.key", f"{STATE}/pixabay.key", f"{STATE}/photos.json", f"{STATE}/photo-searches.json"
HOSTS = {"api.openverse.org", "api.pexels.com", "images.pexels.com", "pixabay.com", "cdn.pixabay.com", "cdn.stocksnap.io", "images.rawpixel.com", "upload.wikimedia.org", "live.staticflickr.com", "api.iconify.design"}
SHOWN, BIGGEST, WAIT = 6, 12_000_000, 70  # photos on the sheet he chooses from; bytes of one file; the longest he waits when a place says "not so fast"
_SHEET = """import sys
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = 60_000_000
out, files = sys.argv[1], sys.argv[2:]
sheet = Image.new('RGB', (960, 240 * ((len(files) + 2) // 3)), '#ffffff')
for n, path in enumerate(files):
    one = Image.open(path, formats=['JPEG', 'PNG', 'WEBP']).convert('RGB'); one.thumbnail((312, 212))
    x, y = 320 * (n % 3), 240 * (n // 3)
    sheet.paste(one, (x + 4, y + 24)); ImageDraw.Draw(sheet).text((x + 6, y + 4), f'NUMBER {n + 1}', fill='#000000', font_size=16)
sheet.save(out, 'JPEG', quality=85)"""
_ANEW = """import sys
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = 60_000_000
one = ImageOps.exif_transpose(Image.open(sys.argv[1], formats=['JPEG', 'PNG', 'WEBP'])).convert('RGB')
one.thumbnail((1920, 1920))
if one.width < 900: sys.exit('too small')
clean = Image.new('RGB', one.size); clean.paste(one); clean.save(sys.argv[2], 'WEBP', quality=80)
print(one.width, one.height)"""  # nothing but the pixels goes on: no place, no camera, no hidden text


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def _get(url, most=400_000, **headers):
    """Only from HOSTS, only https, no way to another place."""
    where = urllib.parse.urlsplit(url)
    if where.scheme != "https" or where.hostname not in HOSTS or where.port or where.username:
        raise OSError(f"{where.hostname} is no place for pictures")
    for last in (False, True):
        try:
            with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers={"User-Agent": "site-picture-search/1.0", **headers}), timeout=25) as r:
                got = r.read(most + 1)
            break
        except urllib.error.HTTPError as why:
            pause = why.headers.get("Retry-After", "")
            if last or why.code != 429 or not pause.isdigit() or int(pause) > WAIT:
                raise
            time.sleep(int(pause) + 1)
    if len(got) > most:
        raise OSError("the file is too big")
    return got


def slug(words):
    return re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-")[:50]


def general(words, name=""):
    """What may go out: at most five plain words, none of them from the name of the site."""
    own = {w for w in re.split(r"[^a-z]+", name.lower()) if len(w) > 2} - {"garage", "shop", "hotel", "studio", "restaurant", "bakery", "clinic"}
    return " ".join([w for w in re.findall(r"[a-z]{3,20}", words.lower()) if w not in own][:5])


def _pexels(words):
    key = read(KEY).strip()
    if not key:
        return []
    got = json.loads(_get("https://api.pexels.com/v1/search?" + urllib.parse.urlencode({"query": words, "orientation": "landscape", "size": "large", "per_page": 8}), 2_000_000, Authorization=key))
    return [{"id": f"pexels-{p['id']}", "small": p["src"]["medium"], "big": p["src"]["original"].split("?")[0] + "?auto=compress&cs=tinysrgb&w=1920", "by": p.get("photographer", ""), "page": p.get("url", ""), "licence": "Pexels", "from": "Pexels", "place": "pexels", "width": p.get("width") or 0, "height": p.get("height") or 0} for p in got.get("photos", [])]


def _pixabay(words):
    """At most 1280 wide. Its rules: save the photo, don't link to it; it takes the key only in the address, so an address is never logged."""
    key = read(PIXABAY).strip()
    if not key:
        return []
    got = json.loads(_get("https://pixabay.com/api/?" + urllib.parse.urlencode({"key": key, "q": words, "image_type": "photo", "orientation": "horizontal", "safesearch": "true", "min_width": 1280, "per_page": 12}), 2_000_000))
    return [{"id": f"pixabay-{p['id']}", "small": p["webformatURL"], "big": p["largeImageURL"], "by": p.get("user") or "", "page": p.get("pageURL") or "", "licence": "Pixabay", "from": "Pixabay", "place": "pixabay",
             "width": 1280, "height": round(1280 * p["webformatHeight"] / max(p["webformatWidth"], 1))} for p in got.get("hits", [])]


def _real(p):
    """How big the file really is: two of the places give a smaller one than they say."""
    width, height = p["width"], p["height"]
    most = {"stocksnap": 960, "rawpixel": 1024}.get(p["source"], width)
    return {"width": min(width, most), "height": round(height * min(1, most / width))}


def _openverse(words):
    got = json.loads(_get("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode({"q": words, "license": "cc0,pdm", "mature": "false", "category": "photograph", "page_size": 20}), 2_000_000))
    good = [p for p in got.get("results", []) if (p.get("width") or 0) >= 1000 and p["width"] > (p.get("height") or 1) and urllib.parse.urlsplit(p.get("url") or "").hostname in HOSTS]
    good.sort(key=lambda p: p["source"] != "stocksnap")  # made for sites like these
    return [{"id": f"openverse-{p['id']}", "small": p["thumbnail"], "big": p["url"], "by": p.get("creator") or "", "page": p.get("foreign_landing_url") or "", "licence": p["license"].upper(), "from": p["source"], "place": "openverse", **_real(p)} for p in good]


def search(words):
    """What the places have, in turn. One that doesn't answer is left out; what was asked before isn't asked again for a month."""
    rows, known = [], {k: v for k, v in read_json(FOUND, {}).items() if time.time() - v["at"] < (1 if "_pixabay" in k else 30) * 86400}
    for place in (_pexels, _pixabay, _openverse):
        name, closed = f"{place.__name__} {words}", f"closed {place.__name__}"
        try:
            if name not in known and time.time() > known.get(closed, {}).get("until", 0):
                got = place(words)
                if got or place is _openverse:
                    known[name] = {"at": time.time(), "rows": got}
                    write_json(FOUND, dict(list(known.items())[-200:]))
            rows.append(known.get(name, {}).get("rows", []))
        except (OSError, urllib.error.URLError, ValueError, KeyError) as why:
            log(f"PHOTOS {place.__name__}: {type(why).__name__} {getattr(why, 'code', '')}")
            if getattr(why, "code", 0) == 429:  # Openverse: ten searches a day without an account. Not asked again before it says so
                pause = why.headers.get("Retry-After", "")
                known[closed] = {"at": time.time(), "until": time.time() + (int(pause) if pause.isdigit() else 3600), "rows": []}
                write_json(FOUND, known)
            rows.append([])
    taken, found = set(read_json(USED, [])), []
    for n in range(max(map(len, rows), default=0)):
        found += [r[n] for r in rows if n < len(r)]
    return [p for p in found if p["id"] not in taken]


def _program(code, *args):
    return subprocess.run(["/usr/bin/python3", "-I", "-c", code, *args], capture_output=True, text=True, timeout=60)


def closest(good, spot):
    """The rule of the user (27 December): "if both have it u check the closest size to where u wanna put it", and both always have it. When one doesn't answer, what the other has is taken.
    `good` = the photos that fit, the best first. From each place its best one; Pexels cuts to the size that is asked for, so there it is what would arrive."""
    first = list({one["place"]: one for one in reversed(good)}.values())
    arrives = lambda p: min(p["width"], spot[0]) if p["place"] == "pexels" else p["width"]  # noqa: E731
    shape = lambda p: abs(p["width"] / max(p["height"], 1) - spot[0] / spot[1]) * 100  # noqa: E731
    return min(first, key=lambda p: (abs(arrives(p) - spot[0]), shape(p)), default=None)


def _best(rows, words, about, at, spot):
    """He looks at all of them on one sheet and names those that fit; which of them it is, the size decides. None: no one fits."""
    files, shown = [], []
    for n, one in enumerate(rows[:SHOWN + 3]):
        try:
            with open(f"{at}/{n}", "wb") as f:
                f.write(_get(one["small"], 3_000_000))
        except (OSError, urllib.error.URLError):
            continue
        if not _program(_SHEET, f"{at}/try.jpg", f"{at}/{n}").returncode:
            files.append(f"{at}/{n}")
            shown.append(one)
        if len(shown) == SHOWN:
            break
    if not shown or _program(_SHEET, f"{at}/sheet.jpg", *files).returncode:
        return None
    with open(f"{at}/sheet.jpg", "rb") as f:
        picture = base64.b64encode(f.read()).decode()
    got = llm.form([{"role": "user", "content": [{"type": "text", "text": f"""{len(shown)} photos, each with its number above it. One of them goes on a website, large, some words may stand on it. The site: {about[:300]}
Wanted: "{words}".
good = the numbers of those that show this and look like the work of a good photographer, the best first: sharp, calm, good light, of today. Not: another subject, a toy, an old or yellowed photo, a drawing, written words, a logo or watermark, a face looking into the camera, something broken or dirty that a customer would not like. Empty when none of them is good enough."""},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{picture}"}}]}],
        {"type": "object", "additionalProperties": False, "required": ["sees", "good"], "properties": {"sees": {"type": "string", "maxLength": 400}, "good": {"type": "array", "maxItems": SHOWN, "items": {"type": "integer", "minimum": 1, "maximum": len(shown)}}}}, 300)
    return closest([shown[n - 1] for n in dict.fromkeys(got["good"])], spot)


def _middle(at):
    """object-position that brings a point of the photo into the MIDDLE of its box, when about two fifths of the photo are seen: 25% itself would only line up two quarters."""
    return min(100, max(0, round((at - 20) / 0.6 / 5) * 5))


def focus(path):
    """What must stay in sight when the photo is cut to its place, as a class. The first one on a wide page lost the head of the mechanic (27 December)."""
    with tempfile.TemporaryDirectory(prefix="jarvis-photo-") as at:
        if _program("import sys; from PIL import Image; one = Image.open(sys.argv[1]).convert('RGB'); one.thumbnail((640, 640)); one.save(sys.argv[2], 'JPEG')", path, f"{at}/small.jpg").returncode:
            return "object-center"
        with open(f"{at}/small.jpg", "rb") as f:
            picture = base64.b64encode(f.read()).decode()
    part = {"type": "integer", "minimum": 0, "maximum": 100}
    got = llm.form([{"role": "user", "content": [{"type": "text", "text": "This photo will be cut to a wide low strip and to other shapes. What must never be cut off? With a person: the MIDDLE of the head. Else the middle of the main thing. what = its name; across = percent from the left edge, down = percent from the top edge."},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{picture}"}}]}], {"type": "object", "additionalProperties": False, "required": ["what", "across", "down"], "properties": {"what": {"type": "string", "maxLength": 60}, "across": part, "down": part}}, 100)
    return f"object-[{_middle(got['across'])}%_{_middle(got['down'])}%]"


def fill(folder, searches, about, name="", tell=lambda what: None, spots=()):
    """Gets every photo that isn't there yet. What was not found comes back. `spots` = (width, height) of the place on the page, for each search."""
    missing, credits = [], read_json(f"{folder}/public/pictures/credits.json", [])
    for n, wanted in enumerate(searches):
        spot = spots[n] if n < len(spots) else (1200, 800)
        target = f"{folder}/public/pictures/{slug(wanted)}.webp"
        if os.path.exists(target):
            continue
        words, got = general(wanted, name), None
        with tempfile.TemporaryDirectory(prefix="jarvis-photo-") as at:
            for ask in dict.fromkeys(filter(None, (words, " ".join(words.split()[:2])))):  # too many words find nothing
                if not (one := _best(search(ask), wanted, about, at, spot)):
                    continue
                try:
                    with open(f"{at}/big", "wb") as f:
                        f.write(_get(one["big"].replace("w=1920", f"w={max(spot[0], 1000)}"), BIGGEST))
                except (OSError, urllib.error.URLError) as why:
                    tell(f"PHOTO {ask}: {why}")
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                done = _program(_ANEW, f"{at}/big", target)
                if not done.returncode:
                    got = one
                    tell(f"PHOTO {wanted}: {one['from']} {one['page']} {done.stdout.strip()}")
                    break
        if not got:
            tell(f"PHOTO {wanted}: nothing good found")
            missing.append(wanted)
            continue
        credits.append({"picture": f"{slug(wanted)}.webp", **{k: got[k] for k in ("by", "from", "licence", "page")}, "focus": focus(target)})
        write_json(f"{folder}/public/pictures/credits.json", credits)
        write_json(USED, [*read_json(USED, []), got["id"]][-500:])  # no site gets the photo of another one
    return missing


def choose(said, page, code, about, most=3):
    """Which photos and icons one page needs: {"photos": [{"search", "width", "height"}], "icons": [...]}. Empty when it needs none."""
    size = {"type": "integer", "minimum": 200, "maximum": 1920}
    return llm.form([{"role": "user", "content": f"""A page of a website is about to be changed. The order: "{said}"
The site: {about[:600]}
The page: {page}

{code[:9000]}

photos = the photos this page needs to do what he said, at most {most}: every <Drawing> on it becomes one. None when a page is better without (a table, a form for work). search = what a photographer would call it, 2 or 3 plain English words, a real scene of this trade ("mechanic car engine"), never the name of the site. width, height = the size of its place on a wide screen, in pixels.
icons = small signs he asks for, 1 or 2 plain words each ("clock"). Mostly none."""}],
        {"type": "object", "additionalProperties": False, "required": ["photos", "icons"], "properties": {
            "photos": {"type": "array", "maxItems": most, "items": {"type": "object", "additionalProperties": False, "required": ["search", "width", "height"], "properties": {"search": {"type": "string", "maxLength": 50}, "width": size, "height": size}}},
            "icons": {"type": "array", "maxItems": 6, "items": {"type": "string", "maxLength": 30}}}}, 500)


def get(folder, wanted, icons, about, name, tell=lambda what: None):
    """All of them. What was not found comes back in words."""
    missing = fill(folder, [p["search"] for p in wanted], about, name, tell, [(p["width"], p["height"]) for p in wanted])
    return [*(f'a photo of "{m}"' for m in missing), *(f'an icon "{i}"' for i in icons if not icon(folder, i, name))]


def _names(folder, kind, end):
    at = f"{folder}/public/{kind}"
    return sorted(n for n in os.listdir(at) if n.endswith(end)) if os.path.isdir(at) else []


def there(folder):
    """For the coder: what lies ready and how it is shown."""
    photos, icons = [n[:-5] for n in _names(folder, "pictures", ".webp")], [n[:-4] for n in _names(folder, "icons", ".svg")]
    middle = {c["picture"]: c.get("focus", "object-center") for c in read_json(f"{folder}/public/pictures/credits.json", [])}
    photos = [f'{n} (focus="{middle.get(n + ".webp", "object-center")}")' for n in photos]
    return (f"Photos: <Photo name=\"...\" label={{t('...')}} focus=\"...\" className=\"...\" /> from '@/components/site/photo'; it fills the size you give it, behind words `absolute inset-0 -z-10` with a nearly closed ground over it. `focus` as it stands here keeps the head or the main thing in sight. There are: {', '.join(photos)}\n" if photos else "") \
        + (f"Icons: <Icon name=\"...\" className=\"size-6\" /> from '@/components/site/icon'. There are: {', '.join(icons)}\n" if icons else "") \
        + "Only these. Where none fits: a plain ground (bg-dark or bg-surface), never a drawing, never an <svg> of your own.\n\n"


def new(job):
    return [r for r in job.changes() if r.startswith(("public/pictures/", "public/icons/")) and not r.endswith(".json")]


def tidy(folder, before):
    """What came new and no page shows goes out again."""
    code = "\n".join(read(os.path.join(base, n)) for base, dirs, names in os.walk(folder) if not re.search(r"node_modules|\.next|\.trial|/public", base) for n in names if n.endswith((".tsx", ".ts")))
    for kind, end in (("pictures", ".webp"), ("icons", ".svg")):
        for n in _names(folder, kind, end):
            if f"public/{kind}/{n}" not in before and not re.search(rf"['\"`]{re.escape(n.removesuffix(end))}['\"`]", code):
                os.remove(f"{folder}/public/{kind}/{n}")
    for part in ("photo", "icon"):
        rel = f"components/site/{part}.tsx"
        if rel not in before and f"/{part}'" not in code and os.path.exists(f"{folder}/{rel}"):
            os.remove(f"{folder}/{rel}")
    path = f"{folder}/public/pictures/credits.json"
    if os.path.exists(path):
        write_json(path, [c for c in read_json(path, []) if os.path.exists(f"{folder}/public/pictures/{c['picture']}")])


# ---- icons ----
_SHAPES = {"svg", "g", "path", "circle", "rect", "line", "polyline", "polygon", "ellipse"}
_LOOKS = {"viewBox", "width", "height", "d", "cx", "cy", "r", "rx", "ry", "x", "y", "x1", "x2", "y1", "y2", "points", "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "fill-rule", "clip-rule", "opacity", "transform"}


def clean_svg(text):
    """Only shapes: an SVG can hold programs and links. "" when there is more in it."""
    if len(text) > 60_000 or re.search(r"<!|<\?|&(?!amp;|lt;|gt;)", text):
        return ""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return ""
    for one in root.iter():
        kind = one.tag.removeprefix("{http://www.w3.org/2000/svg}")
        if kind not in _SHAPES or any(k not in _LOOKS or re.search(r"url\(|:|javascript", v, re.I) for k, v in one.attrib.items()):
            return ""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    return ET.tostring(root, encoding="unicode")


def icon(folder, words, name=""):
    """One icon, or False. The page shows it with <Icon name>, in the colour of the text around it."""
    target, ask = f"{folder}/public/icons/{slug(words)}.svg", general(words, name)
    if os.path.exists(target):
        return True
    try:
        for some in dict.fromkeys(filter(None, (ask, ask.split()[-1] if ask else ""))):
            for full in json.loads(_get("https://api.iconify.design/search?" + urllib.parse.urlencode({"query": some, "limit": 32, "prefixes": "tabler,ph,material-symbols"}))).get("icons", [])[:5]:
                kind, _, which = full.partition(":")
                if re.fullmatch(r"[a-z-]+", kind) and re.fullmatch(r"[a-z0-9-]+", which) and (svg := clean_svg(_get(f"https://api.iconify.design/{kind}/{which}.svg").decode("utf-8", "replace"))):
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with open(target, "w", encoding="utf-8") as f:
                        f.write(svg + "\n")
                    return True
    except (OSError, urllib.error.URLError, ValueError) as why:
        log(f"ICON: {type(why).__name__}")
    return False
