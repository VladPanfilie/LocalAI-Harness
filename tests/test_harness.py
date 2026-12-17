"""Real Git/g++ integration tests with a deterministic scripted Ollama substitute."""
import json
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import shutil
import sys

from localai.agent import run
from localai.config import Config
from localai.demo import CASES, create
from localai.ollama import Ollama
from localai.verify import execute, verify
from localai.workspace import Workspace, git


def call(name, **arguments):
    return {"function":{"name":name,"arguments":arguments}}


def reply(*calls, content="", count=10, reason="stop"):
    return {"done":True,"done_reason":reason,"eval_count":count,"prompt_eval_count":123,
            "message":{"role":"assistant","content":content,"tool_calls":list(calls)}}


class Scripted:
    def __init__(self, *steps):
        self.steps = iter(steps)
        self.states = []

    def complete(self, system, state, limit, edit):
        self.states.append(state)
        return next(self.steps)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.config = self.make_case("integration")

    def make_case(self, case):
        path, _ = create(case, self.base / case)
        return Config.load(path)

    def assert_clean(self, config=None):
        config = config or self.config
        self.assertEqual(git(config.workspace, "status", "--porcelain"), b"")

    def test_read_only_and_allowlist(self):
        w = Workspace(self.config, edit=False)
        w.read("Weapon.cpp")
        with self.assertRaisesRegex(ValueError, "Read-only"):
            w.patch("Weapon.cpp", "&&", "||")
        w = Workspace(self.config, edit=True)
        w.read("WeaponTests.cpp")
        with self.assertRaisesRegex(ValueError, "allowlist"):
            w.patch("WeaponTests.cpp", "return 1;", "return 0;")
        for path in ["../config.json", ".git/config", "C:/Windows/foo", "/etc/passwd"]:
            with self.assertRaises(ValueError):
                w.read(path)
        self.assert_clean()

    def test_exact_fresh_read(self):
        w = Workspace(self.config, edit=True)
        with self.assertRaisesRegex(ValueError, "Read the current"):
            w.patch("Weapon.cpp", "&&", "||")
        w.read("./Weapon.cpp")
        w.patch("Weapon.cpp", "&&", "||")
        with self.assertRaisesRegex(ValueError, "Read the current"):
            w.patch("Weapon.cpp", "||", "&&")
        self.assertTrue(w.audit()[0])
        self.assertEqual(w.rollback(), [])
        self.assert_clean()

    def test_dirty_workspace_rejected(self):
        (self.config.workspace / "untracked.txt").write_text("user data")
        with self.assertRaisesRegex(ValueError, "clean Git"):
            Workspace(self.config, edit=True)
        self.assertEqual((self.config.workspace / "untracked.txt").read_text(), "user data")

    def test_external_edit_not_overwritten(self):
        w = Workspace(self.config, edit=True)
        w.read("Weapon.cpp")
        w.patch("Weapon.cpp", "&&", "||")
        p = self.config.workspace / "Weapon.cpp"
        p.write_text(p.read_text() + "// independent edit\n")
        self.assertFalse(w.audit()[0])
        self.assertTrue(w.rollback())
        self.assertIn("independent edit", p.read_text())

    def test_staged_change_detected(self):
        w = Workspace(self.config, edit=True)
        w.read("Weapon.cpp")
        w.patch("Weapon.cpp", "&&", "||")
        git(self.config.workspace, "add", "Weapon.cpp")
        self.assertFalse(w.audit()[0])
        # Never silently reset the Git index.
        self.assertTrue(w.rollback())

    def test_read_only_agent(self):
        client = Scripted(reply(call("read",path="Weapon.cpp")), reply(content="Fire checks the guard."))
        record = run(self.config, client, "Inspect Fire.", False, log=lambda _:None)
        self.assertEqual(record["status"], "inspected")
        self.assert_clean()

    def test_no_action_bounded(self):
        record = run(self.config, Scripted(reply(),reply(),reply()), "Inspect.", False, log=lambda _:None)
        self.assertEqual(record["calls"],3)
        self.assertEqual(record["empty_responses"],3)
        self.assertEqual(record["status"],"failed")
        self.assert_clean()

    def test_multi_action_rejected(self):
        client = Scripted(reply(call("read",path="Weapon.cpp"),call("read",path="Player.cpp")),reply(),reply())
        record = run(self.config, client, "Inspect.", False, log=lambda _:None)
        self.assertIn("exactly one",record["events"][0]["tool_error"])
        self.assert_clean()

    def test_generation_budget(self):
        cfg = replace(self.config, total_generation=10)
        record = run(cfg, Scripted(reply(content="thinking",count=10)), "Inspect.", False, log=lambda _:None)
        self.assertEqual(record["calls"],1)
        self.assertIn("generation budget",record["reason"])

    @unittest.skipUnless(shutil.which("g++"), "g++ required")
    def test_verified_repair(self):
        # First attempt fixes reload only; integration still fails on empty ammo.
        old = "if (W.IsReloading && W.Ammo <= 0)"
        wrong = "if (W.IsReloading)"
        right = "if (W.IsReloading || W.Ammo <= 0)"
        client = Scripted(reply(call("read",path="Weapon.cpp")),
            reply(call("apply_patch",path="Weapon.cpp",old_text=old,new_text=wrong)),
            reply(call("read",path="Weapon.cpp")),
            reply(call("apply_patch",path="Weapon.cpp",old_text=wrong,new_text=right)))
        record = run(self.config,client,"Fix combat regression.",True,log=lambda _:None)
        self.assertEqual(record["status"],"verified",record["reason"])
        self.assertEqual(record["patches"],2)
        self.assertFalse(record["verifications"][0]["passed"])
        self.assertTrue(record["verifications"][1]["passed"])
        self.assertIn("CombatSystemTests test: FAIL",client.states[2])
        self.assertEqual(git(self.config.workspace,"diff","--name-only").strip(),b"Weapon.cpp")

    @unittest.skipUnless(shutil.which("g++"), "g++ required")
    def test_compile_failure_repair(self):
        original="if (W.IsReloading && W.Ammo <= 0)"
        invalid="if (W.IsReloading || W.Ammo <= 0"
        right="if (W.IsReloading || W.Ammo <= 0)"
        client=Scripted(reply(call("read",path="Weapon.cpp")),
            reply(call("apply_patch",path="Weapon.cpp",old_text=original,new_text=invalid)),
            reply(call("read",path="Weapon.cpp")),
            reply(call("apply_patch",path="Weapon.cpp",old_text=invalid,new_text=right)))
        record=run(self.config,client,"Fix combat regression.",True,log=lambda _:None)
        self.assertEqual(record["status"],"verified",record["reason"])
        self.assertFalse(record["verifications"][0]["results"][0]["passed"])
        self.assertIn("WeaponTests build: FAIL",client.states[2])

    @unittest.skipUnless(shutil.which("g++"), "g++ required")
    def test_failed_patch_rolled_back(self):
        cfg = replace(self.config, max_repairs=0)
        client = Scripted(reply(call("read",path="Weapon.cpp")),
                          reply(call("apply_patch",path="Weapon.cpp",old_text="&& W.Ammo <= 0",new_text="&& W.Ammo < 0")))
        record = run(cfg,client,"Fix combat regression.",True,log=lambda _:None)
        self.assertEqual(record["status"],"failed")
        self.assertEqual(record["patches"],1)
        self.assertEqual(record["rollback_errors"],[])
        self.assert_clean()

    @unittest.skipUnless(shutil.which("g++"), "g++ required")
    def test_all_fixtures_detect_and_repair(self):
        good = self.make_case("clean")
        self.assertTrue(verify(good,Workspace(good),False)["passed"])
        for case,(filename,correct,buggy,_) in CASES.items():
            with self.subTest(case=case):
                cfg = self.config if case == "integration" else self.make_case(case)
                w = Workspace(cfg,edit=True)
                baseline = verify(cfg,w,False)
                self.assertFalse(baseline["passed"])
                self.assertTrue(all(r["passed"] for r in baseline["results"] if r["stage"]=="build"))
                w.read(filename)
                w.patch(filename,buggy,correct)
                self.assertTrue(verify(cfg,w)["passed"])
                self.assertEqual(w.rollback(),[])
                self.assert_clean(cfg)

    def test_timeout(self):
        result=execute("timeout","test",[sys.executable,"-c","import time;time.sleep(3)"],self.base,1)
        self.assertFalse(result.passed)
        self.assertIsNone(result.exit_code)
        self.assertIn("Timeout",result.output)

    def test_native_http_payload(self):
        received=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                data=json.dumps(reply(call("read",path="Weapon.cpp"))).encode()
                self.send_response(200)
                self.send_header("Content-Length",str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            client=Ollama(replace(self.config,endpoint=f"http://127.0.0.1:{server.server_port}"))
            response=client.complete("System","State",55,False)
            self.assertEqual(response["message"]["tool_calls"][0]["function"]["name"],"read")
            self.assertFalse(received[0]["stream"])
            self.assertEqual(received[0]["options"]["num_predict"],55)
            self.assertNotIn("apply_patch",[t["function"]["name"] for t in received[0]["tools"]])
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
