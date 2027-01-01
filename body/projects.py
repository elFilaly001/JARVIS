"""His projects: opening, starting and stopping them, their packages, database and Docker containers.

The lines he may type are the constants in LINES; the folders come from the project list and from docker: in settings.yaml. The database container goes first,
then the back end, then the front end (Next.js takes another port when its own is busy, a back end can't). Docker is never started in the background.
"""
import contextlib
import glob
import json
import os
import re
import subprocess
import time

from . import apps, files, vscode
from .common import No, SETTINGS, asks, does, listed, log, projects, read_json, run, until, write_json, STATE, making

LINES = {"back": "pnpm run start:dev", "front": "pnpm run dev", "install": "pnpm install", "studio": "pnpm exec prisma studio", "migrate": "pnpm exec prisma migrate dev --name update",
         "reset": "pnpm exec prisma migrate reset --force && pnpm exec prisma migrate dev --name update"}  # reset alone leaves a database without tables when the project has no migrations yet
_COMPOSE = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")
DOCKER = {name: os.path.realpath(os.path.expanduser(folder)) for name, folder in SETTINGS["docker"].items()}


def pick(name):
    """(name, folder) of the project he means: the one named, or the one in front of him in VS Code."""
    name = name if name and name != "current" else vscode.current()
    if name in making and name not in projects():
        raise No(f"The {name.replace('-', ' ')} website isn't finished yet. I'll tell you when it is.")
    if name not in projects():
        raise No("Which project?")
    return name, projects()[name]


def parts(folder):
    """{"back": folder, "front": folder} of what can be started. Only package.json is read. The back end of a site may stand beside it: <site>-back."""
    found = {}
    beside = f"{folder.rstrip('/')}-back"
    for here in [folder] + [os.path.join(folder, d) for d in sorted(os.listdir(folder)) if d[0] != "." and d != "node_modules"] + [beside]:
        pack = read_json(os.path.join(here, "package.json"), {})
        needs, scripts = {**pack.get("dependencies", {}), **pack.get("devDependencies", {})}, pack.get("scripts", {})
        if "@nestjs/core" in needs and "start:dev" in scripts:
            found.setdefault("back", here)
        elif "dev" in scripts and "react-native" not in needs:
            found.setdefault("front", here)
    return found


def worked():
    """[(project, when its last commit was, what it says, how many files are changed since)]: what he could go on with, the newest first. Only git is asked, no file is read."""
    out = []
    for name, folder in projects().items():
        last, changed = (0, ""), 0
        repos = [os.path.dirname(git) for git in (*glob.glob(f"{folder}/.git"), *glob.glob(f"{folder}/*/.git"))]  # Dor has one for each half
        for repo in repos:
            at, _, what = run("git", "-C", repo, "log", "-1", "--format=%ct %s")[1].strip().partition(" ")
            last = max(last, (int(at), what[:70])) if at.isdigit() else last
            changed += len(run("git", "-C", repo, "status", "--porcelain")[1].splitlines())
        if repos:
            out.append((name, *last, changed))
    return sorted(out, key=lambda r: -r[1])


def listeners():
    """[(port, folder it was started in, its command)] of his own programs that listen."""
    out = []
    for port, pid in re.findall(r"[:\]](\d{2,5})\s.*?pid=(\d+)", run("ss", "-ltnpH")[1]):
        command = vscode.read(f"/proc/{pid}/cmdline").replace("\0", " ")
        if not re.search(r"qemu|/adb\b|netsim|prisma|^\S*(?:/|^)claude(?:\s|$)", command):  # Claude Code listens too, in the folder it works in: "Dor on port 43253" was that
            out.append((int(port), vscode.folder_of(pid), command))
    return out


def ports_of(folder, now=None):
    """The ports a project listens on. now = what listeners() said, for who asks about many projects."""
    folder = os.path.realpath(folder)
    return sorted({port for port, at, _ in (listeners() if now is None else now) if (at + "/").startswith(folder + "/") and port > 1023})


def running():
    """{name: its ports} of the projects that run. The system is asked once for all of them."""
    now = listeners()
    return {name: ports for name, folder in projects().items() if (ports := ports_of(folder, now))}


def address(folder):
    """http://localhost:PORT of the front end that runs, or ""."""
    front = parts(folder).get("front")
    ports = ports_of(front) if front else []
    back = parts(folder).get("back")
    ports = [p for p in ports if not back or back == front or p not in ports_of(back)]
    return f"http://localhost:{ports[0]}" if ports else ""


