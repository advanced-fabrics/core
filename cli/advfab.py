#!/usr/bin/env python3
"""Compatibility entry point for the renamed fabricctl owner CLI."""
import importlib.machinery
import importlib.util
from pathlib import Path
import sys

__network_product_delegate__ = 'fabricctl'

_directory = Path(__file__).resolve().parent
_source = next((p for p in (_directory / 'fabricctl.py', _directory / 'fabricctl') if p.is_file()), None)
if _source is None:
    raise SystemExit('fabricctl must be installed beside the advfab compatibility entry point')
_loader = importlib.machinery.SourceFileLoader('fabricctl_compat', str(_source))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
_impl = importlib.util.module_from_spec(_spec)
_loader.exec_module(_impl)
parser, run, main, subprocess = _impl.parser, _impl.run, _impl.main, _impl.subprocess

if __name__ == '__main__':
    sys.exit(main())
