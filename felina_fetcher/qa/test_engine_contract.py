"""Headless API 2 regression tests; no real engine code or Qt required."""
import hashlib
import struct
import zlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from felina_fetcher.core import payload, discovery, paths
from felina_fetcher.core.engine_registry import EngineRegistry


def seal(root):
    m=root/payload.MANIFEST
    m.write_text(''.join(f'{payload.sha(f)}  {f.relative_to(root).as_posix()}\n'
                         for f in sorted(root.rglob('*')) if f.is_file() and f!=m and '__pycache__' not in f.parts))


def create(store, name='unseen', version='0.0.1', body=''):
    p=store/name
    p.mkdir(parents=True)
    for key,val in {'__init__.py':body, 'entry.py':'def create_workspace(host): return ("workspace",host)\ndef command(args): return int(args[0])\n',
                    'workspace.py':'pass\n','README.md':'fixture','LICENSE':'fixture','requirements.txt':'','logo.png':'fixture'}.items():
        (p/key).write_text(val)
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
    (p/'logo.png').write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,6,0,0,0))
                                +chunk(b'IDAT',zlib.compress(b'\0\0\0\0\xff'))+chunk(b'IEND',b''))
    m=dict(schema=2,id=name,name=name.title(),version=version,foundation_version='0.0.1',package=name,
           api_version=2,publisher_id='brunonlinespace',repository='https://github.com/pythoine/'+name,logo='logo.png',
           documentation='README.md',entry_point='entry:create_workspace',modules=['workspace'],
           dependencies=[],optional_dependencies=[],version_requirements=[],commands={'--'+name:'entry:command'})
    (p/'engine.json').write_text(json.dumps(m))
    seal(p)
    return p


