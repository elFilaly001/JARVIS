"""What code decides about a new site: its plan, its look, its texts in other languages, and whether the files keep to the rules. The writer, designer and coder do the rest.

    plan(said, answers, tell)       what is asked for, as a form: name, pages, things, rules, and what he must be asked
    set_up(plan, folder)            the fixed base with its packages; Refused says why not
    brief_problem / design_problem / code_problem (folder, ...)    "" or what is wrong, in words for the one who made it
    dress(folder)                   app/globals.css, app/fonts.ts and the pictures from design.json
    translate(folder)               fr.json and ar.json from en.json: only what is new or changed
"""
import colorsys
import hashlib
import json
import os
import re
import shutil
import subprocess

from body.common import STATE, read, read_json, write_json
from brain import llm

from .cage import SETTINGS
from .job import Refused

HERE = os.path.dirname(os.path.abspath(__file__))
START, PICTURES, USED = f"{HERE}/start/next", f"{HERE}/pictures", f"{STATE}/designs.json"
NAMES = {"en": "English", "fr": "French", "ar": "Arabic"}
FONTS = {"public-sans": "100 900", "schibsted-grotesk": "400 900", "bricolage-grotesque": "200 800", "big-shoulders-display": "100 900", "anton": "400"}  # the weights in each file
_TEXT = {"type": "string", "maxLength": 200}
_FORM = {"type": "object", "additionalProperties": False, "required": ["name", "business", "login", "pages", "things", "rules", "parts", "languages", "ask", "say"], "properties": {
    "name": {"type": "string", "pattern": "^[a-z][a-z0-9-]{1,38}$"}, "business": _TEXT, "login": {"type": "boolean"},
    "pages": {"type": "array", "minItems": 1, "maxItems": 9, "items": {"type": "object", "additionalProperties": False, "required": ["path", "does", "who"], "properties": {
        "path": {"type": "string", "pattern": "^/([a-z][a-z0-9-]*(/([a-z][a-z0-9-]*|\\[id\\]))*)?$"}, "does": _TEXT, "who": {"enum": ["everyone", "account", "admin"]}}}},
    "things": {"type": "array", "maxItems": 5, "items": {"type": "object", "additionalProperties": False, "required": ["table", "fields"], "properties": {
        "table": {"type": "string", "pattern": "^[a-z][a-z_]{1,30}$"}, "fields": {"type": "array", "minItems": 1, "maxItems": 12, "items": {"type": "string", "pattern": "^[a-z][a-z_]{0,30}$"}}}}},
    "rules": {"type": "array", "maxItems": 6, "items": {"type": "object", "additionalProperties": False, "required": ["say", "table", "once"], "properties": {
        "say": _TEXT, "table": {"type": "string", "maxLength": 30}, "once": {"type": "array", "maxItems": 4, "items": {"type": "string", "pattern": "^[a-z][a-z_]{0,30}$"}}}}},
    "parts": {"type": "array", "maxItems": 4, "items": {"enum": list(SETTINGS["packages"])}},
    "languages": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"enum": list(NAMES)}},
    "ask": {"type": "array", "maxItems": 2, "items": _TEXT}, "say": {"type": "string", "maxLength": 330}}}
_PLAN = """You plan a website with the man who wants it. Fill in the form. It is built with Next.js and a small database.
name = the folder: lower case with dashes, from the name he gave, else from the business ("garage").
business = what it is for, in one sentence, with everything he said about it.
login = true only when visitors need an account of their own, or the owner must see or change data on the site. A booking or an order without an account is fine when he did not ask for accounts; then the owner still needs login to see them.
pages = what this business needs and nothing more: the home page "/", then usually 2 to 5 others. With login: "/login" and "/register" (everyone). The page where the owner sees what came in: who = admin. What belongs to one visitor: who = account.
things = what is kept, each a table (plural) with its columns. id is always there, leave it out. A row that belongs to a visitor has account_id. Never passwords, card numbers or payments. The accounts are there already: leave them out.
rules = what must always be true, in his words or because it goes without saying (a time can't be booked twice). once = the columns that may be there only once TOGETHER, exactly as named in things; empty when it is another kind of rule.
parts = only what is really needed from the list.
languages = en, fr and ar, unless he says otherwise. The first one is the main one.
ask = only what you can't work out and what would make it a different site (does he want visitors to have accounts?). Usually nothing. Never ask for facts like the address or prices: they become gaps he fills in.
say = the plan for his ear, one or two short sentences: which pages, and the most important rule. No technical words, no list of files."""


