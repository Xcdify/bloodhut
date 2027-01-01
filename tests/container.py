"""Does compat/container do what Apple's `container` does? python3 tests/container.py [the command to test]

It needs a running `container system start` and the image postgres:18. Without a word it tests compat/container. With `container`
it asks Apple's own, and the answers must be the same.
"""
import json, os, subprocess, sys, time, unittest
from pathlib import Path

C = sys.argv.pop(1) if len(sys.argv) > 1 else str(Path(__file__).parents[1] / "compat/container")
NET, IMAGE = f"ct{os.getpid()}", "postgres:18"
A, B, P = f"{NET}-a", f"{NET}-b", f"{NET}-proxy"


def c(*args, stdin=None, check=True):
    return subprocess.run([C, *args], input=stdin, capture_output=True, check=check)


def ip(name):
    att = json.loads(c("inspect", name).stdout)[0]["status"]["networks"]
    return next(a["ipv4Address"].split("/")[0] for a in att if a["network"] == NET)


REACH = "timeout 4 bash -c '</dev/tcp/{}/{}' 2>/dev/null && echo open || echo closed"


class Same(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c("network", "create", "--internal", NET)
        # The one on two networks first: with Apple's own, neighbours lose each other if it comes last.
        c("run", "-d", "--name", P, "--network", "default", "--network", NET, IMAGE, "sleep", "infinity")
        c("run", "-d", "--name", A, "--network", NET, "-c", "2", "-m", "1G", "-e", "POSTGRES_PASSWORD=x", "-e", "WORD=two words", IMAGE)
        c("run", "-d", "--name", B, "--network", NET, IMAGE, "sleep", "infinity")

    @classmethod
    def tearDownClass(cls):
        for n in (A, B, P):
            c("rm", "-f", n)
        c("network", "rm", NET)
        assert NET not in c("network", "list", "-q").stdout.decode().split()

    def test_exec_says_what_the_program_says(self):
        r = c("exec", A, "sh", "-c", "echo out; echo err >&2; exit 7", check=False)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (7, b"out\n", b"err\n"))

    def test_every_byte_comes_through(self):
        data = os.urandom(3_000_000)
        self.assertEqual(c("exec", "-i", B, "cat", stdin=data).stdout, data)

    def test_user_and_environment(self):
        self.assertEqual(c("exec", "-u", "postgres", "-e", "X=a b", A, "sh", "-c", "id -un; echo $X; echo $WORD").stdout, b"postgres\na b\ntwo words\n")

    def test_output_comes_while_it_runs(self):
        p = subprocess.Popen([C, "exec", "-i", A, "sh", "-c", "echo 1; sleep 2; echo 2"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        p.stdout.readline(); t = time.monotonic(); p.stdout.readline()
        self.assertGreater(time.monotonic() - t, 1.5)
        p.wait(); p.stdout.close()

    def test_neighbours_reach_each_other_and_only_the_proxy_gets_out(self):
        for _ in range(40):
            if c("exec", A, "pg_isready", "-h", ip(A), check=False).returncode == 0:
                break
            time.sleep(0.5)
        self.assertEqual(c("exec", B, "sh", "-c", REACH.format(ip(A), 5432)).stdout, b"open\n")
        self.assertEqual(c("exec", B, "sh", "-c", REACH.format("1.1.1.1", 443)).stdout, b"closed\n")
        self.assertEqual(c("exec", P, "sh", "-c", REACH.format("1.1.1.1", 443)).stdout, b"open\n")

    def test_a_background_program_outlives_its_command(self):
        c("exec", B, "sh", "-c", "nohup setsid sleep 777 >/dev/null 2>&1 </dev/null &")
        self.assertIn(b"777", c("exec", B, "sh", "-c", "cat /proc/[0-9]*/cmdline | tr '\\0' ' '").stdout)

    def test_a_killed_command_ends_its_program_but_not_a_server(self):
        p = subprocess.Popen([C, "exec", "-i", B, "sh", "-c", "setsid sleep 888 & while :; do echo tick; sleep 0.31; done"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        p.stdout.readline(); p.kill(); p.wait(); p.stdout.close(); time.sleep(3)
        left = c("exec", B, "sh", "-c", "for p in /proc/[0-9]*; do tr '\\0' ' ' < $p/cmdline; echo; done").stdout
        self.assertNotIn(b"sleep 0.31", left); self.assertIn(b"sleep 888", left)

    def test_lists(self):
        self.assertLessEqual({A, B, P}, set(c("list", "--all", "--quiet").stdout.decode().split()))
        mine = next(x for x in json.loads(c("list", "--all", "--format", "json").stdout) if x["configuration"]["id"] == A)
        self.assertEqual((mine["status"]["state"], mine["configuration"]["resources"]), ("running", {**mine["configuration"]["resources"], "cpus": 2, "memoryInBytes": 1 << 30}))
        self.assertTrue(mine["configuration"]["image"]["reference"].endswith("postgres:18"))

    @unittest.skipIf(C == "container", "Apple's own has no copies")
    def test_a_saved_network_comes_back_as_it_was(self):
        new = f"{NET}x"
        c("exec", B, "sh", "-c", "echo before > /tmp/f; nohup setsid sleep 999 >/dev/null 2>&1 </dev/null &")
        c("network", "save", NET, NET)
        try:
            t = time.monotonic(); c("network", "create", "--from", NET, new); took = time.monotonic() - t
            b = f"{new}-b"
            c("exec", b, "sh", "-c", "echo after > /tmp/f")
            self.assertEqual((c("exec", B, "cat", "/tmp/f").stdout, c("exec", b, "cat", "/tmp/f").stdout), (b"before\n", b"after\n"))
            self.assertIn(b"999", c("exec", b, "sh", "-c", "cat /proc/[0-9]*/cmdline | tr '\\0' ' '").stdout)
            att = json.loads(c("inspect", b).stdout)[0]["status"]["networks"]
            self.assertEqual([a["network"] for a in att], [new])
            self.assertEqual(c("exec", b, "sh", "-c", REACH.format("1.1.1.1", 443)).stdout, b"closed\n")
            c("run", "-d", "--name", f"{new}-late", "--network", new, IMAGE, "sleep", "infinity")
            self.assertEqual(c("exec", f"{new}-late", "sh", "-c", REACH.format(att[0]["ipv4Address"].split("/")[0], 1)).stdout, b"closed\n")
            self.assertLess(took, 5)
        finally:
            for x in "a", "b", "proxy", "late":
                c("rm", "-f", f"{new}-{x}", check=False)
            c("network", "rm", new, check=False); c("network", "forget", NET)

    def test_an_image_has_an_id(self):
        self.assertEqual(len(json.loads(c("image", "inspect", IMAGE).stdout)[0]["id"]), 64)

    def test_unknown_names_fail(self):
        for args in (("exec", "nobody", "true"), ("inspect", "nobody"), ("network", "rm", "nobody")):
            self.assertNotEqual(c(*args, check=False).returncode, 0, args)


if __name__ == "__main__":
    unittest.main()
