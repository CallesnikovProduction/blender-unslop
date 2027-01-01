"""Optional live *local discovery* check. Does not start a model turn or log in."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


async def discover(work, codex):
    project = work/"project"; home=work/"home"; profile=home/".codex"
    profile.mkdir(parents=True)
    dest=project/".agents/skills/blender-unslop"
    shutil.copytree(ROOT/"skills/blender-unslop",dest,ignore=shutil.ignore_patterns("__pycache__"))
    # No service credentials or production settings enter this process.
    env={"HOME":str(home),"CODEX_HOME":str(profile),"PATH":os.environ["PATH"],"LANG":"C.UTF-8",
         "HTTP_PROXY":"http://127.0.0.1:9","HTTPS_PROXY":"http://127.0.0.1:9","NO_PROXY":""}
    subprocess_args = [codex,"app-server","--listen","stdio://"]
    proc=await asyncio.create_subprocess_exec(*subprocess_args,stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,cwd=project,env=env)
    async def send(obj):
        proc.stdin.write((json.dumps(obj)+"\n").encode());await proc.stdin.drain()
    async def reply(i):
        while True:
            raw=await asyncio.wait_for(proc.stdout.readline(),15)
            if not raw: raise RuntimeError("Codex discovery process exited")
            msg=json.loads(raw)
            if msg.get("id") == i:
                if msg.get("error"):raise RuntimeError(str(msg["error"])[:250])
                return msg.get("result")
    try:
        await send({"method":"initialize","id":1,"params":{"clientInfo":{"name":"blender_unslop_qa","version":"0"},"capabilities":{}}})
        await reply(1)
        await send({"method":"initialized"})
        await send({"method":"skills/list","id":2,"params":{"cwds":[str(project)],"forceReload":True}})
        result=await reply(2)
        return [(s["name"],Path(s["path"]).resolve()==(dest/"SKILL.md").resolve(),s.get("enabled"))
                for grp in result["data"] for s in grp["skills"] if s["name"]=="blender-unslop"]
    finally:
        if proc.returncode is None:
            proc.terminate()
            try: await asyncio.wait_for(proc.wait(),3)
            except asyncio.TimeoutError:proc.kill();await proc.wait()


class CodexDiscovery(unittest.TestCase):
    @unittest.skipUnless(shutil.which("codex"),"optional Codex runtime unavailable")
    def test_local_skills_list_finds_installed_skill(self):
        with tempfile.TemporaryDirectory() as td:
            rows=asyncio.run(discover(Path(td),shutil.which("codex")))
            self.assertEqual(rows,[("blender-unslop",True,True)])
