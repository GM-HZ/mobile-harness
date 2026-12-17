"""G1 checks the same package identities that G4 reads from built HAPs."""
from pathlib import Path
import hashlib
import json
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/adaptation"))
from bump import anchor_version
import release_evidence as release
import release_gate as gate
from distribution_check import check_profile, check_signed_self


def test():
    locks = {"undici": "8.12.4", "@deepseek-ai/node-addon-system-linux-arm64": "0.1.2"}
    assert anchor_version("undici", "0.3.0-rc.1", locks) == "8.12.4"
    assert anchor_version("@deepseek-ai/dsh-plugin-manager", "next", locks) == "next"
    assert anchor_version("@deepseek-ai/node-addon-system-linux-arm64", "next", locks, exists=True) == "0.1.2"
    assert anchor_version("missing", "next", locks) is None
    app = json.loads((release.ROOT / "apps/harmonyos/AppScope/app.json5").read_text())["app"]
    version = app["versionName"]
    with TemporaryDirectory() as tmp:
        hap = Path(tmp) / "candidate.hap"

        def passed(label="self", **changes):
            with ZipFile(hap, "w") as z:
                z.writestr("module.json", json.dumps({"app": {**app, **changes}}))
            return release.package_version_check(hap, version, label)["passed"]

        for label in ("store", "self"):
            assert passed(label)
            assert not passed(label, versionName="0.0.1")
            assert not passed(label, versionCode=app["versionCode"] - 1)
            assert not passed(label, bundleName="wrong.bundle")
        assert passed("appgallery", bundleName=release.gallery_bundle())
        assert not passed("appgallery")
        assert not passed("appgallery", bundleName=release.gallery_bundle(), versionCode=1)
        # A valid local package and even a successful SDK verification can
        # still describe a debug-only or device-bound build.
        distribution = {**app, "debug": False}
        profile = {"type": "release", "bundle-info": {"bundle-name": app["bundleName"]},
                   "validity": {"not-before": 1, "not-after": 100}}
        assert not check_profile(distribution, profile, 50)
        for invalid in ({"type": "debug"}, {"debug-info": {"device-ids": ["fixture"]}},
                        {"bundle-info": {"bundle-name": "other"}}, {"validity": {}}, {"debug-info": None}):
            assert check_profile(distribution, {**profile, **invalid}, 50)
        for now in (0, 100):
            assert check_profile(distribution, profile, now)
        assert check_profile({**app, "debug": True}, profile, 50)
        assert check_profile({}, {}, 50)
        assert check_signed_self(hap)
        hap.write_bytes(b"AB")
        file = {"file": hap.name, "bytes": 2, "sha256": hashlib.sha256(b"AB").hexdigest()}
        assert not gate.check_artifact("self", file, hap.parent)
        hap.write_bytes(b"AC")
        assert gate.check_artifact("self", file, hap.parent) == ["self artifact SHA-256 mismatch"]
        for invalid in ({"file": "../candidate.hap"}, {"bytes": 0}, {"sha256": "abc"}, {"maxBytes": 1}):
            assert gate.check_artifact("self", {**file, **invalid}, None)
        hap.write_bytes(b"not a packaged application")
        assert not release.package_version_check(hap, version, "self")["passed"]


if __name__ == "__main__":
    test()
