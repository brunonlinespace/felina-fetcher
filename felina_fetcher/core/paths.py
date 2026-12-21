"""Dual-store paths adapted from brunonlinespace 0.3.2 paths.py."""
from pathlib import Path
import os
import sys


def base(var, default):
    p = Path(os.environ.get(var) or default).expanduser()
    return p if p.is_absolute() else Path(default)


def locations():
    home = Path.home()
    if sys.platform == 'win32':
        config = base('APPDATA', home / 'AppData/Roaming')
        data = base('LOCALAPPDATA', home / 'AppData/Local')
    else:
        config = base('XDG_CONFIG_HOME', home / '.config')
        data = base('XDG_DATA_HOME', home / '.local/share')
    namespace = Path('brunonlinespace/felina-fetcher')
    return {'config': config / namespace, 'data': data / namespace}


def user_engine_root():
    return locations()['data'] / 'engines'


def distribution_root():
    if getattr(sys, 'frozen', False):
        image = Path(os.environ.get('APPIMAGE', ''))
        if sys.platform != 'win32' and image.is_absolute() and image.is_file():
            return image.resolve().parent
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def application_engine_root():
    if getattr(sys, 'frozen', False):
        return distribution_root() / 'engines'
    return Path(__file__).resolve().parents[1] / 'engines'


def engine_stores():
    """User wins. Resolve only for same physical location deduplication; no mkdir."""
    paths = (user_engine_root(), application_engine_root())
    return tuple(dict.fromkeys(p.resolve() for p in paths))


def host_entrypoint():
    return distribution_root() / 'main.py'


def host_command(*args):
    if getattr(sys, 'frozen', False):
        return [sys.executable, *args]
    return [sys.executable, str(host_entrypoint()), *args]


def worker_command(identity, flag):
    """Pin the worker to the validated engine manifest of the loaded workspace."""
    return host_command('--engine-command', identity.component_id, identity.fingerprint, flag)