def plan(said, tell=lambda what: None, more=""):
    got = llm.form([{"role": "system", "content": _PLAN}, {"role": "user", "content": f'He said: "{said}"' + (f"\n\n{more}" if more else "")}], _FORM, 1800, tell)
    tables = {t["table"]: set(t["fields"]) | {"id"} for t in got["things"]}
    for rule in got["rules"]:  # a rule about a column that isn't there can't be tried
        rule["once"] = [f for f in rule["once"] if f in tables.get(rule["table"], ())]
    if "/" not in [p["path"] for p in got["pages"]]:
        got["pages"].insert(0, {"path": "/", "does": "The first page", "who": "everyone"})
    if got["login"] or any(p["who"] != "everyone" for p in got["pages"]):
        got["login"] = True
        got["pages"] += [{"path": p, "does": d, "who": "everyone"} for p, d in (("/login", "Log in"), ("/register", "Make an account")) if p not in [x["path"] for x in got["pages"]]]
    got["languages"] = list(dict.fromkeys(got["languages"]))
    return got


# ---- the fixed base ----
def fixed():
    """The files nobody but Jarvis changes."""
    yours = {"components/site/header.tsx", "components/site/footer.tsx", "messages/en.json", "app/[locale]/page.tsx", "app/[locale]/not-found.tsx"}
    return [r for r in (os.path.relpath(os.path.join(b, n), START) for b, _, names in os.walk(START) for n in names) if r not in yours and not r.startswith("messages/")]


def install(folder):
    """The packages of package.json, only from what is on this computer: nothing is downloaded, and no package runs a program of its own."""
    done = subprocess.run(["pnpm", "install", "--offline", "--ignore-scripts", "--package-import-method=copy"], cwd=folder, capture_output=True, text=True, timeout=300, env={**os.environ, "CI": "1", "NO_COLOR": "1"})
    if done.returncode:
        missing = re.search(r"(?:Failed to resolve|No matching version|ERR_PNPM_NO_OFFLINE_\w+)[^\n]*", done.stdout + done.stderr)
        raise Refused(f"a package isn't on this computer yet: {missing[0][:160] if missing else (done.stdout + done.stderr).strip()[-200:]}")


def set_up(asked, folder):
    shutil.copytree(START, folder)
    package = read_json(f"{folder}/package.json", {})
    package["name"] = asked["name"]
    for part in asked["parts"]:
        package["dependencies"].update(SETTINGS["packages"][part])
    package["dependencies"] = dict(sorted(package["dependencies"].items()))
    _json(f"{folder}/package.json", package)
    _json(f"{folder}/plan.json", {k: v for k, v in asked.items() if k not in ("ask", "say")})
    languages = asked["languages"]
    path = f"{folder}/i18n/routing.ts"
    _write(path, read(path).replace("['en', 'fr', 'ar']", "[" + ", ".join(f"'{x}'" for x in languages) + "]").replace("defaultLocale: 'en'", f"defaultLocale: '{languages[0]}'"))
    if not asked["login"]:  # a site without accounts has no dead code for them
        for rel in ("lib/accounts.ts", "lib/account-actions.ts", "lib/account-state.ts", "scripts/make-admin.mjs"):
            os.remove(f"{folder}/{rel}")
        for language in NAMES:
            _json(f"{folder}/messages/{language}.json", {k: v for k, v in read_json(f"{folder}/messages/{language}.json", {}).items() if k != "account"})
    for language in set(NAMES) - set(languages) - {"en"}:
        os.remove(f"{folder}/messages/{language}.json")
    _json(f"{folder}/{MARKS}", {k: _mark(t) for k, t in _texts(read_json(f"{START}/messages/en.json", {})).items()})  # these are translated already
    dress(folder, {"fonts": {"title": "public-sans", "text": "public-sans", "weight": 600}, "corners": {"box": "0.25rem", "button": "0.25rem"}, "pictures": [],
                   "colours": {"paper": "#ffffff", "surface": "#ffffff", "ink": "#111111", "quiet": "#555555", "line": "#dddddd", "accent": "#1f4d3a", "onAccent": "#ffffff", "dark": "#111111", "onDark": "#ffffff"}})
    install(folder)


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _json(path, data):
    _write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