# ---- opening and showing ----
@does("project.open")
def open_project(name):
    vscode.open_project(name := pick(name)[0])
    if not until(lambda: vscode.windows_of(name), 25, 0.3):
        raise No(f"The window of {name} didn't open.")
    return ""


@does("project.show")
def show_project(name):
    name, folder = pick(name)
    if not (url := until(lambda: address(folder), 45 if time.time() - _started.get(name, 0) < 120 else 0, 1)):
        raise No(f"{name} isn't running.")
    apps._chrome(url)
    return ""


@does("project.list")
def list_projects(_=""):
    names = list(projects())
    return f"You have {len(names)} projects: {listed(names[:12])}{' and more' if len(names) > 12 else ''}."


@does("project.running")
def running_projects(_=""):
    found = [f"{name} on port {listed(ports)}" for name, ports in running().items()]
    return f"{'; '.join(found)}." if found else "None of your projects is running."


def made_with(folder):
    """The libraries of a project that say what it is, from its package.json files."""
    known = {"next": "Next.js", "react": "React", "@nestjs/core": "NestJS", "@prisma/client": "Prisma", "mongoose": "MongoDB", "tailwindcss": "Tailwind", "react-native": "React Native", "expo": "Expo", "vite": "Vite",
             "typescript": "TypeScript", "express": "Express", "vue": "Vue", "next-intl": "translations", "recharts": "Recharts", "better-sqlite3": "SQLite"}
    packs = [read_json(os.path.join(folder, d, "package.json"), {}) for d in ["", *sorted(os.listdir(folder))]]
    has = {k for p in packs for part in ("dependencies", "devDependencies") for k in p.get(part, {})}
    return [said for key, said in known.items() if key in has]


@does("project.info")
def info(name):
    name, folder = pick(name)
    made, there = made_with(folder), parts(folder)
    kinds = listed([{"back": "a back end", "front": "a front end"}[k] for k in there])
    return f"{name} {'has ' + kinds if kinds else 'has nothing I can start'}{', made with ' + listed(made) if made else ''}."


@does("project.learn")
def learn(name):
    """What it is made of, as a note the workshop and the talk can use. Names only, no code."""
    name, folder = pick(name)
    scripts = {k: read_json(os.path.join(f, "package.json"), {}).get("scripts", {}) for k, f in parts(folder).items()}
    tree = sorted(os.path.relpath(os.path.join(here, d), folder) for here, dirs, _ in os.walk(folder) if here.count("/") - folder.count("/") < 3 for d in dirs
                  if not re.search(r"node_modules|^\.|^(?:dist|build|generated)$|/\.", d) and "node_modules" not in here and "/." not in here[len(folder):])
    write_json(f"{STATE}/projects/{name}.json", {"made_with": made_with(folder), "parts": {k: os.path.relpath(f, folder) for k, f in parts(folder).items()}, "scripts": scripts, "folders": tree[:200], "at": time.strftime("%Y-%m-%d")})
    return f"I know how {name} is built now: {listed(made_with(folder)[:6]) or 'no libraries I know'}."


@does("workspace.create")
def workspace(name):
    name, folder = pick(name)
    path = os.path.join(folder, f"{re.sub(r'[^A-Za-z0-9 _-]', '', name)}.code-workspace")
    if os.path.exists(path):
        raise No(f"{name} has a workspace file already.")
    inside = sorted({os.path.relpath(f, folder) for f in parts(folder).values()}) or ["."]
    with open(path, "x", encoding="utf-8") as f:
        f.write(json.dumps({"folders": [{"path": p} for p in inside], "settings": {}}, indent=2))
    return f"The workspace file of {name} is ready."


# ---- starting and stopping ----
_started = {}


def _back_up(folder, seconds=60):
    if not until(lambda: ports_of(folder), seconds, 1):
        raise No("The back end didn't come up. Its terminal says why, and I left the front end off.")


def _phone_meant(name, folder):
    """Taxi is two things: a website and a phone app. True = he said the app, False = the website, or there is only one of them."""
    from . import files, phone
    if not phone.app_of(folder):
        return False
    said = files.heard["text"].lower()
    if not parts(folder) or re.search(r"\b(?:app|apps|phone|emulator|mobile|android)\b", said):
        return True
    if re.search(r"\b(?:web ?site|site|web|front|back|server)\b", said):
        return False
    raise No(f"Which part of {name}, the website or the phone app?")


@asks("project.start")
def ask_start(name):
    name, folder = pick(name)
    from . import phone
    if _phone_meant(name, folder):
        return phone.ask(name)
    if not parts(folder) and not phone.app_of(folder):
        raise No(f"I see nothing in {name} that I can start.")
    return ""


