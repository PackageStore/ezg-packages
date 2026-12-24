"""Tests for the FigCraft-facing scripts of psd-to-figcraft. Run: python3 -m unittest discover -s <this dir>
The live tests run figcraft-cli headless and skip when it is not installed."""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
CLI = os.path.expanduser("~/.local/bin/figcraft-cli")
sys.path.insert(0, str(SCRIPTS))


def png(path, w, h, rgba):
    raw = b"".join(b"\x00" + bytes(rgba) * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


class DataDir(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="p2fc."))
        self.data = self.root / "data"
        (self.data / "assets").mkdir(parents=True)
        (self.root / "psd").mkdir()
        (self.data / "psd2figma.json").write_text(json.dumps({
            "paths": {"projectRoot": "..", "psdDir": "psd"}, "figcraft": {"file": "../design.figcraft"},
            "tables": {"screens": "screens.json", "extract": "figma_extract_config.json"}}))
        png(self.data / "assets" / "plate.png", 12, 8, (200, 60, 60, 255))
        (self.data / "assets_index.json").write_text(json.dumps({"plate": {"file": "assets/plate.png"}}))

    def tearDown(self):
        shutil.rmtree(self.root)


class Images(DataDir):
    def test_hashes_are_sha256_and_paths_fill_the_plan(self):
        r = run(SCRIPTS / "figcraft_images.py", "--data-dir", self.data, "hashes")
        self.assertEqual(r.returncode, 0, r.stderr)
        h = json.loads((self.data / "image_hashes.json").read_text())["plate"]
        self.assertEqual(len(h), 64)
        plan = self.root / "plan.json"
        plan.write_text(json.dumps({"ops": [{"op": "rect", "id": "o1", "hash": h}, {"op": "rect", "id": "o2", "hash": "f" * 64},
                                            {"op": "text", "id": "o3"}]}))
        r = run(SCRIPTS / "figcraft_images.py", "--data-dir", self.data, "paths", "--plan", plan)
        self.assertEqual(r.returncode, 1)
        ops = json.loads(plan.read_text())["ops"]
        self.assertEqual(ops[0]["path"], str((self.data / "assets" / "plate.png").resolve()))
        self.assertNotIn("path", ops[1])
        self.assertIn("o2", r.stdout)

    @unittest.skipUnless(os.path.exists(CLI), "figcraft-cli not installed")
    def test_hash_is_the_key_figcraft_stores_the_image_under(self):
        run(SCRIPTS / "figcraft_images.py", "--data-dir", self.data, "hashes")
        h = json.loads((self.data / "image_hashes.json").read_text())["plate"]
        script = self.root / "s.json"
        script.write_text(json.dumps([{"command": "image.place", "params": {"path": str(self.data / "assets" / "plate.png")}}]))
        subprocess.run([CLI, "run", str(script), "--out", str(self.root / "i.figcraft")], check=True, capture_output=True)
        with zipfile.ZipFile(self.root / "i.figcraft") as z:
            self.assertIn(f"images/{h}", z.namelist())


class Registry(DataDir):
    def test_figcraft_integer_ids_are_accepted(self):
        entry = self.root / "e.json"
        entry.write_text(json.dumps({"Btn-Buy": {"id": "12", "notes": "x"}}))
        r = run(SCRIPTS / "registry_add.py", "--data-dir", self.data, "--project-root", self.root, "component", "--entry", entry)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(json.loads((self.data / "component_ids.json").read_text())["Btn-Buy"]["id"], "12")
        entry.write_text(json.dumps({"Bad": {"id": "not-an-id"}}))
        r = run(SCRIPTS / "registry_add.py", "--data-dir", self.data, "--project-root", self.root, "component", "--entry", entry)
        self.assertNotEqual(r.returncode, 0)

    def test_nine_slice_application_with_a_figcraft_id(self):
        entry = self.root / "ns.json"
        entry.write_text(json.dumps({"node": "Shop/Plate 12", "border": [1, 2, 3, 4]}))
        r = run(SCRIPTS / "registry_add.py", "--data-dir", self.data, "--project-root", self.root,
                "nine-slice-applied", "--stem", "plate", "--entry", entry)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(json.loads((self.data / "nine_slice.json").read_text())["plate"]["applied"]["node"], "Shop/Plate 12")


@unittest.skipUnless(os.path.exists(CLI), "figcraft-cli not installed")
class Extract(DataDir):
    def test_extract_writes_the_gate_records_with_text_ink(self):
        build = self.root / "b.json"
        build.write_text(json.dumps([
            {"command": "page.rename", "params": {"id": 1, "name": "Screens"}},
            {"command": "node.create", "params": {"type": "frame", "name": "Shop", "width": 1080, "height": 2400, "x": 500, "y": 0}},
            {"command": "node.create", "params": {"type": "rectangle", "name": "Plate", "parent": 2, "x": 40, "y": 60, "width": 300, "height": 100}},
            {"command": "node.create", "params": {"type": "text", "name": "Title", "parent": 2, "x": 100, "y": 300, "text": "HELLO",
                                                  "props": {"fontSize": 40}}},
            {"command": "node.create", "params": {"type": "frame", "name": "Hidden", "parent": 2, "props": {"visible": False}}},
        ]))
        subprocess.run([CLI, "run", str(build), "--out", str(self.root / "design.figcraft")], check=True, capture_output=True)
        (self.data / "figma_extract_config.json").write_text(json.dumps({"pageName": "Screens", "frames": {"Shop": "shop"},
                                                                       "clipLeafNames": [], "rowFilter": {}}))
        (self.data / "screens.json").write_text(json.dumps({"shop": {}}))
        r = run(SCRIPTS / "figcraft_extract.py", "--data-dir", self.data)
        self.assertEqual(r.returncode, 0, r.stderr)
        ex = json.loads((self.data / "figma_extract_shop.json").read_text())
        self.assertEqual((ex["frameW"], ex["frameH"]), (1080, 2400))
        recs = {n["name"]: n for n in ex["nodes"]}
        self.assertEqual(set(recs), {"Plate", "Title"})
        self.assertEqual((recs["Plate"]["x"], recs["Plate"]["y"], recs["Plate"]["w"]), (40, 60, 300))
        t = recs["Title"]
        self.assertEqual(t["fontName"]["family"], "Inter")
        self.assertEqual(t["fontSize"], 40)
        self.assertTrue(100 <= t["inkX"] < 110 and 300 <= t["inkY"] < 320, t)
        self.assertTrue(0 < t["inkW"] <= t["w"] and 0 < t["inkH"] <= t["h"], t)


if __name__ == "__main__":
    unittest.main()
