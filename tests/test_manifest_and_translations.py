"""Validation tests for manifest.json, hacs.json, icons.json, and translations."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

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
        self.assertEqual(manifest["version"], "1.1.0")
        self.assertTrue(manifest["config_flow"])
        self.assertTrue(isinstance(manifest.get("dhcp"), list) and len(manifest["dhcp"]) >= 3)
        self.assertEqual(manifest["iot_class"], "local_polling")
        self.assertEqual(manifest["integration_type"], "device")
        self.assertEqual(manifest["requirements"], [])

    def test_hacs_json(self) -> None:
        hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
        self.assertIn("name", hacs)
        self.assertTrue(hacs["render_readme"])

    def test_icons_json_valid(self) -> None:
        icons = json.loads((COMP_DIR / "icons.json").read_text(encoding="utf-8"))
        self.assertIn("entity", icons)

    def test_translations_match_strings(self) -> None:
        strings = json.loads((COMP_DIR / "strings.json").read_text(encoding="utf-8"))
        en = json.loads((COMP_DIR / "translations" / "en.json").read_text(encoding="utf-8"))
        de = json.loads((COMP_DIR / "translations" / "de.json").read_text(encoding="utf-8"))

        expected = _leaf_keys(strings)
        self.assertEqual(_leaf_keys(en), expected)
        self.assertEqual(_leaf_keys(de), expected)


if __name__ == "__main__":
    unittest.main()
