"""Dynamic lazy workspace registry; no package installation."""
from dataclasses import dataclass
from importlib.util import find_spec
from importlib.metadata import version, PackageNotFoundError
import re
from pathlib import Path
from typing import Callable
from .payload import API_VERSION, require_engine_api, code_directory

@dataclass(frozen=True)
class EngineSpec:
    id: str
    name: str
    version: str
    logo: Path
    describe_workspace: Callable
    modules: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    optional_dependencies: tuple[str, ...] = ()
    version_requirements: tuple[tuple[str, str, str], ...] = ()
    contract_version: int = API_VERSION
    commands: tuple[tuple[str, Callable], ...] = ()
    documentation: Path | None = None
    repository: str = ""
    source_package: str = ""
    source_directory: Path | None = None
    fingerprint: str = ""
    foundation_version: str = ""

@dataclass(frozen=True)
class EngineAvailability:
    state: str
    detail: str = ''

    @property
    def selectable(self):
        return self.state in ('Available', 'Loaded')

class EngineUnavailable(RuntimeError):
    pass

def version_diagnostics(requirements):
    """Informational checks for the project's explicit numeric ranges/pin.

    Metadata may be absent in frozen builds. Non-simple versions are reported
    as unverified rather than pretending to implement all of PEP 440.
    """
    messages = []
    def numeric(value):
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", value):
            return None
        parts = tuple(int(part) for part in value.split('.'))
        while len(parts) > 1 and parts[-1] == 0:
            parts = parts[:-1]
        return parts
    for distribution, minimum, maximum in requirements:
        required = f'>={minimum},<{maximum}' if maximum else f'=={minimum}'
        try:
            installed = version(distribution)
        except (PackageNotFoundError, OSError, ValueError):
            messages.append(f'{distribution}: version metadata unavailable (declared {required})')
            continue
        actual, lower = numeric(installed), numeric(minimum)
        upper = numeric(maximum) if maximum else None
        if actual is None:
            messages.append(f'{distribution} {installed}: compatibility not verified (declared {required})')
        elif (actual < lower or actual >= upper) if upper is not None else actual != lower:
            messages.append(f'{distribution} {installed}: outside declared {required}; compatibility unverified')
    return messages


class EngineRegistry:
    def __init__(self):
        self._specs = {}
        self._workspaces = {}
        self._availability = {}
        self._failures = {}

    def register(self, spec):
        require_engine_api(spec.contract_version)
        if spec.id in self._specs:
            raise ValueError(f'Duplicate engine: {spec.id}')
        self._specs[spec.id] = spec

    def specs(self):
        return tuple(self._specs.values())

    def availability(self, engine_id):
        if engine_id not in self._availability:
            self._availability[engine_id] = self._probe(engine_id)
        return self._availability[engine_id]

    def _probe(self, engine_id):
        spec = self._specs[engine_id]
        if engine_id in self._failures:
            return EngineAvailability('Load failed', self._failures[engine_id])
        if engine_id in self._workspaces:
            return EngineAvailability('Loaded', self._availability.get(engine_id, EngineAvailability('Loaded')).detail)
        try:
            for name in spec.modules:
                if spec.source_directory is not None:
                    leaf = name.rsplit('.',1)[-1]
                    directory = code_directory(spec.source_directory)
                    found = ((directory/(leaf+'.py')).is_file()
                             or (directory/leaf/'__init__.py').is_file()
                             or (leaf == 'entry' and (spec.source_directory/'entry.py').is_file()))
                else:
                    found = find_spec(name)
                if not found:
                    return EngineAvailability('Not present', 'Missing engine component: ' + name)
            missing = [name for name in spec.dependencies if find_spec(name) is None]
            if missing:
                return EngineAvailability('Dependency missing', ', '.join(missing))
            optional = [name for name in spec.optional_dependencies if find_spec(name) is None]
            details = ['Not yet loaded; imports and initialization not verified.']
            if optional:
                details.append('Optional capability dependency missing: ' + ', '.join(optional))
            details.extend(version_diagnostics(spec.version_requirements))
            detail = ' '.join(details)
            return EngineAvailability('Available', detail)
        except Exception as exc:
            return EngineAvailability('Load failed', f'{type(exc).__name__}: {exc}')

    def refresh(self):
        # Explicit rescan only; do not unload or retry a failed live workspace.
        from importlib import invalidate_caches
        invalidate_caches()
        self._failures = {key: value for key, value in self._failures.items() if key in self._workspaces}
        self._availability = {key: self._probe(key) for key in self._specs}

    def fail(self, engine_id, detail):
        self._failures[engine_id] = detail
        self._availability[engine_id] = EngineAvailability('Load failed', detail)

    def workspace(self, engine_id, host):
        status = self.availability(engine_id)
        if not status.selectable:
            raise EngineUnavailable(status.detail)
        if engine_id not in self._workspaces:
            try:
                from ..gui.universal_workspace import create_bound_workspace
                descriptor = self._specs[engine_id].describe_workspace()
                self._workspaces[engine_id] = create_bound_workspace(host, descriptor, engine_id)
            except Exception as exc:
                self.fail(engine_id, f'{type(exc).__name__}: {exc}')
                raise
            self._availability[engine_id] = EngineAvailability('Loaded', status.detail.replace('Not yet loaded; imports and initialization not verified.', 'Workspace initialized; operations not verified.'))
        return self._workspaces[engine_id]

    def existing_workspace(self, engine_id):
        return self._workspaces.get(engine_id)

    def workspaces(self):
        return tuple(self._workspaces.values())