class TestContract(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.user=self.root/'user'; self.local=self.root/'local'
        self.issues=[]
        self.addCleanup(lambda: [sys.modules.pop(k,None) for k in tuple(sys.modules) if k.startswith('felina_fetcher.engines.unseen')])
    def discover(self):
        return discovery.discover_specs(issues=self.issues, stores=(self.user,self.local))
    def archive(self,p):
        a=self.root/'payload.zip'
        with zipfile.ZipFile(a,'w') as z:
            for f in p.rglob('*'):
                if f.is_file(): z.write(f,f.relative_to(p.parent).as_posix())
        return a
    def test_empty_does_not_create_folders(self):
        self.assertEqual(self.discover(),())
        self.assertFalse(self.user.exists())
        self.assertFalse(self.local.exists())
    def test_precedence_and_metadata_only(self):
        create(self.local,version='0.0.1')
        p=create(self.user,version='0.0.2',body='raise RuntimeError("executed prematurely")')
        spec,=self.discover()
        self.assertEqual(spec.version,'0.0.2')
        self.assertEqual(spec.source_directory,p)
        reg=EngineRegistry(); reg.register(spec)
        self.assertTrue(reg.availability(spec.id).selectable)
        self.assertNotIn('felina_fetcher.engines.unseen',sys.modules)
        with self.assertRaises(RuntimeError): reg.workspace(spec.id,None)
    def test_bad_preferred_never_falls_back(self):
        create(self.local)
        p=create(self.user)
        (p/'entry.py').write_text('corrupt')
        self.assertEqual(self.discover(),())
        self.assertTrue(self.issues)
    def test_duplicate_directory_case(self):
        create(self.user)
        if os.name=='nt': self.skipTest('case-insensitive filesystem')
        shutil.copytree(self.user/'unseen',self.user/'UNSEEN')
        self.assertEqual(self.discover(),())
        self.assertTrue(self.issues)
    def test_unknown_activation_and_command(self):
        p=create(self.user)
        spec,=self.discover()
        reg=EngineRegistry(); reg.register(spec)
        self.assertTrue(reg.availability(spec.id).selectable)
        self.assertEqual(reg.workspace(spec.id,'host'),('workspace','host'))
        self.assertEqual(discovery.dispatch_command(['--unseen','7'],(spec,)),7)
        self.assertEqual(discovery.dispatch_command(['--engine-command','unseen',spec.fingerprint,'--unseen','8'],(spec,)),8)
        self.assertEqual(discovery.dispatch_command(['--engine-command','unseen','bad','--unseen','8'],(spec,)),2)
    def test_changed_before_activation_refused(self):
        p=create(self.user)
        spec,=self.discover()
        (p/'entry.py').write_text('corrupt')
        with self.assertRaises(ValueError): spec.create_workspace(None)
    def test_install_and_duplicate_protection(self):
        p=create(self.local)
        a=self.archive(p)
        original=a.read_bytes()
        dest=payload.install_engine(a,self.user)
        self.assertEqual(payload.validate(dest)[0]['id'],'unseen')
        self.assertEqual(a.read_bytes(),original)
        with self.assertRaises(ValueError): payload.install_engine(a,self.user)
        self.assertTrue((dest/'engine.json').exists())
        self.assertEqual(list(self.user.iterdir()),[dest])
    def test_existing_portable_blocks_install(self):
        p=create(self.local)
        with self.assertRaises(ValueError):payload.install_engine(self.archive(p),self.user,other_stores=(self.local,))
        self.assertEqual(list(self.user.iterdir()),[])
    def test_zip_traversal_and_corruption(self):
        a=self.root/'bad.zip'
        with zipfile.ZipFile(a,'w') as z:z.writestr('../escaped','x')
        with self.assertRaises(ValueError):payload.install_engine(a,self.user)
        self.assertFalse((self.root/'escaped').exists())
        p=create(self.local)
        (p/'entry.py').write_text('corrupt')
        with self.assertRaises(ValueError):payload.install_engine(self.archive(p),self.user)
        self.assertEqual(list(self.user.iterdir()),[])
    def test_api3_metadata_is_lazy_and_accepted(self):
        p=create(self.user,body='raise RuntimeError("executed prematurely")')
        m=json.loads((p/'engine.json').read_text())
        m['api_version']=3
        (p/'engine.json').write_text(json.dumps(m)); seal(p)
        spec,=self.discover()
        self.assertEqual(spec.contract_version,3)
        self.assertNotIn('felina_fetcher.engines.unseen',sys.modules)
        self.assertEqual(payload.validate(p)[0]['api_version'],3)

    def test_api_mismatch(self):
        p=create(self.user)
        m=json.loads((p/'engine.json').read_text());m['api_version']=99
        (p/'engine.json').write_text(json.dumps(m));seal(p)
        self.assertEqual(self.discover(),())
        self.assertIn('Unsupported',self.issues[0][1])
    def test_duplicate_metadata_keys(self):
        p=create(self.user)
        t=(p/'engine.json').read_text().replace('"schema": 2','"schema": 2,"schema": 2')
        (p/'engine.json').write_text(t);seal(p)
        self.assertEqual(self.discover(),())
        self.assertIn('Duplicate JSON',self.issues[0][1])
    def test_paths(self):
        with patch.dict(os.environ,{'XDG_DATA_HOME':str(self.root),'XDG_CONFIG_HOME':str(self.root)},clear=True):
            if sys.platform!='win32':
                self.assertEqual(paths.user_engine_root(),self.root/'brunonlinespace/felina-fetcher/engines')
            self.assertEqual(paths.host_entrypoint().name,'main.py')
        exe=self.root/'host.exe';exe.touch()
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'executable',str(exe)),patch.dict(os.environ,{},clear=True):
            self.assertEqual(paths.application_engine_root(),self.root/'engines')
            self.assertEqual(paths.host_command('--version'),[str(exe),'--version'])
        appimage=self.root/'Felina.AppImage';appimage.touch()
        with patch.object(sys,'frozen',True,create=True),patch.dict(os.environ,{'APPIMAGE':str(appimage)},clear=True):
            if sys.platform!='win32':self.assertEqual(paths.application_engine_root(),self.root/'engines')
    def test_dependency_missing(self):
        p=create(self.user)
        m=json.loads((p/'engine.json').read_text());m['dependencies']=['unavailable_test_dependency_934']
        (p/'engine.json').write_text(json.dumps(m));seal(p)
        spec,=self.discover()
        reg=EngineRegistry();reg.register(spec)
        self.assertEqual(reg.availability(spec.id).state,'Dependency missing')

if __name__=='__main__':unittest.main(verbosity=2)