# ---- the writer ----
def _texts(messages):
    return {f"{group}.{key}": text for group, rows in messages.items() if isinstance(rows, dict) for key, text in rows.items()}


def brief_problem(folder, said):
    """Is the brief whole, are the texts in order, and is no fact made up?"""
    asked, brief = read_json(f"{folder}/plan.json", {}), read(f"{folder}/brief.md")
    if missing := [h for h in ("Who it is for", "Pages", "Data", "Rules", "Open") if f"## {h}" not in brief]:
        return f"brief.md has no heading ## {missing[0]}"
    if len(brief) > 7000:
        return "brief.md is too long: one screen, at most 7000 letters"
    try:
        with open(f"{folder}/messages/en.json", encoding="utf-8") as f:
            messages = json.load(f)
    except (OSError, ValueError) as problem:
        return f"messages/en.json can't be read: {problem}"
    if bad := next((g for g, rows in messages.items() if not isinstance(rows, dict) or not all(isinstance(t, str) for t in rows.values())), None):
        return f'messages/en.json, "{bad}": only two levels, a group with texts in it'
    before = read_json(f"{START}/messages/en.json", {})
    if gone := [k for k in _texts({g: before[g] for g in (["site", "account"] if asked.get("login") else ["site"])}) if k not in _texts(messages)]:
        return f"the text {gone[0]} was taken out of messages/en.json, it is needed: put it back"
    if messages["site"]["name"] == "New site" or not messages["site"]["description"]:
        return "site.name and site.description in messages/en.json are not written yet"
    if len(messages) < len([p for p in asked["pages"] if p["path"] not in ("/login", "/register")]) + 1:
        return "messages/en.json has too few groups: every page of plan.json needs its texts"
    known = said.lower() + json.dumps(asked).lower()
    for key, text in _texts(messages).items():
        if key.startswith("account.") or key.startswith("site.") and key not in ("site.name", "site.description"):
            continue
        for what, rx in (("a phone number", r"\+?\d[\d ().-]{7,}\d"), ("a price", r"(?:[$€£]|\b(?:MAD|DH|EUR|USD)\b)\s?\d+|\d+\s?(?:[$€£]|\b(?:MAD|DH|EUR|USD|dirhams?|euros?|dollars?)\b)"), ("a year or a number of years", r"\b(?:since|est\.?|founded in)\s+\d{4}|\b\d+\+?\s+years\b"),
                         ("a number of customers", r"\b\d[\d,.]*\+?\s+(?:happy|satisfied|customers|clients|reviews)\b"), ("opening hours", r"\b\d{1,2}(?::\d\d)?\s?(?:am|pm)\b.{0,12}\b\d{1,2}(?::\d\d)?\s?(?:am|pm)\b"), ("an email address", r"\b[\w.]+@(?!example\.com)[\w-]+\.\w+")):
            if (m := re.search(rx, text, re.I)) and m[0].lower() not in known:
                return f'{key} in messages/en.json holds {what} nobody told you: "{m[0]}". Write a gap in square brackets, and a line under Open in brief.md'
        if m := re.search(r"\b(?:unlock|elevate|seamless\w*|one-stop|got you covered|state-of-the-art|cutting-edge|unleash)\b|!|[\U0001F300-\U0001FAFF]", text, re.I):
            return f'{key} in messages/en.json sounds like an advert ("{m[0]}"). Write what a real business would print'
    return ""


# ---- the designer ----
def _light(colour):
    rgb = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    a, b = sorted((_light(a), _light(b)))
    return (b + 0.05) / (a + 0.05)


