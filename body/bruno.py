"""What he saved in Bruno: the requests of a project, and above all its login.

Bruno keeps the cookies of a session for itself (locked, and mostly gone when it closes), so the saved Login request is sent once more instead and Jarvis gets a session of his own.
What stands in such a request can be a password: only code handles it. `shown()` is all the model, the window and the log ever see. Bruno's own files are only read.
"""
import copy
import glob
import json
import os
import re

import yaml

from .common import SETTINGS, flat, read

SECRET = re.compile(r"pass(?:word|wd|code)?|pwd|secret|token|jwt|otp|api_?-?key|cookie|authorization|\bpin\b", re.I)
SAVED = "[saved]"
_LOGIN = re.compile(r"\b(?:log|sign)[ _-]?in\b", re.I)


def _yaml(path):
    try:
        got = yaml.safe_load(read(path))
    except yaml.YAMLError:
        return {}
    return got if isinstance(got, dict) else {}


def _values(rows):
    return {str(r["name"]): str(r.get("value", "")) for r in rows or () if isinstance(r, dict) and r.get("name") and not r.get("disabled") and not isinstance(r.get("value"), (dict, list))}


def requests(project):
    """[{"name", "verb", "path", "query", "body"}] of the collections that carry the name of the project, the ones saved last first."""
    out = []
    for home in glob.glob(f"{glob.escape(os.path.expanduser(SETTINGS['bruno']))}/*/"):
        top = _yaml(f"{home}opencollection.yml")
        name = str((top.get("info") or {}).get("name") or os.path.basename(home.rstrip("/")))
        if flat(re.sub(r"\W*\d+\W*$", "", name)) != flat(project):  # "Dor (1)" is Dor too
            continue
        known = _values((top.get("request") or {}).get("variables"))
        for more in glob.glob(f"{glob.escape(home)}environments/*.yml"):
            known.update(_values(_yaml(more).get("variables")))
        for path in glob.glob(f"{glob.escape(home)}**/*.yml", recursive=True):
            row, http = _yaml(path), (_yaml(path).get("http") or {})
            if not http.get("url"):
                continue
            mine = {**known, **_values((row.get("request") or {}).get("variables")), **_values((row.get("runtime") or {}).get("variables")), **_values(p for p in http.get("params") or () if p.get("type") == "path")}
            fill = lambda text, mine=mine: re.sub(r"\{\{\s*([\w.-]+)\s*\}\}", lambda m: mine.get(m[1], m[0]), text)  # noqa: E731
            url, _, query = re.sub(r"^\{\{\s*[\w.-]+\s*\}\}|^\w+://[^/?]+", "", fill(str(http["url"]))).partition("?")  # the address may stand in a variable, also with a part like /api
            out.append({"name": str((row.get("info") or {}).get("name") or ""), "verb": str(http.get("method", "GET")).upper(), "path": url, "query": dict(p.split("=", 1) for p in query.split("&") if "=" in p),
                        "body": _body(http.get("body"), fill), "at": os.path.getmtime(path)})
    return sorted(out, key=lambda r: -r["at"])


def _body(body, fill):
    data = (body or {}).get("data") if isinstance(body, dict) else None
    if isinstance(data, list):  # a form: name and value
        return {k: fill(v) for k, v in _values(data).items()}
    try:
        return json.loads(fill(data)) if data else None
    except (TypeError, ValueError):
        return None


def fits(path, route):
    """Is /queues/12 an address of /queues/:id? Express doesn't look at capitals."""
    a, b = ([p for p in x.lower().split("/") if p] for x in (path, route))
    return len(a) == len(b) and all(y.startswith(":") or x == y for x, y in zip(a, b))


def saved(project, verb, route):
    """The request to this endpoint that he saved last, or None."""
    return next((r for r in requests(project) if r["verb"] == verb and fits(r["path"], route)), None)


def login(project, routes, said=""):
    """(the endpoint, his saved request) that logs in, or None. With several logins the one whose name he says ("as an employee"), else the one saved last."""
    found = [(route, r) for r in requests(project) if r["body"] and (_LOGIN.search(r["name"]) or _LOGIN.search(r["path"].split("/")[-1])) for route in routes if route["verb"] == r["verb"] and fits(r["path"], route["path"])]
    words = {w for w in re.findall(r"[a-z]{4,}", said.lower())}
    return max(found, key=lambda f: len(words & {w for w in re.findall(r"[a-z]{4,}", f[1]["name"].lower())} - {"login"}), default=None)


def shown(value, key="", hidden=SAVED):
    """The same without what is secret."""
    if isinstance(value, dict):
        return {k: shown(v, str(k), hidden) for k, v in value.items()}
    if isinstance(value, list):
        return [shown(v, key, hidden) for v in value]
    return hidden if value not in (None, "", True, False) and SECRET.search(key) else value


def restored(value, saved_, key=None):
    """[saved] becomes what he saved again, just before it is sent."""
    if isinstance(value, dict):
        return {k: restored(v, saved_.get(k) if isinstance(saved_, dict) else None, k) for k, v in value.items()}
    if isinstance(value, list):
        return [restored(v, saved_[n] if isinstance(saved_, list) and n < len(saved_) else None) for n, v in enumerate(value)]
    return copy.deepcopy(saved_) if value == SAVED and saved_ is not None else value
