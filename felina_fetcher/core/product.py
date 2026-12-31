"""Engine-local identity projection retained for workspace settings and logs."""
from dataclasses import dataclass
from .paths import locations
from .payload import metadata, sha, package_root, manifest_path

@dataclass(frozen=True)
class EngineIdentity:
    component_id: str
    version: str
    repository: str
    fingerprint: str
    @property
    def config_id(self): return self.component_id
    @property
    def desktop_id(self): return self.component_id
    def log_name(self): return self.component_id+'-crash-diagnostic.log'
    def config_directory(self): return locations()['config']/'engines'


def engine_identity(root):
    root=package_root(root)
    m=metadata(root)
    return EngineIdentity(m['id'],m['version'],m['repository'],sha(manifest_path(root)))