@does("project.start")
def start(name):
    name, folder = pick(name)
    there = parts(folder)
    if _phone_meant(name, folder):
        from . import phone
        return phone.start(name)
    done, base = [], docker_of(folder, there)
    if base and (up := _containers_up(base, name)):  # "" = they were up already: then nothing was started here
        done.append(up)
    for kind in ("back", "front"):
        if kind not in there or there.get("back") == there[kind] and kind == "front":
            continue
        if ports_of(there[kind]) and (kind == "back" or address(folder)):
            continue
        vscode.type_line(LINES[kind], there[kind], name)
        done.append(kind)
        _started[name] = time.time()  # also when it needs longer than he waits here: "open it in Chrome" then waits for it
        if kind == "back":
            _back_up(there[kind])
        elif not until(lambda: ports_of(there["front"]), 45, 1):
            raise No(f"The front end of {name} didn't come up. Its terminal says why.")
    _started[name] = time.time()
    return "" if done else f"{name} is running already."


def _bases(folder):
    """The Docker projects that belong to it: of the website and of the phone app."""
    from . import phone
    back = phone.half(folder)[1]
    return list(dict.fromkeys(filter(None, (docker_of(folder, parts(folder)), back and docker_of(back, {"back": back})))))


@asks("project.stop")
def ask_stop(name):
    name, folder = pick(name)
    if not ports_of(folder) and not any(map(_of, _bases(folder))):
        raise No(f"Nothing of {name} is running.")
    return ""


@does("project.stop")
def stop(name):
    name, folder = pick(name)
    from . import phone
    there, app = parts(folder), phone.half(folder)[0]
    if vscode.windows_of(name):  # without a window there is no terminal of it either, so none is opened only for that
        vscode.open_project(name)
    for line, at in dict.fromkeys([*app, *((LINES[kind], there[kind]) for kind in ("front", "back") if kind in there)]):
        for n in vscode.running(line, at, name):
            vscode.interrupt(n, name)
    for base in filter(_of, _bases(folder)):
        docker_stop(base)
    if app and phone.on():
        phone.stop()  # it came with the app, and it goes with it: six gigabytes of memory
    if left := until(lambda: not ports_of(folder), 5, 0.3) or ports_of(folder):
        if left is not True:
            raise No(f"Something of {name} still listens on port {listed(left)}. It isn't in a terminal of VS Code, so I can't stop it.")
    return ""


@asks("project.restart")
def ask_restart(name):
    return ask_start(name)


@does("project.restart")
def restart(name):
    """Its back end and front end anew, or only the one he named. The database stays up."""
    name, folder = pick(name)
    there = parts(folder)
    if _phone_meant(name, folder):
        with contextlib.suppress(No):  # nothing ran
            stop(name)
        return start(name)
    said = files.heard["text"]
    only = [kind for kind in ("back", "front") if re.search(rf"\b{kind}[ -]?end\b", said, re.I)]
    if vscode.windows_of(name):
        vscode.open_project(name)
    for kind in ("front", "back"):
        if kind not in there or only and kind not in only:
            continue
        for n in vscode.running(LINES[kind], there[kind], name):
            vscode.interrupt(n, name)
        if not until(lambda: not ports_of(there[kind]), 5, 0.3):
            raise No(f"The {kind} end of {name} still runs. It isn't in a terminal of VS Code, so I can't stop it.")
    return start(name)


def terminal_of(what):
    """The number of the terminal he means: "back end", "front end", "2", "last". 0 = the one he looks at."""
    if not (kind := next((k for k in ("back", "front") if k in str(what).lower()), "")):
        return vscode._number(what)
    name, there = _line("error", "current", kind)
    if found := vscode.running(LINES[kind], there[kind], name):
        return found[-1]
    stopped = [n for n, s in enumerate(vscode.shells(name) or [], 1) if vscode.folder_of(s) == os.path.realpath(there[kind])]  # it fell over: its terminal is at the prompt again
    if not stopped:
        raise No(f"I see no terminal with the {kind} end of {name}.")
    return stopped[0]


def _line(kind, name, need="back"):
    name, folder = pick(name)
    there = parts(folder)
    if need and need not in there:
        raise No(f"{name} has no {need} end.")
    return name, there


@does("terminal.install")
def install(name):
    name, there = _line("install", name, "")
    folders = list(dict.fromkeys(there.values()))
    if not folders:
        raise No(f"I see no package file in {name}.")
    for folder in folders:
        locks = [f for f in ("yarn.lock", "bun.lock", "bun.lockb") if os.path.exists(os.path.join(folder, f))]
        if locks:
            raise No(f"{name} uses {locks[0].split('.')[0]}, not pnpm, so I left it alone.")
        vscode.type_line(LINES["install"], folder, name)
    return ""


