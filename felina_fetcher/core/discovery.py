"""Lindo API 3: metadata-only discovery, explicit package-local lazy loading."""
from collections import defaultdict
from importlib import import_module, invalidate_caches
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import sys
from .engine_registry import EngineSpec
from .paths import engine_stores
from .payload import validate, API_VERSION, repository_url, code_directory

CONTRACT_VERSION = API_VERSION
NAMESPACE = 'felina_fetcher.engines'


def _load_package(root, meta, fingerprint):
    # Confirm the selected package still matches discovery before executing.
    name = NAMESPACE + '.' + meta['package']
    code = code_directory(root)
    existing = sys.modules.get(name)
    if existing is None:
        current, digest = validate(root)
        if current != meta or digest != fingerprint:
            raise RuntimeError('Engine changed after discovery; restart Felina Fetcher')
        namespace = import_module(NAMESPACE)
        spec = spec_from_file_location(name, code/'__init__.py', submodule_search_locations=[str(root), str(code)] if code != root else [str(root)])
        if spec is None or spec.loader is None:
            raise ImportError('Engine package loader unavailable')
        module = module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name, None)
            raise
        setattr(namespace,meta['package'],module)
        existing=module
    if Path(existing.__file__).resolve().parent != code.resolve():
        raise RuntimeError('Engine package already loaded from a different location; restart Felina Fetcher')
    return name


def _callable(root, meta, fingerprint, target):
    def invoke(*args):
        name = _load_package(root, meta, fingerprint)
        mod, attr = target.split(':')
        fn = getattr(import_module(name+'.'+mod), attr)
        if not callable(fn):
            raise TypeError('Declared engine entry is not callable')
        return fn(*args)
    return invoke


def _spec(root, m, fingerprint):
    return EngineSpec(
        id=m['id'], name=m['name'], version=m['version'],
        logo=root/m['logo'], describe_workspace=_callable(root,m,fingerprint,m['entry_point']),
        modules=tuple(NAMESPACE+'.'+m['package']+'.'+n for n in m['modules']),
        dependencies=tuple(m['dependencies']), optional_dependencies=tuple(m['optional_dependencies']),
        version_requirements=tuple(tuple(v) for v in m['version_requirements']),
        contract_version=m['api_version'],
        commands=tuple((flag,_callable(root,m,fingerprint,target)) for flag,target in m['commands'].items()),
        documentation=root/m['documentation'], repository=repository_url(m['id']),
        source_package=m['package'], source_directory=root, fingerprint=fingerprint,
        foundation_version=m['foundation_version'])


def discover_specs(*, issues=None, stores=None):
    """User store is first. Invalid preferred candidates block lower-priority fallback.

    Only regular immediate package directories with metadata are considered.
    Discovery never imports an engine or creates an engine directory.
    """
    if issues is None: issues=[]
    invalidate_caches()
    stores = engine_stores() if stores is None else tuple(Path(p) for p in stores)
    claimed=set()
    result=[]
    for store in dict.fromkeys(p.resolve() for p in stores):
        try:
            if not store.exists(): continue
            groups=defaultdict(list)
            for p in store.iterdir():
                if p.name.startswith('.') or p.name=='__pycache__' or not (p.is_dir() or p.is_symlink()):
                    continue
                groups[p.name.casefold()].append(p)
        except OSError as exc:
            issues.append((str(store),str(exc))); continue
        for key, candidates in sorted(groups.items()):
            if key in claimed: continue
            claimed.add(key)
            if len(candidates)!=1:
                issues.append((str(store/key),'Duplicate engine directory identity')); continue
            root=candidates[0]
            try:
                m,fingerprint=validate(root)
                result.append(_spec(root,m,fingerprint))
            except Exception as exc:
                issues.append((str(root),f'{type(exc).__name__}: {exc}'))
    return tuple(sorted(result,key=lambda s:s.name.casefold()))


def dispatch_command(args, specs):
    """Dispatch uniquely declared commands; workers may pin an exact manifest."""
    args=list(args)
    if args and args[0]=='--engine-command':
        if len(args)<4:
            return 2
        _, id, fingerprint, *args=args
        specs=[s for s in specs if s.id==id and s.fingerprint==fingerprint]
    matches=[(spec,handler) for spec in specs for flag,handler in spec.commands if args and flag==args[0]]
    if len(matches)!=1:
        print('Engine command unavailable or ambiguous: '+(args[0] if args else '(empty)'),file=sys.stderr)
        return 2
    spec,handler=matches[0]
    try:
        return handler(args[1:])
    except Exception as exc:
        from .diagnostics import redact
        print(redact(f'{spec.name} command unavailable: {type(exc).__name__}: {exc}'),file=sys.stderr)
        return 2
