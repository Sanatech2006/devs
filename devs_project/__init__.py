"""
Project package initialization.

Ensures Windows PostgreSQL client libraries (libpq.dll) are discoverable by
psycopg's pure-Python ctypes wrapper when native C/binary wheels are blocked
by Windows Application Control policies.
"""

import ctypes.util
import os
import sys
from pathlib import Path

_PG_DLL_HANDLE = None


def _configure_windows_libpq():
    global _PG_DLL_HANDLE
    if sys.platform != 'win32' or ctypes.util.find_library('libpq.dll'):
        return

    candidates = []
    env_pg_bin = os.getenv('PG_BIN_DIR', '').strip()
    if env_pg_bin:
        candidates.append(Path(env_pg_bin))

    for base_env in ('ProgramFiles', 'ProgramFiles(x86)'):
        base_dir = os.environ.get(base_env)
        if not base_dir:
            continue
        pg_root = Path(base_dir) / 'PostgreSQL'
        if pg_root.is_dir():
            # Prefer newest installed PostgreSQL version first
            version_dirs = sorted(
                (p for p in pg_root.iterdir() if p.is_dir()),
                key=lambda p: p.name,
                reverse=True,
            )
            for ver_dir in version_dirs:
                candidates.append(ver_dir / 'bin')

    for bin_dir in candidates:
        if (bin_dir / 'libpq.dll').is_file():
            bin_str = str(bin_dir)
            current_path = os.environ.get('PATH', '')
            if bin_str.lower() not in current_path.lower():
                os.environ['PATH'] = f"{bin_str};{current_path}" if current_path else bin_str
            if hasattr(os, 'add_dll_directory'):
                _PG_DLL_HANDLE = os.add_dll_directory(bin_str)
            break


_configure_windows_libpq()
