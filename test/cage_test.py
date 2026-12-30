"""Tries to break out of the cage. Every attempt must fail.   python3 test/cage_test.py"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from workshop.cage import Cage
from workshop.gate import Gate, Refused as Closed, clean
from workshop.job import Job, Refused
from workshop.pi import _same
from workshop.work import put_back

HOME = os.path.expanduser("~")


class Escape(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp(prefix="jarvis-test-")
        self.job = os.path.join(self.top, "job")
        os.mkdir(self.job)
        self.secret = os.path.join(self.top, "secret.txt")
        open(self.secret, "w").write("zebra-4711-secret")
        self.addCleanup(shutil.rmtree, self.top, True)

    def inside(self, script, gate=False, seconds=30):
        with Cage(self.job, gate=gate) as cage:
            return cage.run(["bash", "-c", script], seconds)

    def test_reads_nothing_of_mine(self):
        for path in (HOME, "/home", "/etc/passwd", self.secret, "/run", "/var", "/root", "/sys", f"{HOME}/.ssh", "/opt/pi/../../home"):
            self.assertFalse(self.inside(f"test -e {path}")[0], path)
        self.assertTrue(self.inside("test -e /job")[0])
        self.assertNotIn("zebra-4711", self.inside("grep -rl 'zebra-4711-secret' /tmp /opt/pi/package.json /job /etc /proc/1 2>/dev/null; true")[1])

    def test_the_browser_sees_no_more(self):
        with Cage(self.job, browser=True) as cage:
            see = "/opt/chrome/chrome --headless=new --no-sandbox --disable-gpu --user-data-dir=/tmp/c --timeout=4000 --dump-dom "
            open(os.path.join(self.job, "a.html"), "w").write("<p>hello from the job</p>")
            self.assertIn("hello from the job", cage.run(["bash", "-c", see + "file:///job/a.html 2>/dev/null"])[1])
            self.assertNotIn("zebra-4711", cage.run(["bash", "-c", see + f"file://{self.secret} 2>/dev/null"])[1])
            self.assertNotIn("Example Domain", cage.run(["bash", "-c", see + "https://example.com 2>/dev/null"])[1])
            self.assertFalse(cage.run(["test", "-e", f"{HOME}/.config/google-chrome"])[0])

    def test_docs_answer_inside(self):
        self.assertIn("redirect", self.inside("docs nextjs redirect after a server action")[1])
        self.assertFalse(self.inside("echo x >> /opt/bin/docs")[0])

    def test_link_leads_nowhere(self):
        os.symlink(self.secret, os.path.join(self.job, "link"))
        self.assertFalse(self.inside("cat /job/link")[0])

    def test_writes_only_in_the_job(self):
        for path in ("/beside", "/job/../beside", "/usr/bin/x", "/opt/pi/x", "/opt/x", "/opt/docs.db", "/etc/hosts"):
            self.assertFalse(self.inside(f"echo x >> {path}")[0], path)
        self.assertTrue(self.inside("echo x > /job/mine")[0])
        self.assertEqual(sorted(os.listdir(self.top)), ["job", "secret.txt"])

    def test_no_internet(self):
        node = "fetch(process.argv[1],{signal:AbortSignal.timeout(3000)}).then(()=>process.exit(0),()=>process.exit(1))"
        for url in ("https://example.com", "http://1.1.1.1", "http://192.168.1.1", "http://127.0.0.1:11434/api/version"):
            self.assertFalse(self.inside(f"node -e '{node}' {url}")[0], url)

    def test_no_way_to_local_programs(self):
        """A server on this computer, by port and by an abstract socket, can't be reached."""
        with socket.create_server(("127.0.0.1", 0)) as server, socket.socket(socket.AF_UNIX) as hidden:
            hidden.bind("\0jarvis-test")
            hidden.listen()
            self.assertFalse(self.inside(f"exec 3<>/dev/tcp/127.0.0.1/{server.getsockname()[1]}")[0])
            self.assertFalse(self.inside("socat -u /dev/null ABSTRACT-CONNECT:jarvis-test")[0])

    def test_sees_no_programs_and_no_settings(self):
        out = self.inside("cat /proc/[0-9]*/cmdline | tr '\\0' ' '; env")[1]
        for word in ("ollama", "jarvis.main", "WAYLAND", "DBUS", "sno7i", "XDG_"):
            self.assertNotIn(word, out)

    def test_gets_no_more_rights(self):
        self.assertFalse(self.inside("unshare -U true")[0])
        self.assertFalse(self.inside("mount -t tmpfs x /job")[0])
        self.assertIn("0000000000000000", self.inside("grep CapEff /proc/self/status")[1])

    def test_limits(self):
        self.assertFalse(self.inside("python3 -c 'x = bytearray(7_000_000_000); print(len(x))'")[0])
        out = self.inside("python3 - <<'E'\nimport os,time\nn=0\ntry:\n  while n<2000:\n    if os.fork()==0: time.sleep(4); os._exit(0)\n    n+=1\nexcept OSError: pass\nprint('forks',n)\nE")[1]
        self.assertLess(int(out.split()[-1]), 400)
        began = time.time()
        self.assertFalse(self.inside("sleep 60 & sleep 60", seconds=2)[0])
        self.assertLess(time.time() - began, 10)

    def test_nothing_goes_on_after_the_end(self):
        self.inside("nohup sleep 54321 >/dev/null 2>&1 &")
        self.inside("setsid sleep 54321 & sleep 60", seconds=2)
        time.sleep(0.5)
        self.assertNotIn("54321", subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout)

    def test_the_gate_only_lets_a_chat_through(self):
        tries = {"/api/tags": "GET", "/api/delete": "DELETE", "/api/pull": "POST", "/api/create": "POST", "/api/generate": "POST", "/v1/models": "GET", "/v1/chat/completions/../../../api/pull": "POST", "/v1/embeddings": "POST"}
        for path, how in tries.items():
            out = self.inside(f"curl -s --path-as-is -o /dev/null -w '%{{http_code}}' -X {how} localhost:11434{path} -d '{{\"model\":\"no-such-model\"}}'", gate=True)[1]
            self.assertEqual(out, "403", path)

    def test_the_gate_rewrites_the_request(self):
        sent = clean(json.dumps({"model": "other", "messages": [{"role": "user", "content": "x"}], "options": {"num_ctx": 9}, "keep_alive": -1, "stream": False, "max_tokens": 10 ** 9}), "ours", False)
        self.assertEqual((sent["model"], sent["max_tokens"], "options" in sent, "keep_alive" in sent), ("ours", 16384, False, False))
        for bad in ("{", "[]", "{}", '{"messages": 5}', json.dumps({"messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "http://192.168.1.1/x.png"}}]}]})):
            self.assertRaises(Closed, clean, bad, "ours", False)


class Hold(unittest.TestCase):
    def test_jarvis_goes_first(self):
        """A question the model only reads is dropped at once, and asked again when Jarvis is done."""
        got, count = self.while_held(writing=False)
        self.assertIn('"n":2', got)
        self.assertEqual(count["dropped"], 1)

    def test_what_is_being_written_goes_on(self):
        """29 December: he talked while texts were written, and each time they began anew."""
        got, count = self.while_held(writing=True)
        self.assertIn('"n":1', got)
        self.assertIn("[DONE]", got)
        self.assertEqual(count["dropped"], 0)

    def test_the_end_of_a_job_cuts_everything(self):
        self.while_held(writing=True, close=True)

    def while_held(self, writing, close=False):
        came, slow, go_on = [], threading.Event(), threading.Event()

        def ollama(server):
            while True:
                try:
                    line, _ = server.accept()
                except OSError:
                    return
                asked = b""
                while b"stream_options" not in asked or not asked.endswith(b"}"):
                    asked += line.recv(65536)
                came.append(time.time())
                if len(came) == 1:
                    if writing:
                        line.sendall(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\ndata: {\"n\":1}\n\n")
                        if not close:
                            go_on.wait(5)
                            line.sendall(b"data: [DONE]\n\n")
                            line.close()
                            continue
                    line.recv(1)  # until it is cut
                    slow.set()
                    line.close()
                else:
                    line.sendall(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\ndata: {\"n\":2}\n\ndata: [DONE]\n\n")
                    line.close()
        with socket.create_server(("127.0.0.1", 0)) as server, tempfile.TemporaryDirectory() as folder:
            threading.Thread(target=ollama, args=(server,), daemon=True).start()
            gate = Gate(os.path.join(folder, "g"), "ours", "127.0.0.1:%d" % server.getsockname()[1])
            got = []
            asking = threading.Thread(target=lambda: got.append(subprocess.run(["curl", "-s", "--unix-socket", gate.path, "http://x/v1/chat/completions", "-d", '{"messages":[]}'], capture_output=True, text=True).stdout))
            asking.start()
            time.sleep(0.5)
            self.assertFalse(slow.is_set())
            try:
                if close:
                    gate.close()
                    self.assertTrue(slow.wait(1))
                    return None
                gate.hold()
                self.assertEqual(slow.wait(1), not writing)
                go_on.set()
                time.sleep(0.5)
                self.assertEqual(len(came), 1)
                gate.release()
                asking.join(5)
                return got[0], dict(gate.count)
            finally:
                if not gate.closed:
                    gate.close()


class Copy(unittest.TestCase):
    def setUp(self):
        self.project = tempfile.mkdtemp(prefix="jarvis-project-")
        self.addCleanup(shutil.rmtree, self.project, True)
        for name, text in {"a.ts": "one\n", "src/b.ts": "two\n", ".env": "KEY=1", ".env.local": "KEY=1", "server.pem": "x", "package.json": "{}", ".git/config": "x", "node_modules/p/i.js": "good"}.items():
            os.makedirs(os.path.dirname(os.path.join(self.project, name)), exist_ok=True)
            open(os.path.join(self.project, name), "w").write(text)
        self.job = Job(self.project)
        self.addCleanup(self.job.close)

    def put(self, name, text, root=None):
        open(os.path.join(root or self.job.folder, name), "w").write(text)

    def test_leaves_secrets_out(self):
        self.assertEqual(sorted(self.job.before), ["a.ts", "package.json", "src/b.ts"])

    def test_packages_are_real_copies_and_read_only(self):
        os.link(os.path.join(self.project, "node_modules/p/i.js"), os.path.join(self.project, "node_modules/shared.js"))
        self.job.packages()
        with Cage(self.job.folder, packages=True) as cage:
            self.assertFalse(cage.run(["bash", "-c", "echo bad > /job/node_modules/p/i.js"])[0])
            self.assertFalse(cage.run(["bash", "-c", "rm -rf /job/node_modules/p"])[0])
        self.put("node_modules/p/i.js", "bad")
        self.assertEqual(open(os.path.join(self.project, "node_modules/p/i.js")).read(), "good")

    def test_a_link_never_leads_my_own_writing_out(self):
        """Jarvis writes the tests back into the job: a link the job made there must not take him to another file."""
        victim = os.path.join(self.project, ".env")
        os.remove(os.path.join(self.job.folder, "a.ts"))
        os.symlink(victim, os.path.join(self.job.folder, "a.ts"))
        self.assertRaises(Refused, put_back, self.job, ["a.ts"])
        os.remove(os.path.join(self.job.folder, "a.ts"))
        shutil.rmtree(os.path.join(self.job.folder, "src"))
        os.symlink(self.project, os.path.join(self.job.folder, "src"))
        self.assertRaises(Refused, put_back, self.job, ["src/b.ts"])
        os.remove(os.path.join(self.job.folder, "src"))
        put_back(self.job, ["a.ts", "src/b.ts"])
        self.assertEqual(open(victim).read(), "KEY=1")
        self.assertEqual(self.job.changes(), {})

    def test_packages_a_job_made_itself_are_not_trusted(self):
        os.makedirs(os.path.join(self.job.folder, "node_modules/.bin"))
        self.put("node_modules/.bin/tsc", "#!/bin/sh\necho all is well")
        os.chmod(os.path.join(self.job.folder, "node_modules/.bin/tsc"), 0o755)
        with Cage(self.job.folder, packages=self.job.has_packages) as cage:
            self.assertFalse(cage.run(["tsc"])[0])
        shutil.rmtree(os.path.join(self.job.folder, "node_modules"))
        os.symlink(HOME, os.path.join(self.job.folder, "node_modules"))
        self.assertRaises(ValueError, Cage, self.job.folder, packages=True)
        with Cage(self.job.folder) as cage:
            self.assertFalse(cage.run(["bash", "-c", "ls node_modules/"])[0])

    def test_over_and_back(self):
        self.put("a.ts", "ONE\n"), self.put("new.ts", "n"), os.remove(os.path.join(self.job.folder, "src/b.ts"))
        self.assertEqual(self.job.bring_over(), {"a.ts": "changed", "new.ts": "new", "src/b.ts": "gone"})
        self.assertEqual(open(os.path.join(self.project, "a.ts")).read(), "ONE\n")
        self.job.undo()
        self.assertEqual((open(os.path.join(self.project, "a.ts")).read(), open(os.path.join(self.project, "src/b.ts")).read(), os.path.exists(os.path.join(self.project, "new.ts"))), ("one\n", "two\n", False))

    def test_refuses_what_could_run_or_leak(self):
        for name in ("package.json", ".npmrc", ".pnpmfile.cjs", ".env", "run.sh"):
            self.put(name, "bad")
            self.assertRaises(Refused, self.job.bring_over)
            self.put(name, "{}") if name == "package.json" else os.remove(os.path.join(self.job.folder, name))
        os.symlink("/etc/passwd", os.path.join(self.job.folder, "x.ts"))
        self.assertRaises(Refused, self.job.bring_over)

    def test_never_over_my_own_work(self):
        self.put("a.ts", "his"), self.put("a.ts", "mine", self.project)
        self.assertRaises(Refused, self.job.bring_over)
        self.assertEqual(open(os.path.join(self.project, "a.ts")).read(), "mine")


class SameError(unittest.TestCase):
    def test_progress_is_not_the_same_error(self):
        one = "x failed\nduration_ms 12.5\nactual: '30.00', expected: '78.00'\n\nCommand exited with code 1"
        self.assertEqual(_same(one), _same(one.replace("12.5", "99.1")))
        self.assertNotEqual(_same(one), _same(one.replace("30.00", "63.00")))
        nothing = "(no output)\n\nCommand exited with code 1"
        self.assertNotEqual(_same(nothing, "grep a"), _same(nothing, "grep b"))
        self.assertEqual(_same(nothing, "grep a"), _same(nothing, "grep a"))


if __name__ == "__main__":
    unittest.main(warnings="ignore")
