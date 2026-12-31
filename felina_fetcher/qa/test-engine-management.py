"""Offline API 3 layout and engine removal contract; no real engines required."""
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from felina_fetcher.core import payload, discovery
from felina_fetcher.core.engine_registry import EngineRegistry

fixture = runpy.run_path(str(Path(__file__).with_name("test_engine_contract.py")))
create = fixture["create"]


def seal(root):
    manifest = payload.manifest_path(root)
    manifest.write_text("".join(f"{payload.sha(f)}  {f.relative_to(root).as_posix()}\n"
        for f in sorted(root.rglob("*")) if f.is_file() and f != manifest and "__pycache__" not in f.parts))


def split(root):
    code = root/"engine"
    code.mkdir()
    for f in list(root.iterdir()):
        if f.name not in {"entry.py", "engine.json", "README.md", "LICENSE", "engine"}:
            f.rename(code/f.name)
    m = json.loads((root/"engine.json").read_text())
    m["logo"] = "engine/"+m["logo"]
    (root/"engine.json").write_text(json.dumps(m))
    (code/"product.py").write_text((code/"product.py").read_text() +
        "\nfrom pathlib import Path\nfrom felina_fetcher.engine_api import engine_identity\n"
        "PRODUCT = engine_identity(Path(__file__).parent)\n")
    seal(root)
    return root


def archive(root, destination, prefix="arbitrary-repo-main/"):
    with zipfile.ZipFile(destination,"w") as z:
        for f in root.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f,prefix+f.relative_to(root).as_posix())
    return destination


class ManagementTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.u = self.root/"user"
        self.p = self.root/"portable"
        self.addCleanup(self.clear_modules)

    def clear_modules(self):
        for name in list(sys.modules):
            if name.startswith("felina_fetcher.engines.mgmt"):
                sys.modules.pop(name,None)

    def new(self, name="mgmtfixture"):
        return split(create(self.root/"build", name))

    def test_split_repository_install_load_and_command(self):
        source = self.new()
        dest = payload.install_engine(archive(source,self.root/"repo.zip"),self.u)
        spec, = discovery.discover_specs(stores=(self.u,self.p))
        self.assertEqual(spec.source_directory,dest)
        self.assertNotIn("felina_fetcher.engines.mgmtfixture",sys.modules)
        reg = EngineRegistry()
        reg.register(spec)
        self.assertEqual(reg.availability(spec.id).state,"Available")
        self.assertEqual(discovery.dispatch_command(["--mgmtfixture","17"],(spec,)),17)
        identity = sys.modules["felina_fetcher.engines.mgmtfixture.product"].PRODUCT
        self.assertEqual(identity.fingerprint,spec.fingerprint)
        self.assertEqual(identity.component_id,spec.id)
        self.assertEqual(spec.describe_workspace().engine_id,spec.id)
        self.assertEqual(spec.documentation,dest/"README.md")
        self.assertEqual(spec.logo,dest/"engine/logo.png")

    def test_legacy_engine_stays_supported(self):
        create(self.u,"mgmtlegacy")
        spec, = discovery.discover_specs(stores=(self.u,))
        self.assertEqual(discovery.dispatch_command(["--mgmtlegacy","9"],(spec,)),9)

    def test_reject_modified_split_entry(self):
        root=self.new()
        (root/"entry.py").write_text("raise AssertionError('unexpected')")
        with self.assertRaisesRegex(ValueError,"checksum"):
            payload.validate(root)

    def test_reject_ambiguous_split_entry(self):
        root=self.new()
        (root/"engine/entry.py").write_text("pass")
        seal(root)
        with self.assertRaisesRegex(ValueError,"Ambiguous"):
            payload.validate(root)

    def test_reject_unlisted_split_file(self):
        root=self.new()
        (root/"engine/extra.txt").write_text("unexpected")
        with self.assertRaisesRegex(ValueError,"coverage"):
            payload.validate(root)

    def test_reject_extra_root_file_even_if_manifested(self):
        root=self.new()
        (root/"extra.txt").write_text("unexpected")
        seal(root)
        with self.assertRaisesRegex(ValueError,"root entry"):
            payload.validate(root)

    def test_worker_fingerprint_refusal(self):
        root=self.new()
        spec,=discovery.discover_specs(stores=(root.parent,))
        self.assertEqual(discovery.dispatch_command(["--engine-command",spec.id,"wrong","--mgmtfixture","4"],(spec,)),2)
        self.assertNotIn("felina_fetcher.engines.mgmtfixture",sys.modules)

    def test_remove_selected_portable_or_user_only(self):
        path=split(create(self.p,"mgmtfixture"))
        shadow=create(self.u,"mgmtfixture")
        settings=self.root/"settings.ini"
        downloads=self.root/"downloads"
        settings.write_text("preferences")
        downloads.mkdir(); (downloads/"download.txt").write_text("user data")
        _, fp=payload.validate(path)
        payload.uninstall_engine(path,stores=(self.u,self.p),fingerprint=fp)
        self.assertFalse(path.exists())
        self.assertTrue(shadow.exists())
        self.assertEqual(settings.read_text(),"preferences")
        self.assertEqual((downloads/"download.txt").read_text(),"user data")

    def test_uninstall_rejects_outside_store(self):
        path=self.new()
        _,fp=payload.validate(path)
        with self.assertRaisesRegex(ValueError,"inside"):
            payload.uninstall_engine(path,stores=(self.u,self.p),fingerprint=fp)
        self.assertTrue(path.exists())

    def test_uninstall_rejects_changed_package(self):
        path=split(create(self.u,"mgmtfixture"))
        _,fp=payload.validate(path)
        (path/"README.md").write_text("different")
        seal(path)
        with self.assertRaisesRegex(ValueError,"changed"):
            payload.uninstall_engine(path,stores=(self.u,),fingerprint=fp)
        self.assertTrue(path.exists())
        self.assertFalse((self.u/".install-lock").exists())

    def test_uninstall_refuses_unlisted_download(self):
        path=split(create(self.u,"mgmtfixture"))
        _,fp=payload.validate(path)
        file=path/"engine/local-download.pdf"
        file.write_text("user data")
        with self.assertRaisesRegex(ValueError,"coverage"):
            payload.uninstall_engine(path,stores=(self.u,),fingerprint=fp)
        self.assertTrue(file.exists())

    def test_uninstall_rejects_symlink(self):
        path=self.new()
        self.u.mkdir()
        target=self.u/path.name
        try:
            target.symlink_to(path,target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            payload.uninstall_engine(target,stores=(self.u,),fingerprint=payload.validate(path)[1])
        self.assertTrue(path.exists())

    def test_store_lock_refuses_removal(self):
        path=split(create(self.u,"mgmtfixture"))
        _,fp=payload.validate(path)
        (self.u/".install-lock").mkdir()
        with self.assertRaisesRegex(ValueError,"busy"):
            payload.uninstall_engine(path,stores=(self.u,),fingerprint=fp)
        self.assertTrue(path.exists())

    def test_uninstall_rename_failure_keeps_package(self):
        path=split(create(self.u,"mgmtfixture"))
        _,fp=payload.validate(path)
        with patch.object(Path,"rename",side_effect=PermissionError("busy")):
            with self.assertRaises(PermissionError):
                payload.uninstall_engine(path,stores=(self.u,),fingerprint=fp)
        self.assertTrue(path.exists())
        self.assertEqual(list(self.u.iterdir()),[path])


if __name__=="__main__":
    unittest.main(verbosity=2)
