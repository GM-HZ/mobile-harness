#!/usr/bin/env python3
"""Offline self HAP check, optional personal debug signing and USB installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import BadZipFile, ZipFile

BUNDLE = "org.sayact.nodepoc"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(stream):
    sha = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        sha.update(block)
    return sha.hexdigest()


def inspect_hap(path, *, unsigned):
    with ZipFile(path) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), "HAP 存在重复条目")
        if unsigned:
            # For the SDK's normal, non-ZIP64 unsigned output the central
            # directory immediately follows the last file. Signing adds a block.
            last = max(z.infolist(), key=lambda info: info.header_offset)
            with path.open("rb") as stream:
                stream.seek(last.header_offset + 26)
                extra = sum(struct.unpack("<HH", stream.read(4)))
            end = last.header_offset + 30 + extra + last.compress_size
            require(end == z.start_dir and not z.comment and ".pages.info" not in names,
                    "预期 SDK 输出的原始未签名 HAP，拒绝已签名或未知布局")
            require(not any(n.lower().endswith((".cer", ".p7b", ".p12", ".jks", ".pem", "build-profile.json5"))
                            for n in names), "HAP 含签名材料或本机配置")
        module = json.loads(z.read("module.json"))
        app = module["app"]
        require(app["bundleName"] == BUNDLE and type(app["versionCode"]) is int, "包名或构建号不匹配")
        flags = [m.get("value") for m in module["module"]["metadata"]
                 if m["name"] == "org.mobileharness.selfBuild"]
        require(flags == ["true"] and json.loads(z.read("resources/rawfile/dsh-self-build.json"))["selfBuild"] is True,
                "需要完整 self 变体")
        return app


def verify_input(hap, expected):
    require(re.fullmatch("[0-9a-f]{64}", expected), "请提供完整 SHA-256")
    with hap.open("rb") as stream:
        require(digest(stream) == expected, "未签名 HAP 的 SHA-256 不匹配")
    return inspect_hap(hap, unsigned=True)


def compare_payload(unsigned, signed):
    with ZipFile(unsigned) as a, ZipFile(signed) as b:
        # The SDK may generate this index while signing. No replacement or
        # addition of application code, native libraries or resources is allowed.
        require(set(a.namelist()) == set(b.namelist()) - {".pages.info"}, "签名前后文件列表不同")
        for entry in a.infolist():
            require(entry.file_size == b.getinfo(entry.filename).file_size, "签名前后条目大小不同")
            with a.open(entry) as source, b.open(entry.filename) as target:
                require(digest(source) == digest(target), "签名前后文件内容不同")


def sdk():
    home = Path(os.environ.get("DEVECO_HOME", "/Applications/DevEco-Studio.app/Contents"))
    tools = home / "sdk/default/openharmony/toolchains"
    java = home / ("jbr/Contents/Home/bin/java" if sys.platform == "darwin" else
                   "jbr/bin/java.exe" if os.name == "nt" else "jbr/bin/java")
    jar = tools / "lib/hap-sign-tool.jar"
    require(java.is_file() and jar.is_file(), "找不到 DevEco SDK，请配置 DEVECO_HOME")
    return [str(java.resolve()), "-jar", str(jar.resolve())], tools / ("hdc.exe" if os.name == "nt" else "hdc")


def verify_signed(command, hap, signed):
    inspect_hap(signed, unsigned=False)
    with TemporaryDirectory() as tmp:
        for args in (["verify-app", "-inFile", str(signed.resolve()), "-outCertChain", "chain.cer",
                      "-outProfile", "profile.p7b"],
                     ["verify-profile", "-inFile", "profile.p7b", "-outFile", "profile.json"]):
            subprocess.run(command + args, cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=180, check=True)
        result = json.loads((Path(tmp) / "profile.json").read_text(encoding="utf-8"))
        require(result.get("verifiedPassed") is True, "SDK 未通过 Profile 验签")
        content = result["content"]
        profile = json.loads(content) if isinstance(content, str) else content
        require(profile["type"] == "debug" and profile["bundle-info"]["bundle-name"] == BUNDLE,
                "需要对应包名的个人调试 Profile")
        require(profile["validity"]["not-before"] <= time.time() < profile["validity"]["not-after"],
                "调试 Profile 不在有效期内")
    compare_payload(hap, signed)


def sign(command, hap, signed, keys, alias, api):
    def material(suffix):
        files = list(keys.glob("*." + suffix))
        require(len(files) == 1 and files[0].is_file(), f"签名目录应有唯一的 .{suffix} 文件")
        return str(files[0].resolve())

    require(sys.stdin.isatty() and sys.stdout.isatty(), "请在交互终端使用 SDK 输入密码")
    require(not signed.exists(), "签名输出已存在，请用 --signed 校验已有包或指定其他输出")
    # The SDK prompts directly. No password passes through this program.
    with TemporaryDirectory(dir=signed.parent) as tmp:
        out = Path(tmp).resolve() / "signed.hap"
        result = subprocess.run(command + [
            "sign-app", "-mode", "localSign", "-keyAlias", alias, "-signAlg", "SHA256withECDSA",
            "-keystoreFile", material("p12"), "-appCertFile", material("cer"), "-profileFile", material("p7b"),
            "-compatibleVersion", str(api), "-signCode", "1", "-pwdInputMode", "1",
            "-inFile", str(hap.resolve()), "-outFile", str(out)], cwd=tmp)
        require(result.returncode == 0 and out.is_file(), "SDK 签名失败")
        verify_signed(command, hap, out)
        out.chmod(0o600)
        os.link(out, signed)


def install(hdc, signed, app):
    def run(*args):
        result = subprocess.run([str(hdc), *args], capture_output=True, timeout=300, check=True)
        return result.stdout.decode("utf-8", errors="replace")

    targets = [line.split()[0] for line in run("list", "targets", "-v").splitlines()
               if line.split()[1:3] == ["USB", "Connected"]]
    require(len(targets) == 1, "需要一台且仅一台已授权的 USB 真机")
    args = ("-t", targets[0])
    output = run(*args, "install", "-r", str(signed.resolve()))
    code = re.search(r"\b95\d{5,7}\b", output)
    require("install bundle successfully" in output,
            "安装未成功，未执行卸载。请检查设备授权、签名和版本 " + (code[0] if code else ""))
    raw = run(*args, "shell", "bm", "dump", "-n", BUNDLE)
    installed = json.loads(raw[raw.index("{"):])
    require(all(installed.get(k) == app[k] for k in ("versionCode", "versionName")),
            "设备上的版本未能确认，请保留现有数据并检查安装状态")
    print("设备已确认安装版本。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hap", type=Path, help="官方构建的未签名 self HAP")
    parser.add_argument("--sha256", help="从可信发布页独立核对的 HAP 摘要，缺省读取同名 .sha256")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--signed", type=Path, help="校验由 DevEco 本地签出的对应 HAP")
    mode.add_argument("--keys", type=Path, help="个人调试签名材料目录（.cer、.p12、.p7b）")
    parser.add_argument("--alias", help="个人密钥别名")
    parser.add_argument("--out", type=Path, help="本地签名输出，不覆盖旧文件")
    parser.add_argument("--install", action="store_true", help="验签通过后保留数据安装到唯一 USB 真机")
    args = parser.parse_args()
    if bool(args.keys) != bool(args.alias) or (args.out and not args.keys):
        parser.error("--keys 和 --alias 须同时提供，--out 仅供本地签名")
    if args.install and not (args.keys or args.signed):
        parser.error("--install 需要 --keys 或 --signed")
    expected = args.sha256
    if expected is None:
        expected = Path(str(args.hap) + ".sha256").read_text(encoding="utf-8").split()[0]
    app = verify_input(args.hap, expected.lower())
    print(f"self {app['versionName']} build {app['versionCode']} · 未签名包校验通过")
    if args.keys or args.signed:
        command, hdc = sdk()
        signed = args.signed or args.out or args.hap.with_suffix(".personal.hap")
        if args.keys:
            sign(command, args.hap, signed, args.keys, args.alias, app["minAPIVersion"] % 1000000)
        else:
            verify_signed(command, args.hap, signed)
        print("个人调试签名、Profile 和文件内容核验通过。签名包仅留本机。")
        if args.install:
            install(hdc, signed, app)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError,
            BadZipFile, struct.error, subprocess.SubprocessError) as error:
        sys.exit(str(error) if type(error) is ValueError else
                 "检查失败，请核实 SDK、文件、摘要、签名材料和设备状态。未执行卸载。")
