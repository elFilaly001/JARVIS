"""Type to the new brain:   python3 -m brain.chat

His hands come in the next phase. Until then he only LOOKS for real (windows of VS Code are not read yet, projects and games are);
everything he would do is shown as "-> would do" and not done. What you correct ("no, I meant ...") he learns: state/examples.yaml.
"""
import glob
import os
import re
import time

from workshop import model

from .mind import SETTINGS, Mind


class Hands:
    """Shows what he would do."""

    def __init__(self):
        root = os.path.expanduser(SETTINGS["projects"])
        self.known = {"apps": SETTINGS["apps"], "sites": SETTINGS["sites"], "windows": [],
                      "projects": sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)) and d not in SETTINGS["not_projects"] and not d.startswith(".")),
                      "games": self._games()}
        self.recent = []

    @staticmethod
    def _games():
        found = []
        for path in glob.glob(os.path.expanduser("~/.steam/steam/steamapps/appmanifest_*.acf")):
            with open(path, encoding="utf-8", errors="replace") as f:
                name = re.search(r'"name"\s+"([^"]+)"', f.read())
            if name and not re.match(r"Proton|Steam Linux|Steamworks", name[1]):
                found.append(name[1])
        return sorted(found)

    def names(self, what):
        return self.known[what]

    def facts(self):
        return f"It is {time.strftime('%A %d %B %Y, %H:%M')}.\nHis hands are not joined yet: windows and music can't be seen.\nLast done: " + ("; ".join(self.recent[-4:]) or "nothing yet")

    def question(self, action, what):
        return ""

    def heard(self, text):
        pass

    def told(self, text):
        pass

    def notes(self, text):
        return ""

    def do(self, action, what):
        print(f"   -> would do: {action} {what}")
        self.recent.append(f"{action} {what}".strip())
        return True, ""


def main():
    him = Mind(Hands(), ask=lambda q: input(f"JARVIS: {q}  (yes/no) ").strip().lower() in ("y", "yes", "yes please", "sure", "ok", "okay"), tell=lambda what: print(f"   ({what})"))
    print("Loading Qwen4 ..." if not model.up() else "", end="", flush=True)
    model.ready(tell=print)
    print("\nType to Jarvis. An empty line ends it.")
    try:
        while text := input("\nYOU: ").strip():
            t = time.time()
            if said := him.hear(text):
                print(f"JARVIS: {said}")
            print(f"   ({time.time() - t:.1f} s)")
    except (EOFError, KeyboardInterrupt):
        print()


if __name__ == "__main__":
    main()
