"""Verify complete portable skill layouts, without installing into a real profile."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/blender-unslop"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


class Distribution(unittest.TestCase):
    def test_readme_entrypoint_and_banner(self):
        data = (ROOT/"assets/banner.webp").read_bytes()
        self.assertEqual(data[:4],b"RIFF")
        self.assertLess(len(data), 600_000)
        self.assertEqual(data[8:12],b"WEBP")
        self.assertNotIn(b"EXIF",data[:128]); self.assertNotIn(b"XMP ",data[:128])
        self.assertIn("assets/banner.webp", (ROOT/"README.md").read_text())
        self.assertIn("MIT License", (ROOT/"LICENSE").read_text())

    def test_project_and_personal_install_layouts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for path in ("project/.agents/skills", "home/.agents/skills","project/.claude/skills"):
                with self.subTest(path=path):
                    dest=root/path/"blender-unslop"; shutil.copytree(SKILL,dest,ignore=IGNORE)
                    txt=(dest/"SKILL.md").read_text()
                    self.assertRegex(txt,r'(?m)^name:\s*blender-unslop\s*$')
                    self.assertRegex(txt,r'(?m)^description:\s*\S')
                    cli=dest/"scripts/unslop.py"
                    p=subprocess.run([sys.executable,str(cli),"--blender","qa-no-blender","capabilities"],
                                     cwd=root,check=True,capture_output=True,text=True,timeout=25)
                    self.assertEqual(json.loads(p.stdout)["data"]["background_check"],"UNAVAILABLE")
                    self.assertEqual((dest/"LICENSE").read_bytes(),(ROOT/"LICENSE").read_bytes())

    def test_relative_markdown_files_exist(self):
        failures=[]
        for p in [ROOT/"README.md",*sorted((ROOT/"docs").glob("*.md")),*sorted(SKILL.rglob("*.md")),
                  *sorted((ROOT/"tests").glob("*.md")),*sorted((ROOT/"fixtures").glob("*.md"))]:
            for value in re.findall(r"\]\(([^)\s]+)\)",p.read_text()):
                relative=value.split("#",1)[0]
                if not relative or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:",relative): continue
                if not (p.parent/relative).resolve().is_file(): failures.append((p.name,relative))
        self.assertEqual(failures,[])

    @unittest.skipUnless(os.environ.get("CODEX_SKILL_INSTALLER"), "optional official installer path not supplied")
    def test_official_git_installer_against_disposable_mirror(self):
        # Exercise ref + subdirectory and duplicate protection without a live download or profile.
        installer=Path(os.environ["CODEX_SKILL_INSTALLER"]).resolve(strict=True)
        with tempfile.TemporaryDirectory() as td:
            work=Path(td); mirror=work/"mirror"; mirror.mkdir(); home=work/"home";home.mkdir()
            env={**os.environ,"HOME":str(home),"GIT_CONFIG_GLOBAL":str(work/"gitconfig"),
                 "GIT_CONFIG_NOSYSTEM":"1","GIT_TERMINAL_PROMPT":"0","GIT_ALLOW_PROTOCOL":"file",
                 "CODEX_HOME":str(work/"isolated-codex")}
            def run(*args,ok=True):
                return subprocess.run(list(map(str,args)),env=env,text=True,capture_output=True,
                                      cwd=work,check=ok,timeout=40)
            run("git","init","-q","-b","main",mirror)
            shutil.copytree(SKILL,mirror/"skills/blender-unslop",ignore=IGNORE)
            run("git","-C",mirror,"add","skills")
            run("git","-C",mirror,"-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture")
            run("git","-C",mirror,"branch","release/blender-unslop")
            run("git","config","--global","url."+mirror.as_uri()+".insteadOf","https://github.com/fixture/fixture.git")
            for ref, suffix in (("main", "merged"), ("release/blender-unslop", "unmerged")):
                with self.subTest(ref=ref):
                    destination=work/("dest-"+suffix)
                    cmd=(sys.executable,installer,"--repo","fixture/fixture","--path","skills/blender-unslop",
                         "--ref",ref,"--method","git","--dest",destination)
                    run(*cmd)
                    self.assertEqual((destination/"blender-unslop/SKILL.md").read_bytes(), (SKILL/"SKILL.md").read_bytes())
                    self.assertNotEqual(run(*cmd,ok=False).returncode,0)
            if os.name=="posix":
                # Also run the exact README project-local recipe against this local mirror.
                env["TMPDIR"]=str(work)
                url="https://github.com/CallesnikovProduction/blender-unslop.git"
                run("git","config","--global","--add","url."+mirror.as_uri()+".insteadOf",url)
                recipe=re.search(r"(?ms)^   ```sh\n(.*?)^   ```",(ROOT/"README.md").read_text()).group(1)
                for ref, suffix in (("main","merged"),("release/blender-unslop","unmerged")):
                    with self.subTest(project_ref=ref):
                        project=work/("project-"+suffix)
                        project.mkdir()
                        command=recipe.replace("ref=main", "ref="+ref, 1)
                        p=subprocess.run(["sh","-c",command],cwd=project,env=env,text=True,capture_output=True,timeout=40)
                        self.assertEqual(p.returncode,0,p.stderr)
                        self.assertEqual((project/".agents/skills/blender-unslop/SKILL.md").read_bytes(),(SKILL/"SKILL.md").read_bytes())
                        retry=subprocess.run(["sh","-c",command],cwd=project,env=env,text=True,capture_output=True,timeout=40)
                        self.assertNotEqual(retry.returncode,0)