def _hue(colour):
    h, _, s = colorsys.rgb_to_hls(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    return h * 360, s


def used():
    """The looks of the last sites, for the designer: he may not make the same one again."""
    return "\n".join(f"- {d['name']}: accent {d['accent']}, titles in {d['title']}, pictures {', '.join(d['pictures'])}. {d['look']}" for d in read_json(USED, [])[-6:])


def design_problem(folder, taste=True):
    """`taste` False: only what would stop the site from being built."""
    asked, design, text = read_json(f"{folder}/plan.json", {}), read_json(f"{folder}/design.json", {}), read(f"{folder}/design.md")
    if not design:
        return "design.json isn't there or can't be read"
    colours, fonts = design.get("colours") or {}, design.get("fonts") or {}
    if wrong := [c for c in ("paper", "surface", "ink", "quiet", "line", "accent", "onAccent", "dark", "onDark") if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(colours.get(c)))]:
        return f"design.json: colours.{wrong[0]} must be a colour like #1f4d3a"
    for a, b, least in (("ink", "paper", 7), ("ink", "surface", 7), ("quiet", "paper", 4.5), ("quiet", "surface", 4.5), ("onAccent", "accent", 4.5), ("onDark", "dark", 7), ("accent", "paper", 3)):
        if (is_ := contrast(colours[a], colours[b])) < least:
            return f"design.json: {a} on {b} has a contrast of {is_:.1f}, it must be {least} or more"
    if fonts.get("title") not in FONTS or fonts.get("text") not in ("public-sans", "schibsted-grotesk", "bricolage-grotesque"):
        return "design.json: fonts.title must be one of the five, fonts.text public-sans, schibsted-grotesk or bricolage-grotesque"
    if not isinstance(fonts.get("weight"), int) or not 400 <= fonts["weight"] <= 700:
        return "design.json: fonts.weight is a number from 400 to 700"
    corners = design.get("corners") or {}
    if not all(re.fullmatch(r"\d*\.?\d+(?:rem|px)|0", str(corners.get(c))) for c in ("box", "button")):
        return 'design.json: corners.box and corners.button are sizes like "0.25rem"'
    pictures = design.get("pictures") or []
    if not pictures or any(not os.path.exists(f"{PICTURES}/{p}.svg") for p in pictures if isinstance(p, str)):
        return "design.json: pictures holds one or more names from your guide"
    if not taste:
        return ""
    hue, strong = _hue(colours["accent"])
    if strong > 0.25 and 255 <= hue <= 320:
        return "design.json: a purple accent is what every machine-made site has. Choose a colour that belongs to this business"
    for old in [d for d in read_json(USED, []) if d["name"] != asked["name"]][-4:]:
        other, was_strong = _hue(old["accent"])
        near = min(abs(hue - other), 360 - abs(hue - other)) < 25 and strong > 0.15 and was_strong > 0.15
        if near and old["title"] == fonts["title"] or pictures[0] == old["pictures"][0]:
            return f"this looks like the site {old['name']} made before: take another first picture, and another accent colour or typeface"
    if missing := [p["path"] for p in asked["pages"] if not re.search(rf"^##+ .*{re.escape(p['path'])}(?=[\s,:)`*]|$)", text, re.M)]:
        return f"design.md has no heading ## {missing[0]}"
    if "## Everywhere" not in text:
        return "design.md has no part ## Everywhere"
    return ""


def dress(folder, design=None):
    """The look, written by code from design.json."""
    design = design or read_json(f"{folder}/design.json", {})
    colours, fonts, corners = design["colours"], design["fonts"], design["corners"]
    rows = [f"  --color-{re.sub(r'[A-Z]', lambda m: '-' + m[0].lower(), k)}: {v};" for k, v in colours.items() if re.fullmatch(r"[a-zA-Z]+", k) and re.fullmatch(r"#[0-9a-fA-F]{6}", str(v))]
    dark = _light(colours["paper"]) < 0.2
    _write(f"{folder}/app/globals.css", "/* The colours, letters and corners of the site. Everything else is Tailwind classes in the components. */\n@import 'tailwindcss';\n@import '@fontsource-variable/noto-sans-arabic';\n\n@theme {\n"
           + "\n".join(rows) + f"\n  --color-bad: {'#ff9c8f' if dark else '#a8261a'};\n  --color-good: {'#8fd6a5' if dark else '#1d6b3a'};\n"
           + "  --font-title: var(--title-face), 'Noto Sans Arabic Variable', system-ui, sans-serif;\n  --font-text: var(--text-face), 'Noto Sans Arabic Variable', system-ui, sans-serif;\n"
           + f"  --font-weight-heading: {fonts['weight']};\n  --radius-box: {corners['box']};\n  --radius-button: {corners['button']};\n}}\n")
    faces = {"title": fonts["title"], "text": fonts["text"]}
    _write(f"{folder}/app/fonts.ts", "import localFont from 'next/font/local'\n\n" + "\n".join(f"const {k} = localFont({{ src: './fonts/{v}.woff2', variable: '--{k}-face', weight: '{FONTS[v]}', display: 'swap' }})" for k, v in faces.items())
           + "\n\n/** The two typefaces, for the <html> of the site. They lie in the site itself: nothing is loaded from others. */\nexport const fonts = `${title.variable} ${text.variable}`\n")
    for name in FONTS:
        for end in (".woff2", "-LICENSE.txt"):
            there = f"{folder}/app/fonts/{name}{end}"
            if name in faces.values():
                shutil.copyfile(f"{START}/app/fonts/{name}{end}", there)
            elif os.path.exists(there):
                os.remove(there)
    os.makedirs(f"{folder}/public/pictures", exist_ok=True)
    for name in design["pictures"]:
        for end in (".svg", "-colour.svg"):
            shutil.copyfile(f"{PICTURES}/{name}{end}", f"{folder}/public/pictures/{name}{end}")