@does("terminal.studio")
def studio(name):
    name, there = _line("studio", name)
    if not os.path.isdir(os.path.join(there["back"], "prisma")):
        raise No(f"{name} has no Prisma.")
    vscode.type_line(LINES["studio"], there["back"], name)
    return ""


def _to_migrate(kind, name):
    """(name, folder of its back end, its docker), when there is a database that runs."""
    name, there = _line(kind, name)
    if not os.path.isdir(os.path.join(there["back"], "prisma")):
        raise No(f"{name} has no Prisma, so there is nothing to migrate.")
    base = docker_of(projects()[name], there)
    if not base:
        raise No(f"I can't see which database {name} uses: it isn't in a Docker on my list. Type {LINES['migrate'].split(' --name')[0]} there yourself.")
    if not _all_up(base):
        raise No(f"The database of {name} isn't running. Start its Docker first.")
    return name, there["back"], base


@asks("terminal.migrate")
def ask_migrate(name):
    return f"This changes the tables in the database of {_to_migrate('migrate', name)[0]}. Should I run the migration?"


def _same(folder):
    """Has the database the tables of the schema? `migrate status` calls a project without migrations up to date, whatever its tables look like (29 December: three times "up to date", and nothing had been done)."""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        done = subprocess.run(["pnpm", "exec", "prisma", "migrate", "diff", "--from-config-datasource", "--to-schema", "prisma/schema.prisma", "--exit-code"], cwd=folder, capture_output=True, timeout=40)
        if done.returncode in (0, 2):
            return done.returncode == 0
    worked, said = run("pnpm", "exec", "prisma", "migrate", "status", cwd=folder, seconds=40)  # an older Prisma
    return worked and "No migration found" not in said


def _typed(kind, name, folder):
    """Types the line and waits until it is over."""
    shell = vscode.type_line(LINES[kind], folder, name)
    time.sleep(3)

    def over():
        if vscode.runs(shell):
            return False
        time.sleep(1)  # between two commands of one line nothing runs either
        return not vscode.runs(shell)
    return until(over, 90, 0.5)


@does("terminal.migrate")
def migrate(name):
    name, folder, _ = _to_migrate("migrate", name)
    if not _typed("migrate", name, folder):
        return "The migration isn't finished. Look at its terminal, it may be asking you something."
    if _same(folder):
        return f"The database of {name} is up to date."
    if not os.path.isdir(os.path.join(folder, "prisma", "migrations")):
        raise No(f"Nothing was migrated. {name} has no migrations yet, so Prisma wants to reset the database first, and that deletes all its data. Say reset the database if you want that.")
    raise No(f"The migration didn't go through: the tables of {name} still differ from its schema. The reason is in that terminal.")


def _own_base(name, folder, base):
    """(container, database) that this project really talks to. Never one on another computer: a reset there could not be taken back."""
    where = None
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        said = subprocess.run(["pnpm", "exec", "prisma", "migrate", "status"], cwd=folder, capture_output=True, text=True, errors="replace", timeout=40).stdout  # also when it isn't content
        where = re.search(r'PostgreSQL database "([\w-]+)".*? at "(?:localhost|127\.0\.0\.1):(\d+)"', said)
    for box in _of(base) if where else ():
        if re.search(rf":{where[2]}$", _docker("port", box), re.M):
            return box, where[1]
    raise No(f"I'm not sure that the database of {name} is the one on this computer, so I won't reset it.")


@asks("terminal.reset")
def ask_reset(name):
    name, folder, base = _to_migrate("reset", name)
    _own_base(name, folder, base)
    return f"This deletes all the data in the database of {name} and builds its tables anew. I keep a copy first. Should I reset it?"


def _copy(name, box, base):
    """The whole database as a file, before it is emptied. Its user stands inside the container, no password is read."""
    os.makedirs(f"{STATE}/databases", mode=0o700, exist_ok=True)
    path = f"{STATE}/databases/{re.sub(r'[^A-Za-z0-9_-]', '-', name)}-{time.strftime('%Y-%m-%d-%H%M%S')}.sql"
    with open(path, "wb") as f:
        os.chmod(path, 0o600)
        try:
            done = subprocess.run(["docker", "exec", box, "sh", "-c", 'exec pg_dump -U "$POSTGRES_USER" "$0"', base], stdout=f, stderr=subprocess.DEVNULL, timeout=120).returncode == 0
        except (OSError, subprocess.SubprocessError):
            done = False
    if not done or b"database dump complete" not in open(path, "rb").read()[-400:]:
        os.remove(path)
        raise No(f"I couldn't make a copy of the database of {name}, so I didn't touch it.")
    return path


