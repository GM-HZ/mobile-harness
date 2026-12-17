"""G1 offline contract. Never invoke SDK signing or touch a device."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/adaptation"))
import community_export as export
import community_hap as kit


class CommunityHap(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.hap = self.root / "candidate.hap"
        self.signed = self.root / "personal.hap"
        self.app = json.loads((ROOT / "apps/harmonyos/AppScope/app.json5").read_text())["app"]
        self.write(self.hap)

    def write(self, dest, *, self_build=True, pages=False, contents=b"test", private=False):
        flag = {"name": "org.mobileharness.selfBuild", "value": str(self_build).lower()}
        with ZipFile(dest, "w") as z:
            z.writestr("module.json", json.dumps({"app": self.app, "module": {"metadata": [flag]}}))
            z.writestr("resources/rawfile/dsh-self-build.json", json.dumps({"selfBuild": self_build}))
            z.writestr("libs/arm64-v8a/libnode.so", contents)
            if pages:
                z.writestr(".pages.info", b"index")
            if private:
                z.writestr("debug.p7b", b"fixture")

    def test_unsigned_only(self):
        def check():
            return kit.verify_input(self.hap, sha256(self.hap.read_bytes()).hexdigest())

        self.assertEqual(check(), self.app)
        with self.assertRaises(ValueError):
            kit.verify_input(self.hap, "0" * 64)
        for changes in (dict(pages=True), dict(self_build=False), dict(private=True)):
            self.write(self.hap, **changes)
            with self.assertRaises(ValueError):
                check()
        # A signing block can be outside the ZIP member list.
        self.write(self.hap)
        raw = self.hap.read_bytes()
        start = raw.index(b"PK\x01\x02")
        self.hap.write_bytes(raw[:start] + b"extra-block" + raw[start:])
        with self.assertRaises(ValueError):
            check()

    def test_payload(self):
        self.write(self.signed, pages=True)
        kit.compare_payload(self.hap, self.signed)
        self.write(self.signed, pages=True, contents=b"edit")
        with self.assertRaises(ValueError):
            kit.compare_payload(self.hap, self.signed)

    def test_inputs(self):
        (self.root / "entry").mkdir()
        (self.root / "entry/tool.so").write_bytes(b"tool")
        (self.root / "entry/local.p12").write_bytes(b"fixture")
        sha = sha256(b"tool").hexdigest()
        with ZipFile(BytesIO(), "w") as z:
            export.add_inputs(z, self.root, sha + "  entry/tool.so")
            self.assertEqual(z.namelist(), ["entry/tool.so"])
        for line in (sha + "  entry/../tool.so", sha + "  entry/local.p12", "a" * 64 + "  entry/tool.so"):
            with self.assertRaises(ValueError), ZipFile(BytesIO(), "w") as z:
                export.add_inputs(z, self.root, line)

    def test_install(self):
        def result(s):
            return SimpleNamespace(stdout=s.encode())

        usb = "phone USB Connected\n"
        for listing in ("[Empty]", "loop TCP Connected", usb * 2):
            with patch.object(kit.subprocess, "run", return_value=result(listing)) as command:
                with self.assertRaises(ValueError):
                    kit.install("hdc", self.signed, self.app)
                self.assertEqual(command.call_count, 1)
        with patch.object(kit.subprocess, "run", side_effect=[result(usb), result("error: 9568332")]) as command:
            with self.assertRaisesRegex(ValueError, "9568332"):
                kit.install("hdc", self.signed, self.app)
            self.assertEqual(command.call_count, 2)
            self.assertEqual(command.call_args[0][0][1:5], ["-t", "phone", "install", "-r"])
        for info in (self.app, {**self.app, "versionCode": 0}):
            responses = [result(usb), result("install bundle successfully"), result("app:\n" + json.dumps(info))]
            with patch.object(kit.subprocess, "run", side_effect=responses):
                if info == self.app:
                    kit.install("hdc", self.signed, self.app)
                else:
                    with self.assertRaises(ValueError):
                        kit.install("hdc", self.signed, self.app)


if __name__ == "__main__":
    unittest.main()
