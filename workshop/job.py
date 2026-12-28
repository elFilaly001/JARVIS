"""Work on a COPY of a project, look at what changed, bring it over after a yes, and undo it.

    job = Job("/home/me/Documents/shop")     a copy without secrets, .git and packages
    ... Pi works in job.folder ...
    job.changes()                            {"src/a.ts": "changed", "src/b.ts": "new", "old.ts": "gone"}
    job.bring_over()                         only after a yes. All or nothing; never over a file you changed meanwhile
    job.undo()                               puts every byte back, when nobody touched the files since

What a model wrote is only data here. Links are refused, and so is every file that makes a program on this computer do something
by itself (`UNTOUCHED`): package lists, settings of pnpm and git, tasks of VS Code. Those are Jarvis's own work.
"""
import difflib
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile

SECRET = re.compile(r"(?:^|/)(?:\.env[^/]*|\.npmrc|\.netrc|id_(?:rsa|dsa|ecdsa|ed25519)[^/]*|[^/]*(?:secret|credential)s?[^/]*\.(?:json|ya?ml|txt|toml)|[^/]*\.(?:pem|key|p12|pfx|jks|keystore|kdbx|sqlite3?|db))$", re.I)
LEFT_OUT = {"node_modules", ".git", ".next", "dist", "build", "out", "coverage", ".turbo", ".cache", ".venv", "__pycache__"}
UNTOUCHED = re.compile(r"(?:^|/)(?:\.(?!prettierrc|editorconfig|gitignore)[^/]+(?:/.*)?|package\.json|pnpm-(?:lock|workspace)\.yaml|package-lock\.json|yarn\.lock|\.?pnpmfile\.[cm]?js|CLAUDE\.md|AGENTS\.md|[^/]+\.code-workspace|docker-compose[^/]*|compose\.ya?ml|Dockerfile[^/]*|Makefile|[^/]+\.sh)$", re.I)
BIGGEST, MOST = 2_000_000, 4000  # bytes of one file, number of files


class Refused(Exception):
    pass


def _digest(path):
    """What a file holds, "" when there is none. A link is never followed."""
    try:
        with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest() if stat.S_ISREG(os.fstat(f.fileno()).st_mode) else "not a file"
    except FileNotFoundError:
        return ""
    except OSError:
        return "not a file"


def files(root):
    """Every plain file under `root` that a job may see, as a path from there. Raises Refused for a link or anything else odd."""
    found = []
    for base, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in LEFT_OUT)
        for name in [*dirs, *names]:
            path = os.path.join(base, name)
            rel = os.path.relpath(path, root)
            mode = os.lstat(path).st_mode
            if stat.S_ISDIR(mode):
                continue
            if not stat.S_ISREG(mode):
                raise Refused(f"{rel} is a link or something else that is no plain file")
            if os.path.getsize(path) <= BIGGEST and not name.endswith(".tsbuildinfo"):  # that one is only the memory of the compiler
                found.append(rel)
            if len(found) > MOST:
                raise Refused("there are too many files")
    return sorted(found)