@does("terminal.reset")
def reset(name):
    name, folder, base = _to_migrate("reset", name)
    path = _copy(name, *_own_base(name, folder, base))
    log(f"COPY of the database of {name}: {path}")
    if not _typed("reset", name, folder):
        return "The reset isn't finished. Look at its terminal, it may be asking you something."
    if not _same(folder):
        raise No("The reset didn't go through. The reason is in that terminal, and I have a copy of the data.")
    return f"The database of {name} is reset. Its tables fit the schema now, and they are empty."


# ---- Docker ----
def _docker(*words):
    worked, out = run("docker", *words, seconds=20)
    return out if worked else ""


def _engine(start=False):
    if _docker("info", "--format", "{{.ServerVersion}}"):
        return
    if start:  # the one fixed line; the system shows its own password box
        run("pkexec", "systemctl", "start", "docker", seconds=90)
        if until(lambda: _docker("info", "--format", "{{.ServerVersion}}"), 30, 1.5):
            return
        raise No("Docker isn't running, and I couldn't start it. Say it again and give your password in the box.")
    raise No("Docker isn't running.")


def docker_of(folder, there):
    """The name in docker: that belongs to a project, or ""."""
    spots = {os.path.realpath(f) for f in [folder, *there.values()]}
    return next((n for n, f in DOCKER.items() if any(os.path.isfile(os.path.join(f, c)) for c in _COMPOSE) and (f in spots or f.startswith(os.path.realpath(folder) + "/"))), "")


def _rows(name):
    """[(container, state, status)] made from the compose file of that folder."""
    out = _docker("ps", "-a", "--filter", f"label=com.docker.compose.project.working_dir={DOCKER[name]}", "--format", "{{.Names}}\t{{.State}}\t{{.Status}}") if name else ""
    return [r for line in out.splitlines() if len(r := line.split("\t")) == 3]


def _of(name):
    return [r[0] for r in _rows(name) if r[1] == "running"]


def _all_up(name):
    rows = _rows(name)
    return any(s == "running" for _, s, _ in rows) and all(s == "running" and not re.search(r"unhealthy|starting", t) or s == "exited" and "(0)" in t for _, s, t in rows)


def _compose():
    if run("docker", "compose", "version")[0]:
        return "docker compose"
    if run("docker-compose", "version")[0]:
        return "docker-compose"
    raise No("Docker Compose isn't installed.")


def _which(name):
    """The name in docker: he means: one of them, or that of the project named or in front."""
    if name in DOCKER:
        return name
    try:
        name, folder = pick(name)
        if found := docker_of(folder, parts(folder)):
            return found
    except No:
        pass
    there = [n for n, f in DOCKER.items() if os.path.isdir(f)]
    if len(there) == 1:
        return there[0]
    raise No(f"Which one: {listed(there)}?")


def _project_of(name):
    return next((p for p, f in projects().items() if (DOCKER[name] + "/").startswith(os.path.realpath(f) + "/")), None) or vscode.current()


def _containers_up(name, project):
    _engine(start=True)
    if _all_up(name):
        return ""
    vscode.type_line(f"{_compose()} --project-directory '{DOCKER[name]}' up", DOCKER[name], project)
    if not until(lambda: _all_up(name), 60, 1.5):
        raise No("The database didn't come up. Its terminal says why, or it is still downloading.")
    return name


@does("docker.start")
def docker_start(what):
    name = _which(what)
    return "" if _containers_up(name, _project_of(name)) else f"The containers of {name} are up already."


@does("docker.stop")
def docker_stop(what):
    vscode.ended["at"] = time.time()
    name = _which(what)
    _engine()
    if not _of(name):
        raise No(f"No container of {name} is running.")
    done = subprocess.run([*_compose().split(), "stop"], cwd=DOCKER[name], capture_output=True, text=True, timeout=120)
    if done.returncode or _of(name):
        raise No(f"The containers of {name} didn't stop.")
    return ""


@does("docker.restart")
def docker_restart(what):
    vscode.ended["at"] = time.time()
    name = _which(what)
    if _of(name):
        docker_stop(name)
    return docker_start(name)


@does("docker.status")
def docker_status(_=""):
    _engine()
    names = _docker("ps", "--format", "{{.Names}}").split()
    return f"Docker is running, with {listed(names)}." if names else "Docker is running, but no container is up."
