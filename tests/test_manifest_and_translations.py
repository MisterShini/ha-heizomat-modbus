"""Quality-scale, manifest, brand assets, platform, and translation tests."""

from __future__ import annotations

import ast
import json
import re
import struct
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
COMP_DIR = REPO_ROOT / "custom_components" / "heizomat_modbus"


def _leaf_keys(data: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for k, v in data.items():
        full = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            keys |= _leaf_keys(v, full)
        else:
            keys.add(full)
    return keys


class TestManifestAndTranslations(unittest.TestCase):
    def test_no_utf8_bom_on_json_and_python_files(self) -> None:
        for path in COMP_DIR.rglob("*"):
            if path.is_file() and path.suffix in {".py", ".json"}:
                raw = path.read_bytes()
                self.assertFalse(
                    raw.startswith(b"\xef\xbb\xbf"),
                    f"UTF-8 BOM found in {path}",
                )

    def test_manifest_hassfest_rules(self) -> None:
        manifest = json.loads((COMP_DIR / "manifest.json").read_text(encoding="utf-8"))
        keys = list(manifest.keys())
        self.assertEqual(keys[:2], ["domain", "name"])
        self.assertEqual(keys[2:], sorted(keys[2:]))
        self.assertEqual(manifest["domain"], "heizomat_modbus")
        self.assertEqual(manifest["version"], "1.3.1")
        self.assertEqual(manifest["categories"], ["climate.thermostats_heating"])
        self.assertEqual(manifest["connectivity"], ["modbus"])
        self.assertTrue(manifest["config_flow"])
        self.assertTrue(isinstance(manifest.get("dhcp"), list) and len(manifest["dhcp"]) >= 3)
        self.assertEqual(manifest["iot_class"], "local_polling")
        self.assertEqual(manifest["integration_type"], "device")
        self.assertEqual(manifest["requirements"], [])

        pyproject_txt = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{manifest["version"]}"', pyproject_txt)

    def test_brand_icons_present_and_valid_png(self) -> None:
        expected_sizes = {"icon.png": (256, 256), "icon@2x.png": (512, 512)}
        for filename, (exp_w, exp_h) in expected_sizes.items():
            icon_path = COMP_DIR / "brand" / filename
            self.assertTrue(icon_path.is_file(), f"Missing brand icon: {icon_path}")
            data = icon_path.read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            width, height = struct.unpack(">II", data[16:24])
            self.assertEqual((width, height), (exp_w, exp_h))

    def test_parallel_updates_defined_on_all_platforms(self) -> None:
        for mod_name in ("sensor.py", "binary_sensor.py", "switch.py", "number.py"):
            tree = ast.parse((COMP_DIR / mod_name).read_text(encoding="utf-8"))
            assigned = {
                target.id
                for node in tree.body
                if isinstance(node, ast.Assign)
                for target in node.targets
                if isinstance(target, ast.Name)
            }
            self.assertIn("PARALLEL_UPDATES", assigned, f"Missing PARALLEL_UPDATES in {mod_name}")

    def test_hacs_json(self) -> None:
        hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
        self.assertIn("name", hacs)
        self.assertNotIn("render_readme", hacs)
        min_ha = tuple(int(part) for part in str(hacs["homeassistant"]).split(".")[:3])
        self.assertGreaterEqual(min_ha, (2026, 3, 0))

    def test_no_blocking_socket_or_sw_version_spoof_or_leaked_host_in_diagnostics(self) -> None:
        cf_src = (COMP_DIR / "config_flow.py").read_text(encoding="utf-8")
        self.assertNotIn("gethostbyname", cf_src)
        self.assertNotIn("import socket", cf_src)

        entity_src = (COMP_DIR / "entity.py").read_text(encoding="utf-8")
        self.assertNotIn("sw_version=", entity_src)

        diag_src = (COMP_DIR / "diagnostics.py").read_text(encoding="utf-8")
        self.assertIn("CONF_HOST", diag_src)
        self.assertIn("**REDACTED**", diag_src)

    def test_icons_json_valid(self) -> None:
        icons = json.loads((COMP_DIR / "icons.json").read_text(encoding="utf-8"))
        self.assertIn("entity", icons)

    def test_translations_match_strings_and_exceptions(self) -> None:
        strings = json.loads((COMP_DIR / "strings.json").read_text(encoding="utf-8"))
        en = json.loads((COMP_DIR / "translations" / "en.json").read_text(encoding="utf-8"))
        de = json.loads((COMP_DIR / "translations" / "de.json").read_text(encoding="utf-8"))

        expected = _leaf_keys(strings)
        self.assertEqual(_leaf_keys(en), expected)
        self.assertEqual(_leaf_keys(de), expected)

        # Ensure exception translations match coordinator keys
        self.assertIn("exceptions", strings)
        for exc_key in (
            "communication_error",
            "write_locked",
            "setpoint_out_of_range",
            "write_failed",
        ):
            self.assertIn(exc_key, strings["exceptions"])

        # Ensure coordinator uses translation_key rather than hardcoded English strings
        coord_src = (COMP_DIR / "coordinator.py").read_text(encoding="utf-8")
        self.assertIn("translation_domain=DOMAIN", coord_src)
        self.assertIn("ServiceValidationError", coord_src)

    def test_no_ai_punctuation_or_emojis(self) -> None:
        forbidden = re.compile(r"[\u2013\u2014\u2026\u00b7\U0001F300-\U0001FAFF\u2600-\u27BF]")
        targets = [
            REPO_ROOT / "README.md",
            REPO_ROOT / "README.de.md",
            COMP_DIR / "strings.json",
            COMP_DIR / "translations" / "de.json",
            COMP_DIR / "translations" / "en.json",
            COMP_DIR / "switch.py",
            COMP_DIR / "number.py",
            COMP_DIR / "config_flow.py",
        ]
        for path in targets:
            txt = path.read_text(encoding="utf-8")
            match = forbidden.search(txt)
            msg = (
                f"Forbidden punctuation/emoji {match.group(0)!r} found in {path.name}"
                if match
                else ""
            )
            self.assertIsNone(match, msg)


if __name__ == "__main__":
    unittest.main()
