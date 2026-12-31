"""Offline engine package validation and non-overwriting transactional installation.

Checksums establish integrity, not publisher trust. Engine packages execute with
the privileges of Felina Fetcher; they are explicitly installed trusted code.
"""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import zlib
import tempfile
import zipfile

API_VERSION = 3
SUPPORTED_API_VERSIONS = (API_VERSION,)
META = 'engine.json'
MANIFEST = 'ENGINE_MANIFEST.sha256'
INTERNAL = 'engine'
PUBLIC_FILES = frozenset({'entry.py', META, 'README.md', 'LICENSE', INTERNAL})


def code_directory(root):
    # The two physical layouts use the same logical API 3 package namespace.
    root = Path(root)
    nested = root/INTERNAL
    if (nested/MANIFEST).is_file() or (not (root/'__init__.py').is_file() and nested.is_dir()):
        return nested
    return root


def manifest_path(root):
    return code_directory(root)/MANIFEST


def package_root(code_root):
    # Identity helper accepts the implementation directory as well as the
    # package root; this preserves existing engine-local __file__ callers.
    root = Path(code_root)
    if root.name == INTERNAL and (root.parent/META).is_file():
        return root.parent
    return root

ID = re.compile(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z')
VERSION = re.compile(r'[0-9]+(?:\.[0-9]+){2}\Z')
MODULE = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')
TARGET = re.compile(r'([A-Za-z_][A-Za-z0-9_]*):([A-Za-z_][A-Za-z0-9_]*)\Z')
COMMAND = re.compile(r'--[a-z0-9]+(?:-[a-z0-9]+)*\Z')
RESERVED = {'--version', '--felina-host-smoke-test', '--lindo-host-smoke-test',
            '--engine-command', '--compose-standalone', '--standalone-smoke-test'}
# Separate from the Suite application acceptance rules: bounded engine install.
MAX_ZIP = MAX_EXPANDED = 128 * 1024**2
MAX_FILES = 4096
MAX_METADATA = 64 * 1024
MAX_MANIFEST = 1024 * 1024


def _unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('Duplicate JSON key: ' + k)
        out[k] = v
    return out


def safe_relative(value):
    if not isinstance(value, str) or not value or '\\' in value or '\x00' in value:
        raise ValueError('Unsafe relative path')
    p = PurePosixPath(value)
    if p.is_absolute() or p.as_posix() != value or p == PurePosixPath('.') or '..' in p.parts:
        raise ValueError('Unsafe relative path: ' + value)
    for part in p.parts:
        if (part.rstrip(' .') != part or any(ord(c) < 32 or c in '<>:"|?*' for c in part)
                or part.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}):
            raise ValueError('Nonportable path: ' + value)
    return p


def _regular(root, rel):
    p = safe_relative(rel)
    f = root.joinpath(*p.parts)
    if any(q.is_symlink() for q in (f, *f.parents) if q != root.parent and q.is_relative_to(root)):
        raise ValueError('Linked engine path: ' + rel)
    if not f.is_file() or not f.resolve().is_relative_to(root.resolve()):
        raise ValueError('Missing/unsafe engine file: ' + rel)
    return f


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def _strings(value, field, regex=MODULE):
    if not isinstance(value, list) or any(not isinstance(x,str) or not regex.fullmatch(x) for x in value) or len(set(value)) != len(value):
        raise ValueError('Invalid ' + field)
    return value


def validate_png(path):
    if path.stat().st_size > 32*1024**2:
        raise ValueError('Engine logo too large')
    blob=path.read_bytes()
    if not blob.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Invalid PNG logo')
    offset=8
    first=True
    idat=False
    while offset+12<=len(blob):
        n=struct.unpack_from('>I',blob,offset)[0]
        end=offset+12+n
        if end>len(blob):
            break
        kind=blob[offset+4:offset+8]
        data=blob[offset+8:end-4]
        if zlib.crc32(kind+data)!=struct.unpack_from('>I',blob,end-4)[0]:
            raise ValueError('Invalid PNG logo CRC')
        if first:
            if kind!=b'IHDR' or n!=13 or not all(0<int.from_bytes(data[i:i+4],'big')<=4096 for i in (0,4)):
                raise ValueError('Invalid PNG logo header')
            first=False
        if kind==b'IDAT': idat=True
        if kind==b'IEND' and n==0 and end==len(blob) and idat:
            return
        offset=end
    raise ValueError('Incomplete PNG logo')