def remember(folder):
    design, asked = read_json(f"{folder}/design.json", {}), read_json(f"{folder}/plan.json", {})
    write_json(USED, [*(d for d in read_json(USED, []) if d["name"] != asked["name"]), {"name": asked["name"], "accent": design["colours"]["accent"], "title": design["fonts"]["title"], "pictures": design["pictures"], "look": str(design.get("look", ""))[:150]}])


# ---- the coder ----
_COLOURS = "slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose"
_RULES = [
    (r"<style\b|@apply\b", "holds CSS of its own: Tailwind classes in the component only"),
    (r"\bstyle=\{\{", "uses style={{...}}: write Tailwind classes"),
    (r"\bbackdrop-blur|\bblur-(?:2xl|3xl|\[)|\bbg-clip-text\b|\banimate-(?:bounce|ping|pulse)\b|\bshadow-\w+-\d{3}\b", "has a glow, frosted glass, gradient text or a blinking part: the owner hates that"),
    (rf"\b(?:bg|text|border|from|to|via|ring|fill|stroke|outline|divide|accent)-(?:{_COLOURS})-\d{{2,3}}\b|\b(?:bg|text|border|from|to|via)-\[#", "uses a colour that is not in the theme: bg-paper, bg-surface, bg-accent, bg-dark, text-ink, text-quiet, text-bad, border-line"),
    (r"(?<![\w-])-?(?:ml|mr|pl|pr|left|right|border-l|border-r|rounded-l|rounded-r)-(?=[\w\[])|\btext-(?:left|right)\b", "uses left or right, that is wrong in Arabic: ms- me- ps- pe- start- end- text-start"),
    (r"from ['\"]next/link['\"]|\{[^}]*\b(?:redirect|useRouter|usePathname)\b[^}]*\} from ['\"]next/navigation['\"]", "takes Link, redirect, useRouter or usePathname from Next.js: take them from '@/i18n/navigation', they keep the language"),
    (r"(?<![\w.])fetch\(", "uses fetch: server components read lib/data directly, and a request from the browser uses axios"),
    (r"@ts-(?:ignore|nocheck|expect-error)|:\s*any\b|\bas any\b", "hides an error with any or @ts-ignore: repair its cause"),
    (r"\b(?:placeholder|aria-label|alt|title)=\"[A-Za-z][^\"]*[a-z]{2}[^\"]*\"", "has a text in the code (an attribute): put it in messages/en.json"),
    (r"\bt\([^()\n]*:\s*(?:''|\"\")", "shows a text with an empty gap in it: give the real value, or a text without that gap"),
    (r"\bchild_process\b|\beval\(|new Function\(|dangerouslySetInnerHTML", "uses something dangerous: find another way"),
]
_WORDS = re.compile(r">\s*([A-Z][a-z]+(?:[ ,.'’:;-]+[\w’']+)*[.?:]?|[A-Za-z][a-z]+(?: [a-z’']+)+[.?:]?)\s*<")


