"""Repository archive normalization without a host engine catalogue."""
from pathlib import Path
import json
import runpy
import stat
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from felina_fetcher.core import payload, discovery
from felina_fetcher.core.workspace_spec import validate_workspace

fixtures = runpy.run_path(str(Path(__file__).with_name("test_engine_contract.py")))
create = fixtures["create"]
seal = fixtures["seal"]


class RepositoryZIPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.user = self.base / "installed"
        self.source = create(self.base / "source", "brandnewarchive")
        self.addCleanup(self.remove_modules)

    def remove_modules(self):
        for key in tuple(sys.modules):
            if key.startswith("felina_fetcher.engines.brandnewarchive"):
                sys.modules.pop(key, None)

    def archive(self, prefix="", *, files=None, extras=()):
        a = self.base / "downloaded.zip"
        with zipfile.ZipFile(a, "w") as z:
            if prefix:
                # Git's ZIP format includes explicit wrapper-directory entries.
                z.writestr(prefix.rstrip("/") + "/", "")
            for f in self.source.rglob("*"):
                if f.is_file() and (files is None or f.name in files):
                    z.write(f, prefix + f.relative_to(self.source).as_posix())
            for path, value in extras:
                z.writestr(path, value)
        return a

    def verify(self, archive):
        before = archive.read_bytes()
        installed = payload.install_engine(archive, self.user)
        self.assertEqual(installed, self.user / self.source.name)
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual({p.relative_to(installed):p.read_bytes() for p in installed.rglob("*") if p.is_file()},
                         {p.relative_to(self.source):p.read_bytes() for p in self.source.rglob("*") if p.is_file()})
        spec, = discovery.discover_specs(stores=(self.user,))
        self.assertEqual(spec.source_directory, installed)
        self.assertEqual(spec.id, self.source.name)
        self.assertEqual(spec.contract_version, 3)
        self.assertEqual(list(self.user.iterdir()), [installed])
        return spec

    def reject(self, archive, error=None):
        with self.assertRaisesRegex(ValueError, error or ".+"):
            payload.install_engine(archive, self.user)
        self.assertEqual(list(self.user.iterdir()), [])

    def test_download_zip_main_and_new_identity_dispatch(self):
        spec = self.verify(self.archive("brandnewarchive-main/"))
        self.assertNotIn("felina_fetcher.engines.brandnewarchive", sys.modules)
        desc = spec.describe_workspace()
        self.assertIs(validate_workspace(desc, spec.id), desc)
        self.assertEqual(discovery.dispatch_command(["--brandnewarchive","7"],(spec,)),7)

    def test_arbitrary_branch_or_commit_wrapper(self):
        self.verify(self.archive("unrelated-repository-c2d41d903e6f/"))

    def test_flat_archive(self):
        self.verify(self.archive())

    def test_existing_canonical_zip(self):
        self.verify(self.archive("brandnewarchive/"))

    def test_nested_repository_ignores_outer_files(self):
        self.verify(self.archive("repository-topic/brandnewarchive/",
                                 extras=(("repository-topic/README.md","outer documentation"),
                                         ("repository-topic/.github/workflows/check.yml","repo-only"),
                                         ("repository-topic/.gitignore","repo-only"))))
        self.assertFalse((self.user/"brandnewarchive"/".github").exists())

    def test_metadata_not_directory_spelling(self):
        meta = json.loads((self.source/"engine.json").read_text())
        meta["id"] = "brandnew-archive"
        meta["repository"] = "https://github.com/brunonlinespace/brandnew-archive"
        meta["package"] = "brandnew_archive"
        (self.source/"engine.json").write_text(json.dumps(meta))
        seal(self.source)
        dest = payload.install_engine(self.archive("anything-main/"), self.user)
        self.assertEqual(dest.name, "brandnew_archive")
        self.assertEqual(payload.validate(dest)[0]["id"], "brandnew-archive")

    def test_mismatched_manual_directory_stays_rejected(self):
        self.source.rename(self.source.with_name("brandnewarchive-main"))
        with self.assertRaisesRegex(ValueError,"directory mismatch"):
            payload.validate(self.source.with_name("brandnewarchive-main"))

    def test_install_does_not_import(self):
        (self.source/"__init__.py").write_text('raise RuntimeError("must not execute during install or discovery")')
        seal(self.source)
        self.verify(self.archive("brandnewarchive-main/"))
        self.assertNotIn("felina_fetcher.engines.brandnewarchive", sys.modules)

    def test_checksum_corruption_stays_rejected(self):
        (self.source/"entry.py").write_text("modified")
        self.reject(self.archive("brandnewarchive-main/"),"checksum mismatch")

    def test_missing_manifest_stays_rejected(self):
        (self.source/payload.MANIFEST).unlink()
        self.reject(self.archive("brandnewarchive-main/"),"Missing/unsafe engine file")

    def test_unmanifested_payload_file_stays_rejected(self):
        self.reject(self.archive("brandnewarchive-main/",extras=(("brandnewarchive-main/extra.py","unexpected"),)),
                    "manifest coverage mismatch")

    def test_multiple_packages_are_ambiguous(self):
        extras = tuple(("repo-main/second/"+f.relative_to(self.source).as_posix(), f.read_bytes())
                       for f in self.source.rglob("*") if f.is_file())
        self.reject(self.archive("repo-main/brandnewarchive/",extras=extras),"exactly one engine.json")

    def test_multiple_archive_roots_are_rejected(self):
        self.reject(self.archive("repo-main/",extras=(("other/README.md","unexpected"),)),
                    "Expected one API 3 engine")

    def test_missing_metadata(self):
        self.reject(self.archive("repo-main/",files={"README.md"}),"exactly one engine.json")

    def test_traversal_outside_selected_package(self):
        self.reject(self.archive("repo-main/brandnewarchive/",extras=(("repo-main/../escaped","no"),)),
                    "Unsafe relative path")
        self.assertFalse((self.base/"escaped").exists())

    def test_symlink_outside_selected_package(self):
        info = zipfile.ZipInfo("repo-main/link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.reject(self.archive("repo-main/brandnewarchive/",extras=((info,"/tmp/escape"),)),
                    "Linked or special ZIP member")

    def test_unsafe_declared_package_name(self):
        meta = json.loads((self.source/"engine.json").read_text())
        meta.update(id="con",package="con",repository="https://github.com/brunonlinespace/con")
        (self.source/"engine.json").write_text(json.dumps(meta))
        seal(self.source)
        self.reject(self.archive("repo-main/"),"Nonportable path")

    def test_invalid_publisher_stays_rejected(self):
        meta = json.loads((self.source/"engine.json").read_text())
        meta["publisher_id"] = "untrusted"
        (self.source/"engine.json").write_text(json.dumps(meta))
        seal(self.source)
        self.reject(self.archive("repo-main/"),"publisher or repository identity")

    def test_inconsistent_identity_stays_rejected(self):
        meta = json.loads((self.source/"engine.json").read_text())
        meta["package"] = "wrong"
        (self.source/"engine.json").write_text(json.dumps(meta))
        seal(self.source)
        self.reject(self.archive("repo-main/"),"identity/package mismatch")

    def test_api2_inside_wrapper_rejected(self):
        meta = json.loads((self.source/"engine.json").read_text())
        meta["api_version"] = 2
        (self.source/"engine.json").write_text(json.dumps(meta))
        seal(self.source)
        self.reject(self.archive("repo-main/"),"API 2")

    def test_existing_canonical_package_never_overwritten(self):
        self.verify(self.archive("repo-main/"))
        a = self.archive("repo-dev/")
        with self.assertRaisesRegex(ValueError,"already installed"):
            payload.install_engine(a,self.user)
        self.assertEqual(list(self.user.iterdir()),[self.user/self.source.name])
        payload.validate(self.user/self.source.name)

    def test_existing_other_store_blocks_repository_install(self):
        with self.assertRaisesRegex(ValueError,"already installed"):
            payload.install_engine(self.archive("repo-main/"),self.user,other_stores=(self.source.parent,))
        self.assertEqual(list(self.user.iterdir()),[])


if __name__ == "__main__":
    unittest.main(verbosity=2)
