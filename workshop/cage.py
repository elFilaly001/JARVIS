"""The cage: a program runs in it with ONE folder it may write, and no way to the rest of this computer or the internet.

    with Cage(job) as cage:                 no model: for compiling and testing
    with Cage(job, gate=True) as cage:      the model can be reached, through gate.py and nothing else
    with Cage(job, browser=True) as cage:   Chrome is there, without a window and without your data
        cage.run(["node", "--test"])

`packages=True` only when Jarvis himself put node_modules there: a job could make one of its own, with a false `tsc` in it.

Inside: /job (writable; its node_modules read only), /opt (Node, Pi, the docs, the skills, the trial of a site: read only) and an empty /tmp.
Not inside: the home folder, other projects, .env files, keys, the screen, sound, other programs.
What comes out of a job was made by a model. Never run it outside, and copy it only with job.py, which refuses links.
"""
import os
import shutil
import subprocess
import tempfile

import yaml

from .gate import Gate

HERE = os.path.dirname(os.path.abspath(__file__))
OLD = os.path.expanduser("~/Documents/JARVIS")  # the docs are read where they are
PORT = 11434
with open(os.path.join(HERE, "settings.yaml"), encoding="utf-8") as _f:
    SETTINGS = yaml.safe_load(_f)


def _node():
    """The folder of the Node on this computer."""
    found = shutil.which("node") or max((os.path.join(b, "node") for b, _, f in os.walk(os.path.expanduser("~/.nvm/versions/node")) if b.endswith("/bin") and "node" in f), default="")
    if not found:
        raise RuntimeError("I can't find Node on this computer")
    return os.path.dirname(os.path.dirname(os.path.realpath(found)))


class Cage:
    def __init__(self, job, gate=False, skills=(), browser=False, packages=False):
        self.job, self.skills, self.browser = os.path.realpath(job), list(skills), browser
        self.packages = os.path.join(self.job, "node_modules") if packages else ""
        if packages and (os.path.islink(self.packages) or not os.path.isdir(self.packages)):
            raise ValueError("the packages are not a real folder")
        if not os.path.isdir(self.job) or self.job in ("/", os.path.expanduser("~")) or os.path.expanduser("~/Documents") == self.job:
            raise ValueError(f"{job} can't be a job folder")
        self.own = tempfile.mkdtemp(prefix="jarvis-cage-")
        with open(os.path.join(self.own, "hosts"), "w", encoding="utf-8") as f:
            f.write("127.0.0.1 localhost\n")
        self.gate = Gate(os.path.join(self.own, "gate.sock"), SETTINGS["model"], SETTINGS["address"], SETTINGS["think"]) if gate else None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self.gate:
            self.gate.close()
        shutil.rmtree(self.own, ignore_errors=True)

    def command(self, program):
        """(the line that runs `program`, a list, inside; what bwrap must know). The second part goes through a pipe:
        in the line itself the names of folders outside could be read from inside."""
        see = [("/usr", "/usr"), (os.path.join(self.own, "hosts"), "/etc/hosts"), (_node(), "/opt/node"), (os.path.join(HERE, "pi"), "/opt/pi"),
               (os.path.join(HERE, "docs.py"), "/opt/bin/docs"), (os.path.join(HERE, "trial"), "/opt/trial"), (os.path.join(OLD, "state", "knowledge.db"), "/opt/docs.db")]
        see += [(next(p for p in (os.path.join(HERE, "skills", s), os.path.join(HERE, "..", "state", "skills", s)) if os.path.isdir(p)), f"/opt/skills/{s}") for s in self.skills]  # the second: what he learned himself
        if self.browser:
            see.append(("/opt/google/chrome", "/opt/chrome"))
        if self.gate:
            see += [(self.gate.path, "/opt/gate.sock"), (os.path.join(HERE, "models.json"), "/opt/models.json"), (os.path.join(HERE, "inside.sh"), "/opt/inside.sh")]
            program = ["/bin/bash", "/opt/inside.sh", *program]
        line = ["systemd-run", "--user", "--scope", "--quiet", "--collect", "-p", f"MemoryMax={SETTINGS['memory_gb']}G", "-p", "MemorySwapMax=0", "-p", f"TasksMax={SETTINGS['programs']}",
                "bwrap", "--args", "0"]
        told = ["--unshare-all", "--unshare-user", "--disable-userns", "--cap-drop", "ALL", "--die-with-parent", "--new-session", "--clearenv", "--hostname", "cage",
                "--proc", "/proc", "--dev", "/dev", "--size", "1000000000", "--tmpfs", "/tmp", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64"]
        for outside, inside in see:
            told += ["--ro-bind", outside, inside]
        told += ["--bind", self.job, "/job"]
        if self.packages:
            told += ["--ro-bind", self.packages, "/job/node_modules"]
        for name, value in {"PATH": "/opt/bin:/opt/node/bin:" + ("/job/node_modules/.bin:" if self.packages else "") + "/usr/bin", "HOME": "/tmp", "LANG": "C.UTF-8", "PI_OFFLINE": "1", "CI": "1", "NO_COLOR": "1", "NEXT_TELEMETRY_DISABLED": "1"}.items():
            told += ["--setenv", name, value]
        return line, program, [*told, "--remount-ro", "/", "--chdir", "/job"]

    def start(self, program, **how):
        line, program, told = self.command(program)
        read, write = os.pipe()
        line[line.index("--args") + 1] = str(read)
        try:
            process = subprocess.Popen([*line, "--", *program], env=_env(), start_new_session=True, pass_fds=(read,), **how)
        finally:
            os.close(read)
        with open(write, "wb") as pipe:
            pipe.write(b"\0".join(t.encode() for t in told) + b"\0")
        return process

    def run(self, program, seconds=120):
        """(did it work, what it wrote)."""
        with self.start(program, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace") as p:
            try:
                out, _ = p.communicate(timeout=seconds)
            except subprocess.TimeoutExpired:
                p.kill()
                p.communicate()
                return False, f"It was stopped after {seconds} seconds."
        return p.returncode == 0, out


def _env():
    """Only what systemd-run needs; nothing of it gets inside."""
    return {k: os.environ[k] for k in ("PATH", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS") if k in os.environ}
