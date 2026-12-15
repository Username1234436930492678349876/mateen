"""Windows: make pip-installed NVIDIA CUDA 12 / cuDNN 9 DLLs visible to CTranslate2.

``pip install nvidia-cublas-cu12 nvidia-cudnn-cu12`` (see backend/requirements-gpu.txt) puts
DLLs under site-packages/nvidia/<lib>/bin, which is not on the DLL search path by default.
"""
from __future__ import annotations

import logging
import os
import site
import sys
from pathlib import Path

log = logging.getLogger(__name__)
_done = False


def add_nvidia_dll_dirs() -> list[str]:
    global _done
    if _done or os.name != "nt":
        return []
    _done = True
    added: list[str] = []
    roots = [Path(p) for p in site.getsitepackages()] + [Path(site.getusersitepackages())]
    roots.append(Path(sys.prefix) / "Lib" / "site-packages")
    seen: set[str] = set()
    for root in roots:
        key = os.path.normcase(str(root.resolve())) if root.exists() else ""
        if not key or key in seen:
            continue   # site.getsitepackages() and sys.prefix often name the same folder
        seen.add(key)
        nv = root / "nvidia"
        if not nv.is_dir():
            continue
        for bin_dir in nv.glob("*/bin"):
            try:
                os.add_dll_directory(str(bin_dir))  # type: ignore[attr-defined,unused-ignore]
                os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
                added.append(str(bin_dir))
            except (OSError, AttributeError) as e:
                log.debug("could not add %s: %s", bin_dir, e)
    if added:
        log.info("added NVIDIA DLL dirs: %s", added)
    return added