class Job:
    def __init__(self, project, folder=None):
        """A `folder` that is there already is a job that goes on: nothing is copied over it."""
        self.project = os.path.realpath(project)
        goes_on = bool(folder) and os.path.isdir(folder)
        self.folder = folder or tempfile.mkdtemp(prefix="jarvis-job-")
        self.undo_folder, self.brought, self.has_packages = "", {}, os.path.isdir(os.path.join(self.folder, "node_modules"))
        if goes_on:
            self.before = {rel: _digest(os.path.join(self.project, rel)) for rel in files(self.project) if not SECRET.search(rel)}
            return
        for base, dirs, names in os.walk(self.project):
            dirs[:] = [d for d in dirs if d not in LEFT_OUT and not os.path.islink(os.path.join(base, d))]
            for name in names:
                path = os.path.join(base, name)
                rel = os.path.relpath(path, self.project)
                if SECRET.search(rel) or os.path.islink(path) or not os.path.isfile(path) or os.path.getsize(path) > BIGGEST:
                    continue
                os.makedirs(os.path.dirname(os.path.join(self.folder, rel)), exist_ok=True)
                shutil.copyfile(path, os.path.join(self.folder, rel))
        self.before = {rel: _digest(os.path.join(self.folder, rel)) for rel in files(self.folder)}

    def packages(self):
        """The project's packages as real copies: a job must never share a file with another project."""
        there, here = os.path.join(self.project, "node_modules"), os.path.join(self.folder, "node_modules")
        if os.path.isdir(there) and not os.path.exists(here):
            subprocess.run(["cp", "-a", "--no-preserve=links", "--reflink=auto", there, here], check=True)
            self.has_packages = True

    def place(self, rel, source):
        """Writes one file into the job from outside. A job may have made a link there that leads out: files() refuses those first."""
        files(self.folder)
        target = os.path.join(self.folder, rel)
        if not os.path.isdir(os.path.dirname(target)):
            os.makedirs(os.path.dirname(target))
        if os.path.isdir(target):
            raise Refused(f"{rel} is a folder now")
        shutil.copyfile(source, target, follow_symlinks=False)

    def accept(self, rel):
        """Jarvis changed this one himself: from here on it counts as it is."""
        if digest := _digest(os.path.join(self.folder, rel)):
            self.before[rel] = digest

    def changes(self):
        now = {rel: _digest(os.path.join(self.folder, rel)) for rel in files(self.folder)}
        return {rel: "new" if rel not in self.before else "gone" if rel not in now else "changed" for rel in sorted({*now, *self.before}) if now.get(rel) != self.before.get(rel)}

    def difference(self, rel):
        def lines(root):
            path = os.path.join(root, rel)
            return open(path, encoding="utf-8", errors="replace").read().splitlines() if _digest(path) not in ("", "not a file") else []
        return "\n".join(difflib.unified_diff(lines(self.project), lines(self.folder), "before", "after", lineterm="", n=2))

    def bring_over(self):
        changes = self.changes()
        for rel in changes:
            if UNTOUCHED.search(rel) or SECRET.search(rel):
                raise Refused(f"{rel} is a file only Jarvis or you may change")
            target = os.path.join(self.project, rel)
            if os.path.commonpath([os.path.realpath(os.path.dirname(target)), self.project]) != self.project:
                raise Refused(f"{rel} leads out of the project")
            if _digest(target) != self.before.get(rel, ""):
                raise Refused(f"{rel} was changed in the project meanwhile")
        self.undo_folder, done = tempfile.mkdtemp(prefix="jarvis-undo-"), []
        try:
            for rel, what in changes.items():
                target = os.path.join(self.project, rel)
                if what != "new":
                    os.makedirs(os.path.dirname(os.path.join(self.undo_folder, rel)), exist_ok=True)
                    shutil.copy2(target, os.path.join(self.undo_folder, rel))
                done.append((rel, what))
                self._put(rel, None if what == "gone" else os.path.join(self.folder, rel), target)
        except OSError:
            self._back(done)
            raise
        self.brought = {rel: (what, _digest(os.path.join(self.project, rel))) for rel, what in changes.items()}
        return changes

    @staticmethod
    def _put(rel, source, target):
        """Beside it first, then in its place: nobody ever sees half a file."""
        if source is None:
            os.remove(target)
            return
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(source, target + ".jarvis-new")
        if os.path.exists(target):
            shutil.copymode(target, target + ".jarvis-new")
        os.replace(target + ".jarvis-new", target)

    def _back(self, done):
        for rel, what in reversed(done):
            target = os.path.join(self.project, rel)
            if what == "new":
                if os.path.exists(target):
                    os.remove(target)
            else:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(os.path.join(self.undo_folder, rel), target)

    def undo(self):
        for rel, (_, digest) in self.brought.items():
            if _digest(os.path.join(self.project, rel)) != digest:
                raise Refused(f"{rel} was changed since")
        self._back([(rel, what) for rel, (what, _) in self.brought.items()])
        self.brought = {}

    def close(self):
        for folder in filter(None, (self.folder, self.undo_folder)):
            shutil.rmtree(folder, ignore_errors=True)
