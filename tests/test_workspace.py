import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from forge_workspace import capture, verify, restore, compare, sha, MAX_FILE
from forge_sources import REFERENCES
from forge_catalog import CORE

ROOT=Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base=Path(t.name)
        self.src=self.base/"target"
        self.src.mkdir()
        for name,data in {"DEVELOP.md":"Read requirements and run tests.",
                          "requirements.md":"R1: return 1.",
                          "status.md":"Next: R2.",
                          "app.py":"def value(): return 1\n",
                          "test_app.py":"from app import value\nassert value()==1\n",
                          "secret.txt":"not selected"}.items():
            (self.src/name).write_text(data)
        self.spec={"project":"demo","forge_commit":None,"entrypoint":"DEVELOP.md",
                   "context_paths":["DEVELOP.md","requirements.md","status.md"],
                   "artifact_paths":["app.py","test_app.py"],"next_actions":["R2"],
                   "blockers":[],"parent_sha256":None}
        self.old=self.base/"old.zip"

    def snapshot(self):
        return capture(self.src,self.spec,self.old)

    def test_deterministic_and_selective(self):
        a=self.snapshot()
        b=capture(self.src,self.spec,self.base/"other.zip")
        self.assertEqual(a,b)
        self.assertEqual(a["file_count"],5)
        self.assertFalse(a["approval_verified"])
        with zipfile.ZipFile(self.old) as z:
            self.assertNotIn("files/secret.txt",z.namelist())
        self.assertEqual(verify(self.old,a["bundle_sha256"]),a)
        with self.assertRaises(FileExistsError):
            self.snapshot()

    def test_two_revisions_resume_no_git(self):
        a=self.snapshot()
        restored=self.base/"restored"
        restore(self.old,restored,a["bundle_sha256"])
        env={**os.environ,"PATH":str(self.base/"no-executables")}
        def run(path):
            return subprocess.run([sys.executable,"-E","-s","-B","test_app.py"],cwd=path,env=env,
                                  capture_output=True,timeout=15)
        self.assertEqual(run(restored).returncode,0)
        self.assertTrue((restored/"DEVELOP.md").is_file())
        self.assertFalse((restored/".git").exists())
        self.assertFalse((restored/"secret.txt").exists())
        (restored/"test_app.py").write_text("from app import value\nassert value()==2\n")
        self.assertNotEqual(run(restored).returncode,0)
        (restored/"app.py").write_text("def value(): return 2\n")
        (restored/"requirements.md").write_text("R2: return 2.")
        (restored/"status.md").write_text("R2 complete; next: review.")
        self.assertEqual(run(restored).returncode,0)
        spec=copy.deepcopy(self.spec)
        spec["parent_sha256"]=a["bundle_sha256"]
        new=self.base/"new.zip"
        b=capture(restored,spec,new)
        r=compare(self.old,new,a["bundle_sha256"],b["bundle_sha256"])
        self.assertEqual(r["changed"],["app.py","requirements.md","status.md","test_app.py"])
        self.assertTrue(r["artifact_revision_changed"])
        again=self.base/"again"
        restore(new,again,b["bundle_sha256"])
        self.assertEqual(run(again).returncode,0)
        self.assertEqual((self.src/"app.py").read_text(),"def value(): return 1\n")
        self.assertFalse((again/"forge_workspace.py").exists())
        print("Git-free workspace calibration: two versions, red/green, restored target tests, no Forge or Git required by product")

    def test_context_only_change(self):
        a=self.snapshot()
        (self.src/"status.md").write_text("Updated progress.")
        spec={**self.spec,"parent_sha256":a["bundle_sha256"]}
        new=self.base/"new.zip"
        b=capture(self.src,spec,new)
        r=compare(self.old,new,a["bundle_sha256"],b["bundle_sha256"])
        self.assertFalse(r["artifact_revision_changed"])
        self.assertFalse(r["execution_verified"])
        self.assertEqual(r["changed"],["status.md"])

    def test_no_overwrite_and_wrong_hash(self):
        a=self.snapshot()
        with self.assertRaises(ValueError):
            verify(self.old,"0"*64)
        with self.assertRaises(FileExistsError):
            restore(self.old,self.src,a["bundle_sha256"])
        with self.assertRaises(ValueError):
            capture(self.src,self.spec,self.src/"inside.zip")
        self.assertFalse((self.src/"inside.zip").exists())

    def test_unsafe_path_or_link(self):
        (self.src/"alias").symlink_to(self.src/"app.py")
        for bad in ("../outside","/tmp/x","a//b",".git/config","alias","APP.py","app.py/x"):
            with self.subTest(bad=bad),self.assertRaises((ValueError,OSError)):
                capture(self.src,{**self.spec,"artifact_paths":["app.py",bad]},self.old)

    def test_reject_extra_archive_entry_even_with_matching_supplied_hash(self):
        self.snapshot()
        with zipfile.ZipFile(self.old,"a") as z:
            z.writestr("../extra","data")
        with self.assertRaises(ValueError):
            verify(self.old,sha(self.old.read_bytes()))

    def test_wrong_parent_and_wrong_project(self):
        a=self.snapshot()
        for index,spec in enumerate([{**self.spec,"parent_sha256":"0"*64},
                    {**self.spec,"project":"other","parent_sha256":a["bundle_sha256"]}]):
            p=self.base/f"other-{index}.zip"
            b=capture(self.src,spec,p)
            with self.assertRaises(ValueError):
                compare(self.old,p,a["bundle_sha256"],b["bundle_sha256"])

    def test_limit(self):
        (self.src/"app.py").write_bytes(b"x"*(MAX_FILE+1))
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_guidance_common_and_optional(self):
        for path in ("bootstrap/adaptive-operations.md","bootstrap/workspace-snapshot.md"):
            self.assertIn(path,REFERENCES)
        self.assertIn("bootstrap/adaptive-operations.md",CORE)
        for entry in ("START.md","distribution/SKILL.md","bootstrap/portable-project.md","bootstrap/continuity.md"):
            self.assertIn("adaptive-operations.md",(ROOT/entry).read_text())

    def test_metadata_changes_not_hidden(self):
        a=self.snapshot()
        spec={**self.spec,"parent_sha256":a["bundle_sha256"],"next_actions":["different"],"blockers":["review"]}
        p=self.base/"next.zip"
        b=capture(self.src,spec,p)
        self.assertEqual(b["next_actions"],["different"])
        self.assertEqual(b["blockers"],["review"])
        r=compare(self.old,p,a["bundle_sha256"],b["bundle_sha256"])
        self.assertEqual(r["changed"],[])
        self.assertEqual(r["metadata_changed"],["blockers","next_actions"])
        self.assertFalse(r["approval_verified"])

    def test_local_git_migration_roundtrip(self):
        from forge_integrate import git
        spec={**self.spec,"forge_commit":"a"*40}
        a=capture(self.src,spec,self.old)
        candidate=self.base/"git-target"
        info=restore(self.old,candidate,a["bundle_sha256"])
        self.assertEqual(info["forge_commit"],"a"*40)
        self.assertEqual(info["next_actions"],["R2"])
        git(candidate,"init","-q")
        git(candidate,"config","user.name","Calibration")
        git(candidate,"config","user.email","calibration@example.invalid")
        git(candidate,"add",".")
        git(candidate,"commit","-qm","import selected assets")
        original=git(candidate,"rev-parse","HEAD").decode().strip()
        # Explicit new requirement, then new test and implementation.
        (candidate/"requirements.md").write_text("R2: return 2.")
        (candidate/"test_app.py").write_text("from app import value\nassert value()==2\n")
        (candidate/"app.py").write_text("def value(): return 2\n")
        (candidate/"status.md").write_text("R2 done; review.")
        git(candidate,"add",".")
        git(candidate,"commit","-qm","R2")
        self.assertNotEqual(git(candidate,"rev-parse","HEAD").decode().strip(),original)
        run=lambda path: subprocess.run([sys.executable,"-E","-s","-B","test_app.py"],
                            cwd=path,capture_output=True,timeout=15)
        self.assertEqual(run(candidate).returncode,0)
        p=self.base/"after-git.zip"
        spec={**spec,"parent_sha256":a["bundle_sha256"],"next_actions":["review"]}
        b=capture(candidate,spec,p)
        r=compare(self.old,p,a["bundle_sha256"],b["bundle_sha256"])
        self.assertFalse(r["forge_commit_changed"])
        self.assertEqual(r["metadata_changed"],["next_actions"])
        restored=self.base/"without-git"
        restore(p,restored,b["bundle_sha256"])
        self.assertFalse((restored/".git").exists())
        self.assertEqual(run(restored).returncode,0)
        self.assertEqual((self.src/"requirements.md").read_text(),"R1: return 1.")
        print("Workspace migration calibration: selected assets -> local Git -> selected assets; fixed Forge pin, product tests rerun")

    def test_reacquired_directory_check_and_resume(self):
        from forge_workspace import check,resume
        a=self.snapshot()
        pin=a["bundle_sha256"]
        dest=self.base/"restored-check"
        restore(self.old,dest,pin)
        r=check(dest,self.old,pin)
        self.assertEqual(r["content_check"],"match")
        self.assertFalse(r["target_current_verified"])
        (dest/"app.py").write_text("human changed")
        (dest/"status.md").unlink()
        (dest/"test_app.py").unlink()
        (dest/"test_app.py").symlink_to(dest/"app.py")
        r=check(dest,self.old,pin)
        self.assertEqual(r["content_check"],"review_required")
        self.assertEqual({x["path"]:x["state"] for x in r["files"]},
            {"DEVELOP.md":"match","requirements.md":"match","app.py":"changed",
             "status.md":"missing","test_app.py":"unavailable"})
        self.assertEqual((dest/"app.py").read_text(),"human changed")
        report=resume(self.old,pin)
        self.assertIn("DEVELOP.md",report["resume_prompt"])
        self.assertEqual(report["next_actions"],["R2"])
        self.assertFalse(report["resume_executed"])
        self.assertTrue(report["next_actions_are_proposals"])
        with self.assertRaises(ValueError):
            resume(self.old,"0"*64)
