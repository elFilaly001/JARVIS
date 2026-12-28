"""A copy of everything of Jarvis that exists only once: his ears and voice, the docs, what he has learned about you, and the code with its history.

    .venv/bin/python backup.py /media/sno7i/USB      into the folder JARVIS-backup there. The next time only what has changed is copied

Left out: keys (*.key), what can be made again (packages, jobs, what the model has read) and the model itself (~/Models/qwen4/download.sh gets it).
Nothing is ever deleted in the copy. To bring it back: copy the folder to ~/Documents/JARVIS, then install the packages.
"""
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SKIP = {"node_modules", "__pycache__", ".venv", ".next", "state/jobs", "state/model", "state/first", "state/jarvis.lock", "state/tray.lock"}  # a name anywhere, or a path


def files():
    """Every file that belongs into the copy, as a path inside the folder."""
    for folder, inside, names in os.walk(ROOT):
        at = os.path.relpath(folder, ROOT)
        path = lambda name, at=at: os.path.normpath(os.path.join(at, name))  # noqa: E731
        inside[:] = [d for d in inside if d not in SKIP and path(d) not in SKIP]
        yield from (path(n) for n in [*names, *(d for d in inside if os.path.islink(os.path.join(folder, d)))] if path(n) not in SKIP and not n.endswith(".key") and not n.startswith(".env"))


def copy(to):
    """(how many files, how many bytes were copied). Every new copy is read again and compared."""
    count = size = 0
    for name in files():
        old, new = os.path.join(ROOT, name), os.path.join(to, name)
        if os.path.islink(old) and not os.path.isabs(os.readlink(old)):  # two names for one file: 5 GB less
            if os.path.islink(new) and os.readlink(new) == os.readlink(old):
                continue
            os.makedirs(os.path.dirname(new), exist_ok=True)
            try:
                if not os.path.lexists(new):
                    os.symlink(os.readlink(old), new)
                    count += 1
                    continue
            except OSError:
                pass  # a USB disk of Windows knows no such names: the file itself then
        if os.path.isdir(old):
            continue
        if os.path.exists(new) and filecmp.cmp(old, new):  # same size and time
            continue
        os.makedirs(os.path.dirname(new), exist_ok=True)
        shutil.copy2(old, new + ".part")
        if not filecmp.cmp(old, new + ".part", shallow=False):
            raise SystemExit(f"This copy is not the same: {name}. Is the disk broken, or did Jarvis just write it? Try again.")
        os.replace(new + ".part", new)
        count, size = count + 1, size + os.path.getsize(new)
    return count, size


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        raise SystemExit("Say where: .venv/bin/python backup.py /media/.../your-disk")
    where = os.path.realpath(sys.argv[1])
    if where.startswith(ROOT):
        raise SystemExit("That is inside Jarvis himself.")
    if os.stat(where).st_dev == os.stat(ROOT).st_dev:
        print("Careful: this is the same disk. It helps against a mistake, not against a broken disk.")
    if shutil.disk_usage(where).free < 5e9:
        raise SystemExit("Less than 5 GB are free there.")
    count, size = copy(os.path.join(where, "JARVIS-backup"))
    print(f"{count} files copied, {size / 1e9:.1f} GB. All of them are the same as here.")


if __name__ == "__main__":
    main()