def require_engine_api(value):
    """Reject obsolete/future API before importing package code."""
    if type(value) is not int:
        raise ValueError('Invalid engine API; expected integer API 3')
    if value == 2:
        raise ValueError('Unsupported engine API 2: its independent GUI is retired. '
                         'Close all Felina Fetcher instances, replace this engine directory '
                         'with an API 3 release, and restart. Do not edit engine.json to bypass this check.')
    if value not in SUPPORTED_API_VERSIONS:
        raise ValueError(f'Unsupported engine API {value}; this host requires API {API_VERSION}. '
                         'Use a compatible engine and host release.')


def repository_url(engine_id):
    return "https://github.com/brunonlinespace/" + engine_id


def _metadata(root, *, require_directory_name):
    """Read and validate a declaration, independently of its archive wrapper when staging."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Engine directory is missing or linked')
    f = _regular(root, META)
    if f.stat().st_size > MAX_METADATA:
        raise ValueError('Engine metadata too large')
    m = json.loads(f.read_text(encoding='utf-8'), object_pairs_hook=_unique)
    required = {'schema','id','name','version','foundation_version','package','api_version',
                'publisher_id','repository','logo','documentation','entry_point','modules',
                'dependencies','optional_dependencies','version_requirements','commands'}
    if not isinstance(m, dict) or set(m) != required:
        raise ValueError('Invalid engine metadata fields')
    if type(m['schema']) is not int or m['schema'] != 2:
        raise ValueError('Unsupported engine schema; expected schema 2')
    require_engine_api(m['api_version'])
    for key in ('id','name','version','foundation_version','package','publisher_id','repository','logo','documentation','entry_point'):
        if not isinstance(m[key],str) or not m[key] or len(m[key])>512 or any(ord(c)<32 for c in m[key]):
            raise ValueError('Invalid engine ' + key)
    if not ID.fullmatch(m['id']) or m['package'] != m['id'].replace('-','_'):
        raise ValueError('Engine identity/package mismatch')
    safe_relative(m['package'])
    if require_directory_name and root.name != m['package']:
        raise ValueError('Engine identity/package/directory mismatch')
    if not VERSION.fullmatch(m['version']) or not VERSION.fullmatch(m['foundation_version']):
        raise ValueError('Expected ordinary three-part versions')
    if m['publisher_id'] != 'brunonlinespace' or m['repository'] not in {repository_url(m['id']), 'https://github.com/pythoine/' + m['id']}:
        raise ValueError('Unexpected engine publisher or repository identity')
    for key in ('modules','dependencies','optional_dependencies'):
        _strings(m[key], key)
    if set(m['dependencies']) & set(m['optional_dependencies']):
        raise ValueError('Conflicting dependency declarations')
    versions = m['version_requirements']
    if not isinstance(versions,list):
        raise ValueError('Invalid dependency ranges')
    for v in versions:
        if (not isinstance(v,list) or len(v)!=3 or any(not isinstance(x,str) for x in v)
                or not re.fullmatch(r'[A-Za-z0-9_.-]+',v[0])
                or not re.fullmatch(r'[0-9]+(?:\.[0-9]+)*',v[1])
                or (v[2] and not re.fullmatch(r'[0-9]+(?:\.[0-9]+)*',v[2]))):
            raise ValueError('Invalid dependency range')
    names = m['commands']
    if not isinstance(names, dict) or any(not COMMAND.fullmatch(k) or k in RESERVED or not isinstance(v,str) or not TARGET.fullmatch(v) for k,v in names.items()):
        raise ValueError('Invalid or reserved engine command')
    if not TARGET.fullmatch(m['entry_point']):
        raise ValueError('Invalid workspace entry point')
    code = code_directory(root)
    split = code != root
    if split:
        if code.is_symlink():
            raise ValueError('Linked engine implementation directory')
        # The split repository exposes just four public files and engine/.
        # Ignore interpreter-generated cache directories, not ordinary files.
        extras = {p.name for p in root.iterdir()} - PUBLIC_FILES - {'__pycache__'}
        if extras:
            raise ValueError('Unexpected split engine root entry: ' + ', '.join(sorted(extras)))
        for rel in ('entry.py', 'README.md', 'LICENSE'):
            _regular(root, rel)
        if (code/'entry.py').exists() or (code/'entry').exists():
            raise ValueError('Ambiguous split engine entry module')
    prefix = INTERNAL+'/' if split else ''
    for target in [m['entry_point'], *names.values()]:
        module = target.split(':')[0]
        _regular(root, ('' if module == 'entry' else prefix) + module + '.py')
    for module in m['modules']:
        if module == 'entry' and split:
            _regular(root, 'entry.py')
        elif (code/(module+'.py')).is_file():
            _regular(root, prefix+module+'.py')
        elif (code/module/'__init__.py').is_file():
            _regular(root, prefix+module+'/__init__.py')
        else:
            raise ValueError('Declared engine module missing: '+module)
    for rel in (prefix+'__init__.py',m['logo'],m['documentation'],'LICENSE',prefix+'requirements.txt'):
        _regular(root,rel)
    if not m['logo'].lower().endswith('.png'):
        raise ValueError('Engine logo must be PNG')
    validate_png(root/m['logo'])
    return m


def metadata(root):
    # Installed/discovered packages always use the canonical import directory.
    return _metadata(root, require_directory_name=True)


def validate(root):
    root = Path(root)
    m = metadata(root)
    manifest_rel = manifest_path(root).relative_to(root).as_posix()
    manifest = _regular(root, manifest_rel)
    if manifest.stat().st_size > MAX_MANIFEST:
        raise ValueError('Engine manifest too large')
    expected = {}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest, sep, name = line.partition('  ')
        safe_relative(name)
        if not sep or not re.fullmatch(r'[a-f0-9]{64}',digest) or name in expected or name == manifest_rel:
            raise ValueError('Invalid or duplicate engine manifest entry')
        expected[name] = digest
    actual = {}
    folded = set()
    total = 0
    # Python may generate caches on a manually extracted source installation.
    # Reject symlinks everywhere; cache files are never engine payload members.
    for path in root.rglob('*'):
        rel = path.relative_to(root).as_posix()
        safe_relative(rel)
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError('Linked or special engine path: '+rel)
        if rel.casefold() in folded:
            raise ValueError('Case-colliding engine path: '+rel)
        folded.add(rel.casefold())
        if path.is_file() and rel != manifest_rel:
            if '__pycache__' in path.relative_to(root).parts and path.suffix == '.pyc':
                continue
            if path.suffix in ('.pyc','.pyo'):
                raise ValueError('Unexpected executable bytecode: '+rel)
            total += path.stat().st_size
            if total > MAX_EXPANDED or len(actual)>=MAX_FILES:
                raise ValueError('Engine exceeds size/file limits')
            actual[rel] = path
    if set(expected)!=set(actual):
        missing = sorted(set(expected)-set(actual))
        unlisted = sorted(set(actual)-set(expected))
        details = []
        if missing:
            details.append('missing: ' + ', '.join(missing[:3]) + (' …' if len(missing)>3 else ''))
        if unlisted:
            details.append('unlisted: ' + ', '.join(unlisted[:3]) + (' …' if len(unlisted)>3 else ''))
        raise ValueError('Engine manifest coverage mismatch (' + '; '.join(details) +
                         '). The engine repository manifest must match the payload.')
    for rel, path in actual.items():
        if sha(path) != expected[rel]:
            raise ValueError('Engine checksum mismatch: '+rel)
    return m, sha(manifest)


def _archive_package(unpack, roots):
    """Locate one declared engine, without interpreting repository/branch names.

    Accept a flat engine ZIP, a single wrapper containing the engine files,
    or a single repository wrapper containing one package directory. An outer
    repository's own files are not installed in the nested-package case.
    A root declaration is authoritative; do not search arbitrary subtrees.
    """
    if (unpack/META).is_file():
        return unpack
    if len(roots) != 1:
        raise ValueError('Expected one API 3 engine or one repository wrapper containing it')
    wrapper = unpack/next(iter(roots))
    if not wrapper.is_dir():
        raise ValueError('No engine.json found in the archive')
    if (wrapper/META).is_file():
        return wrapper
    candidates = [p for p in wrapper.iterdir()
                  if p.is_dir() and (p/META).is_file()]
    if len(candidates) != 1:
        raise ValueError('Expected exactly one engine.json at the repository root or in one immediate package directory')
    return candidates[0]


def install_engine(archive, destination, *, other_stores=()):
    """Install a new engine; existing packages are never overwritten.

    Remove/replace an installed version manually with every instance closed.
    Repository ZIP wrappers are normalized to the declared package name in
    private staging. No executable code is imported, and no engine file or
    input archive is rewritten. Full installed-package validation is mandatory.
    """
    archive, destination = Path(archive), Path(destination)
    if not archive.is_file() or archive.is_symlink() or archive.suffix.lower() != '.zip' or archive.stat().st_size > MAX_ZIP:
        raise ValueError('Expected a regular engine ZIP within size limit')
    destination.mkdir(parents=True,exist_ok=True)
    if destination.is_symlink():
        raise ValueError('Linked engine store')
    # Serialize cooperating installers. Fail safe if interrupted and stale lock remains.
    lock = destination/'.install-lock'
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError('Engine installation already in progress (or interrupted); inspect the store') from exc
    try:
        with tempfile.TemporaryDirectory(prefix='.install-',dir=destination) as tmp:
            stage=Path(tmp)
            snapshot=stage/'archive.zip'
            with archive.open('rb') as src, snapshot.open('wb') as dst:
                remaining=MAX_ZIP
                while chunk:=src.read(1024*1024):
                    remaining-=len(chunk)
                    if remaining<0: raise ValueError('Engine ZIP too large')
                    dst.write(chunk)
            unpack=stage/'payload'
            unpack.mkdir()
            with zipfile.ZipFile(snapshot) as z:
                infos=z.infolist()
                if not infos or len(infos)>MAX_FILES or sum(i.file_size for i in infos)>MAX_EXPANDED:
                    raise ValueError('Engine archive exceeds limits')
                seen=set(); roots=set()
                for info in infos:
                    rel=info.filename[:-1] if info.is_dir() else info.filename
                    p=safe_relative(rel)
                    if rel.casefold() in seen:
                        raise ValueError('Duplicate archive path: '+rel)
                    seen.add(rel.casefold()); roots.add(p.parts[0])
                    kind=stat.S_IFMT(info.external_attr>>16)
                    if kind not in (0,stat.S_IFDIR if info.is_dir() else stat.S_IFREG):
                        raise ValueError('Linked or special ZIP member: '+rel)
                    if '__pycache__' in p.parts or p.suffix in ('.pyc','.pyo'):
                        raise ValueError('Cache/bytecode in engine ZIP')
                    if info.flag_bits & 1:
                        raise ValueError('Encrypted engine ZIP')
                    target=unpack.joinpath(*p.parts)
                    if info.is_dir():
                        target.mkdir(parents=True,exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True,exist_ok=True)
                        with z.open(info) as src, target.open('xb') as dst:
                            shutil.copyfileobj(src,dst)
                        if os.name=="posix" and (info.external_attr>>16)&0o111:
                            target.chmod(0o700)
            source = _archive_package(unpack, roots)
            declaration = _metadata(source, require_directory_name=False)
            canonical = stage/'canonical'
            canonical.mkdir()
            package = canonical/declaration['package']
            source.rename(package)
            m,_=validate(package)
            final=destination/m['package']
            for store in (destination,*other_stores):
                candidate=Path(store)/m['package']
                if candidate.exists() or candidate.is_symlink():
                    raise ValueError('Engine already installed; uninstall it first in Engine Manager (restart if required)')
            package.rename(final)
            return final
    finally:
        lock.rmdir()


def uninstall_engine(package, *, stores, fingerprint):
    """Remove one unchanged validated package, never settings or download folders.

    Call only after all users of the package have stopped. A sibling staging
    rename makes it undiscoverable before deletion; a partial cleanup failure
    is reported with the retained path, not silently swallowed.
    """
    package = Path(package)
    store = package.parent
    if (not package.is_absolute() or package.is_symlink() or store.is_symlink()
            or store.resolve() not in {Path(p).resolve() for p in stores}
            or package.resolve().parent != store.resolve()):
        raise ValueError('Not a regular package directly inside an engine store')
    lock = store/'.install-lock'
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError('Engine store is busy (or interrupted); inspect the store') from exc
    stage = None
    try:
        _, current = validate(package)
        if current != fingerprint:
            raise ValueError('Engine changed since selection; refresh and try again')
        stage = Path(tempfile.mkdtemp(prefix='.uninstall-', dir=store))
        moved = stage/package.name
        try:
            package.rename(moved)
        except BaseException:
            stage.rmdir()
            raise
        try:
            shutil.rmtree(stage)
        except OSError as exc:
            raise OSError(f'Engine removed from discovery, but cleanup is incomplete. Inspect {stage}: {exc}') from exc
    finally:
        lock.rmdir()
