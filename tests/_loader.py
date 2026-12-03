"""Load pure-Python integration submodules without requiring Home Assistant."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types

REPO_ROOT = Path(__file__).resolve().parent.parent
PKG_DIR = REPO_ROOT / "custom_components" / "heizomat_modbus"


def load_component_submodules():
    """Load const, decoder, and modbus_client without executing HA-bound __init__.py."""
    if "custom_components" not in sys.modules:
        cc_pkg = types.ModuleType("custom_components")
        cc_pkg.__path__ = [str(REPO_ROOT / "custom_components")]
        sys.modules["custom_components"] = cc_pkg

    pkg_name = "custom_components.heizomat_modbus"
    if pkg_name not in sys.modules:
        hm_pkg = types.ModuleType(pkg_name)
        hm_pkg.__path__ = [str(PKG_DIR)]
        sys.modules[pkg_name] = hm_pkg

    loaded = {}
    for mod_name in ("const", "decoder", "modbus_client", "discovery"):
        full_name = f"{pkg_name}.{mod_name}"
        if full_name in sys.modules:
            loaded[mod_name] = sys.modules[full_name]
            continue
        spec = importlib.util.spec_from_file_location(full_name, PKG_DIR / f"{mod_name}.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[full_name] = module
        spec.loader.exec_module(module)
        loaded[mod_name] = module
    return loaded["const"], loaded["decoder"], loaded["modbus_client"], loaded["discovery"]
