"""Standalone source, PNG and machine-contract checks. No Blender needed."""
import binascii
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import os
from unittest.mock import patch
import tempfile
import unittest
import zlib

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts'/'unslop.py'

def invoke(*args):
    r=subprocess.run([sys.executable,'-B',str(CLI),*map(str,args)],capture_output=True,text=True,timeout=15)
    return r.returncode,json.loads(r.stdout)

def chunk(tag,data):
    return struct.pack('>I',len(data))+tag+data+struct.pack('>I',binascii.crc32(tag+data)&0xffffffff)

class ContractTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
    def script(self,text):
        p=self.root/'code.py';p.write_text(text);return invoke('review-python',p)
    def test_ast_positive_negative_and_aliases(self):
        _,r=self.script('import bpy as b\nb.ops.object.select_all()\n');self.assertEqual(r['findings'][0]['class_id'],'BU-17')
        _,r=self.script('from bpy import data as d\nd.meshes.remove(m)\n');self.assertEqual(r['findings'][0]['class_id'],'BU-19')
        _,r=self.script('mesh = obj.to_mesh()\n');self.assertEqual(r['findings'][0]['class_id'],'BU-18')
        _,r=self.script('text = "bpy.ops.object.delete()"\n');self.assertEqual(r['findings'],[])
        for source in ('data =\n','return 7\n'):
            code,r=self.script(source);self.assertEqual((code,r['status']),(1,'FAIL'))
            self.assertEqual(r['findings'],[])
            self.assertIn('syntax_error',r['data'])
    def test_data_not_instructions(self):
        x=self.root/'changed'
        _,r=self.script(f'from pathlib import Path\nPath({str(x)!r}).touch()\n')
        self.assertFalse(x.exists());self.assertEqual(r['data']['gates_C_D_E'],'NOT_VERIFIED')
    def test_example_case(self):
        self.assertEqual(invoke('verify-case',ROOT/'examples/ownership/case.json')[1]['data']['verdict'],'EVIDENCE_COMPLETE')
    def test_case_wrong_digest_and_claim(self):
        dst=self.root/'case';shutil.copytree(ROOT/'examples/ownership', dst)
        file=dst/'case.json';c=json.loads(file.read_text());c['visual_required']=True;file.write_text(json.dumps(c))
        self.assertEqual(invoke('verify-case',file)[1]['data']['verdict'],'HOLD')
        (dst/'after.json').write_text('{}')
        self.assertEqual(invoke('verify-case',file)[0],1)
    def test_duplicate_json_keys(self):
        p=self.root/'case.json';p.write_text('{"case_id":"old","case_id":"new"}')
        self.assertEqual(invoke('verify-case',p)[0],2)
    def test_indexed_png_filters_and_wrong_palette_index(self):
        # Sub predictor: first pixel 1, second pixel 1 is stored as delta 0.
        header=struct.pack('>IIBBBBB',2,1,8,3,0,0,0)
        def png(samples):
            return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'PLTE',b'\0\0\0\xff\xff\xff')+chunk(b'IDAT',zlib.compress(samples))+chunk(b'IEND',b'')
        scene=self.root/'job.blend';scene.write_bytes(b'opaque job revision; never opened by the PNG checker')
        f=self.root/'sample.png';f.write_bytes(png(b'\x01\x01\x00'))
        argv=('record-frame',f,'--scene',scene,'--frame','5')
        self.assertEqual(invoke(*argv)[0],0)
        f.write_bytes(png(b'\x01\x01\x01'))
        self.assertEqual(invoke(*argv)[0],1)
    def test_frame_manifest_does_not_ignore_unknown_fields(self):
        header=struct.pack('>IIBBBBB',1,1,8,0,0,0,0)
        scene=self.root/'shot.blend';scene.write_bytes(b'job revision')
        frame=self.root/'shot.png'
        frame.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(b'\0\x40'))+chunk(b'IEND',b''))
        args=(frame,'--scene',scene,'--frame',1)
        manifest=invoke('record-frame',*args)[1]['data'];manifest['camera']='Unverified'
        path=self.root/'expected.json';path.write_text(json.dumps(manifest))
        self.assertEqual(invoke('check-frame',*args,'--manifest',path)[0],2)
    def test_missing_null_and_boolean_delta(self):
        sys.path.insert(0,str(ROOT/'scripts'))
        try:
            from contracts import differences
            delta=differences({"enabled":False},{"enabled":0,"unset":None})
            self.assertEqual(len(delta),2)
            self.assertEqual(delta[1],{"path":["unset"],"before":None,"after":None,
                                       "before_present":False,"after_present":True})
        finally:
            sys.path.pop(0)
    def test_subprocess_environment_is_minimal(self):
        # A stand-in executable receives only a synthetic variable; no real secret is inspected.
        from types import SimpleNamespace
        sys.path.insert(0,str(ROOT/'scripts'))
        try:
            from scene import call
            captured={}
            def runner(cmd,**kwargs):
                captured['has_sentinel']='UNSLOP_SAMPLE_CREDENTIAL' in kwargs['env']
                req=json.loads(Path(cmd[-1]).read_text())
                Path(req['result']).write_text('{"ok":true,"data":{}}')
                return SimpleNamespace(returncode=0)
            with patch.dict(os.environ,{"UNSLOP_SAMPLE_CREDENTIAL":"artificial-fixture"}),patch("scene.subprocess.run",runner):
                call(SimpleNamespace(blender=sys.executable,threads=1,timeout=10),{"op":"hello"})
            self.assertFalse(captured['has_sentinel'])
        finally:
            sys.path.pop(0)
    def test_malformed_budget(self):
        self.assertEqual(invoke('--threads','0','capabilities')[0],2)
    def test_refuse_symlink(self):
        source=self.root/'genuine.py';source.write_text('pass\n')
        link=self.root/'link.py';link.symlink_to(source)
        self.assertEqual(invoke('review-python',link)[0],2)

if __name__=='__main__':unittest.main()
