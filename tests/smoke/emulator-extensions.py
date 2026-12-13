"""Exercise filesystem Skills and all shipped MCP transports in one real DSH session."""
import argparse
import base64
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
import uuid

from extension_session import local_session, support


def wait_for(check, label):
    deadline = time.monotonic() + 30
    while not check():
        if time.monotonic() >= deadline:
            raise AssertionError(label)
        time.sleep(.4)


def write(device, path, body):
    payload = base64.b64encode(body.encode()).decode()
    assert device.app(f"echo {payload} | base64 -d > {path} && printf OK") == "OK"
    assert device.app(f"cat {path}") == body.strip()


def verify(device, stack, evidence):
    name = "mhx" + uuid.uuid4().hex[:8]
    folder = "alpine/workspace-native/" + name
    other = folder + "-other"
    assert device.app(f"mkdir {folder} {other} && printf OK") == "OK"
    stack.callback(device.app, f"rm -rf {folder} {other}")
    assert device.app(f"mkdir -p {folder}/.dsh/skills/{name} {folder}/.agents/skills && printf OK") == "OK"
    primary = f"{folder}/.dsh/skills/{name}/SKILL.md"
    fallback = f"{folder}/.agents/skills/{name}.md"

    def skill(path, version):
        write(device, path, f"---\nname: {name}\ndescription: Verified {version}\n---\nSKILL_{version}\n")

    skill(primary, "project")
    skill(fallback, "shared")
    session = stack.enter_context(local_session(device, name))
    session.invoke("web_fetch", {"url": "http://127.0.0.1:19747/mobile-page"}, session.peer.page_marker)
    evidence["webFetchBody"] = True
    assert "dsh-doc" in session.catalog() and name in session.catalog()
    session.invoke("skill", {"name": "dsh-doc"}, '<skill_content name="dsh-doc">')
    session.invoke("skill", {"name": name}, "SKILL_project")
    with local_session(device, name + "-other", 19748) as isolated:
        assert name not in isolated.catalog()
    evidence["skill"] = ["bundled", "project priority", "workspace isolation"]
    skill(primary, "edited")
    wait_for(lambda: session.catalog()[name]["description"] == "Verified edited", "Skill update not observed")
    session.invoke("skill", {"name": name}, "SKILL_edited")
    device.app(f"rm {primary}")
    wait_for(lambda: session.catalog()[name]["description"] == "Verified shared", "Skill fallback not observed")
    session.invoke("skill", {"name": name}, "SKILL_shared")
    evidence["skill"] += ["hot edit", "fallback"]
    print("Skill catalog, real invocation and invalidation passed", flush=True)

    http = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), support["McpFixture"]))
    http.methods = []
    threading.Thread(target=http.serve_forever, daemon=True).start()
    stack.callback(http.shutdown)
    reverse = ("tcp:19749", f"tcp:{http.server_port}")
    assert "Forwardport result:OK" in device.hdc("rport", *reverse)
    stack.callback(device.hdc, "fport", "rm", *reverse)
    settings = support["mcp_settings"]
    before = settings(device)["user"]
    assert not before.get("servers"), "Requires a dedicated profile without configured MCP servers"
    servers = {name + "http": {"transport": "streamable-http", "url": "http://127.0.0.1:19749/mcp"}}
    global_marker = "alpine/native-benchmark-home/" + name
    assert device.app(f"test ! -e {global_marker} && printf MCP_HOME > {global_marker} && printf OK") == "OK"
    stack.callback(device.app, f"rm -f {global_marker}")
    files = []
    for cmd, filename in [("node", "mcp-stdio.cjs"), ("python3", "mcp-stdio.py")]:
        script = name + "/" + filename
        source = Path(__file__).parent / "fixtures" / filename
        remote = f"/data/local/tmp/{name}-{filename}"
        stack.callback(device.hdc, "shell", "rm", "-f", remote)
        assert "FileTransfer finish" in device.hdc("file", "send", str(source), remote)
        assert device.app(f"cp {remote} {folder}/{filename} && printf OK") == "OK"
        files.append("alpine/workspace-native/" + script + ".ready")
        servers[name + cmd] = {
            "transport": "stdio", "command": cmd, "args": [script, "literal '$(); \" argument"],
            "env": {"MH_FIXTURE": "space 'quote'\nnext", "MH_LIVE": "1", "MH_HOME_PROBE": name},
        }

    package = f"{folder}/node_modules/@mh/echo"
    assert device.app(f"mkdir -p {package} && printf OK") == "OK"
    write(device, package + "/package.json", json.dumps({
        "name": "@mh/echo", "version": "1.0.0", "bin": {"echo": "./server.cjs"},
    }))
    assert device.app(f"cp {folder}/mcp-stdio.cjs {package}/server.cjs && printf OK") == "OK"
    files.append(package + "/server.cjs.ready")
    servers[name + "npx"] = {
        **servers[name + "node"], "command": "npx", "cwd": "/workspace-native/" + name,
        "args": ["-y", "@mh/echo@1.0.0", servers[name + "node"]["args"][1]],
        "env": {**servers[name + "node"]["env"], "MH_CWD": name},
    }

    def configure(section):
        support["set_mcp_settings"](device, section, settings(device)["revision"])

    def restore():
        configure(before)
        assert settings(device)["user"] == before
        evidence["mcpRestored"] = True

    stack.callback(restore)
    for launcher, hint in [("npx", "node_modules"), ("uvx", "python3")]:
        missing = {**servers[name + "npx"], "enabled": False, "command": launcher,
                   "args": ["-y", "@mh/echo@2.0.0", "never-log-this-argument"]}
        configure({**before, "servers": {name + launcher: missing}})
        result = device.rpc("mcpManager/probe", {"name": name + launcher})
        assert not result["ok"] and result["closeConfirmed"] and hint in result["message"], result
        assert "never-log-this-argument" not in result["message"]
    evidence["missingLaunchersDiagnosed"] = True
    tools = {}
    for key, row in servers.items():
        row.update(enabled=False, startupTimeoutMs=20000)
        raw = "fixture_echo" if row["transport"] == "streamable-http" else "stdio_fixture_echo"
        tools[f"mcp__{key}__{raw}"] = "MH_MCP_HTTP_OK" if raw == "fixture_echo" else "MH_MCP_STDIO_OK"
    configure({**before, "servers": servers})
    evidence["probes"] = {}
    for key, row in servers.items():
        launcher = row.get("command", row["transport"])
        result = device.rpc("mcpManager/probe", {"name": key})
        summary = {field: result.get(field) for field in ("ok", "stage", "durationMs", "closeConfirmed")}
        summary["tools"] = len(result.get("toolNames", []))
        evidence["probes"][launcher] = summary
        print("MCP probe", launcher, summary, flush=True)
        assert result["ok"] and result["closeConfirmed"] and len(result["toolNames"]) == 1, summary
        if launcher in ("node", "npx"):
            script = "mcp-stdio.cjs" if launcher == "node" else "node_modules/@mh/echo/server.cjs"
            starts = device.app(f"cat {folder}/{script}.starts")
            summary["starts"] = starts.count("1")
            assert starts == "1" and result["durationMs"] < 10_000, summary
    session.withdrawn(*tools)
    evidence["closedProbes"] = len(servers)

    def reset_markers():
        device.app("rm -f " + " ".join(files))
        http.methods.clear()

    for phase in ["enabled", "restarted"]:
        if phase == "enabled":
            reset_markers()
            for row in servers.values():
                row["enabled"] = True
            configure({**before, "servers": servers})
        else:
            device.stop()
            reset_markers()
            device.start()
            device.ready("normal")
            session.invoke("skill", {"name": name}, "SKILL_shared")
            evidence["skill"].append("restart")
        wait_for(lambda: "tools/list" in http.methods and device.app("cat " + " ".join(files)) == "ok" * len(files),
                 "Enabled MCP servers did not list tools")
        for tool, marker in tools.items():
            session.invoke(tool, {}, marker)
        assert http.methods.count("tools/call") == 1
        evidence[phase] = ["node", "python3", "local npx", "streamable-http"]
        print(phase, "all four MCP tools returned to the session and model", flush=True)

    for row in servers.values():
        row["enabled"] = False
    configure({**before, "servers": servers})
    evidence["retiringToolCounts"] = session.withdrawn(*tools, timeout=12)
    evidence["disabled"] = True
    evidence["mcpHomeAlias"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    device = support["Emulator"](args.target, 19697)
    assert device.hdc("shell", "param get const.product.model") == "emulator"
    evidence = {"ok": False, "model": "loopback"}
    try:
        with ExitStack() as stack:
            forward = ("tcp:19697", "tcp:19592")
            assert "Forwardport result:OK" in device.hdc("fport", *forward)
            stack.callback(device.hdc, "fport", "rm", *forward)
            device.ready("normal")
            verify(device, stack, evidence)
        evidence["ok"] = True
    finally:
        args.output.write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    main()