def code_problem(folder, only=None):
    """What the compiler can't see: rules of the project and the owner's taste. The first few, with file and line."""
    keep, found = set(fixed()), []
    for base, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".next", ".trial") and os.path.join(base, d) != os.path.join(folder, "data")]
        for name in names:
            rel = os.path.relpath(os.path.join(base, name), folder)
            if rel in keep or rel.startswith(".") or only and rel not in only:
                continue
            if rel.endswith((".css", ".scss")) and rel != "app/globals.css":
                found.append(f"{rel}: no style sheets, only Tailwind classes")
            if not rel.endswith((".ts", ".tsx")) or rel.endswith(".test.ts"):
                continue
            text = re.sub(r"/\*.*?\*/|(?<![:'\"])//[^\n]*", lambda m: "\n" * m[0].count("\n"), read(os.path.join(folder, rel)), flags=re.S)
            for rx, say in _RULES:
                if m := re.search(rx, text):
                    found.append(f"{rel}, line {text[:m.start()].count(chr(10)) + 1}: {say}. It says: {m[0].strip()[:60]}")
            if rel.endswith(".tsx"):
                if m := _WORDS.search(text):
                    found.append(f'{rel}, line {text[:m.start()].count(chr(10)) + 1}: the text "{m[1][:50]}" stands in the code: put it in messages/en.json and use t(...)')
                if (at := text.find("<h1")) > 0 and "text-center" in text[max(0, at - 500):at + 150] and not re.search(r"login|register|not-found", rel):
                    found.append(f"{rel}: the title stands in the centre. The owner never wants that: put the words at the start")
            if text.lstrip().startswith(("'use server'", '"use server"')) and (m := re.search(r"export (?:const|function|class|let)\b", text)):
                found.append(f"{rel}: a file with 'use server' may export only async functions. It says: {m[0]}")
            if not text.lstrip().startswith(("'use client'", '"use client"')):  # the compiler accepts it, and Next.js breaks with "a bug in React"
                for one in re.finditer(r"\basync function ([A-Z]\w*)[\s\S]*?(?=\n(?:export |async |function |const )|\Z)", text):
                    if hook := re.search(r"\b(useTranslations|useFormatter|useLocale)\(", one[0]):
                        name = {"useTranslations": "getTranslations", "useFormatter": "getFormatter", "useLocale": "getLocale"}[hook[1]]
                        found.append(f"{rel}: {one[1]} is async, and there {hook[1]} makes every page crash. Write await {name}(...) from 'next-intl/server'")
            for page in re.finditer(r"grid-cols-3\b", text):
                near = text[page.start():page.start() + 900]
                if len(re.findall(r"rounded-box", near)) >= 3:
                    found.append(f"{rel}: three equal boxes in a row. Make the parts different from each other")
                    break
    return "\n".join(found[:8])


# ---- the other languages ----
MARKS = "messages/.translated.json"
_GAPS = re.compile(r"\{(\w+)")


def _mark(text):
    return hashlib.md5(text.encode()).hexdigest()


def translate(folder, tell=lambda what: None):
    """Every text in the other languages. Only what is new or was changed goes to the model. Returns the names of texts it could not do."""
    source, left = read_json(f"{folder}/messages/en.json", {}), []
    was = read_json(f"{folder}/{MARKS}", {})  # what each text said when it was translated
    for language in [x for x in read_json(f"{folder}/plan.json", read_json(f"{folder}/docs/plan.json", {})).get("languages", []) if x != "en"]:
        path = f"{folder}/messages/{language}.json"
        have, out = read_json(path, {}), {}
        for group, rows in source.items():
            done = {k: t for k, t in (have.get(group) or {}).items() if k in rows and was.get(f"{group}.{k}") == _mark(rows[k])}
            todo = [k for k in rows if k not in done]
            for i in range(0, len(todo), 25):
                part = todo[i:i + 25]
                tell(f"translating {group} into {NAMES[language]}")
                form = {"type": "object", "additionalProperties": False, "required": part, "properties": {k: {"type": "string", "maxLength": max(80, len(rows[k]) * 3)} for k in part}}
                got = llm.form([{"role": "system", "content": f"Translate the texts of a website into {NAMES[language]}, the way a real business there would write them, not word for word. Buttons and labels stay short. What stands in {{braces}} stays exactly as it is; [gaps in square brackets] are translated and keep their brackets. Names of the business stay."},
                                {"role": "user", "content": f"The website: {source['site']['name']}. {source['site']['description']}\n\n" + json.dumps({k: rows[k] for k in part}, ensure_ascii=False, indent=1)}], form, 4000, tell)
                for k in part:
                    good = got[k].strip() and sorted(_GAPS.findall(got[k])) == sorted(_GAPS.findall(rows[k]))
                    done[k] = got[k].strip() if good else rows[k]
                    if not good:
                        left.append(f"{language} {group}.{k}")
            out[group] = {k: done[k] for k in rows}
        _json(path, out)
    _json(f"{folder}/{MARKS}", {k: _mark(t) for k, t in _texts(source).items()})
    return left
