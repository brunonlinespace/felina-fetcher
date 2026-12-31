#!/usr/bin/env python3
"""Canonical application entry, including engine-owned headless commands."""
import sys


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    from felina_fetcher.version import APP_NAME, APP_VERSION
    if args == ['--version']:
        print(f'{APP_NAME} {APP_VERSION}')
        return 0
    # Visible to PyInstaller analysis; anchor module imports no dependencies.
    from felina_fetcher import runtime_support
    from felina_fetcher.core.discovery import discover_specs, dispatch_command
    if args and args[0].startswith('--') and args != ['--felina-host-smoke-test']:
        return dispatch_command(args, discover_specs())
    from felina_fetcher.core.diagnostics import launch
    return launch(args)


if __name__ == '__main__':
    raise SystemExit(main())
