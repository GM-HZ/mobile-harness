"""Offline self HAP distribution checks. Keep profile contents and SDK logs private."""
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def check_profile(app, profile, now):
    failures = []
    if app.get("debug") is not False:
        failures.append("self HAP must be a non-debug build")
    if profile.get("type") != "release":
        failures.append("self HAP needs a release profile")
    debug = profile.get("debug-info", {})
    if not isinstance(debug, dict) or debug.get("device-ids", []) != []:
        failures.append("self HAP profile must not be device-bound")
    bundle = profile.get("bundle-info")
    if not isinstance(bundle, dict) or not app.get("bundleName") or bundle.get("bundle-name") != app["bundleName"]:
        failures.append("self HAP profile bundle mismatch")
    validity = profile.get("validity")
    if not (isinstance(validity, dict) and type(validity.get("not-before")) is int and
            type(validity.get("not-after")) is int and validity["not-before"] <= now < validity["not-after"]):
        failures.append("self HAP profile outside validity period or incomplete")
    return failures


def check_signed_self(hap):
    home = Path(os.environ.get("DEVECO_HOME", "/Applications/DevEco-Studio.app/Contents"))
    command = [str(home / "jbr/Contents/Home/bin/java"), "-jar",
               str(home / "sdk/default/openharmony/toolchains/lib/hap-sign-tool.jar")]
    try:
        with ZipFile(hap) as archive:
            module = json.loads(archive.read("module.json"))
        metadata = module["module"]["metadata"]
        if [m.get("value") for m in metadata if m.get("name") == "org.mobileharness.selfBuild"] != ["true"]:
            return ["self HAP missing unique self variant metadata"]
        with tempfile.TemporaryDirectory() as work:
            for args in (["verify-app", "-inFile", str(hap.resolve()), "-outCertChain", "chain.cer",
                          "-outProfile", "profile.p7b"],
                         ["verify-profile", "-inFile", "profile.p7b", "-outFile", "result.json"]):
                subprocess.run(command + args, cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               check=True, timeout=90)
            result = json.loads((Path(work) / "result.json").read_text())
            if result.get("verifiedPassed") is not True:
                return ["self HAP profile verification failed"]
            content = result["content"]
            profile = json.loads(content) if isinstance(content, str) else content
            return check_profile(module["app"], profile, time.time())
    except (BadZipFile, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        return ["self HAP signature or profile unavailable or invalid"]
