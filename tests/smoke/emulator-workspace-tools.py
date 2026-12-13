"""Exercise real local packages, Git and Node tests in the dedicated emulator."""
import base64
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import uuid

from extension_session import agent, support, local_session


def verify(device, stack, evidence):
    name = "mhtools" + uuid.uuid4().hex[:12]
    folder = "alpine/workspace-native/" + name
    assert device.app(f"mkdir {folder} && printf OK") == "OK"
    stack.callback(device.app, f"rm -rf {folder}")
    script = Path(__file__).with_name("workspace-tools.bash")
    python = script.with_name("workspace-python.py")
    body = base64.b64encode(python.read_bytes()).decode()
    assert device.app(f"echo {body} | base64 -d > {folder}/check.py && printf OK") == "OK"
    body = base64.b64encode(script.read_bytes()).decode()
    assert device.app(f"echo {body} | base64 -d > {folder}/check.sh && printf OK") == "OK"
    session = stack.enter_context(local_session(device, name))
    command = "python3 -I check.py && bash ./check.sh"
    args = {"command": command, "description": "Check a disposable local project", "timeoutMs": 120000,
            "sandbox_permissions": "danger-full-access", "justification": "仅验证本次模拟器临时项目中的离线包、克隆和测试。"}
    session.peer.expected = "bash", args
    toolkit = agent["toolkit"]
    with toolkit["approval"]["approval_events"](device) as events:
        calls, results = toolkit["prompt"](device, session.sid, "Run the project checks once.", events, command, timeout=180)
    assert len(calls) == len(results) == 1 and calls[0]["name"] == "bash"
    assert json.loads(calls[0]["arguments"]) == args
    text = toolkit["texts"](results)
    assert not results[0]["isError"], text
    for marker in ("XLSX_XML_OK", "PYTHON_CHECKS_DONE", "GIT_CLONE_OK", "PNPM_IMPORT_OK", "MEMORY_HEAP_OK", "SPAWN=OK", "ASYNC_SPAWN=OK", "NODE_DEFAULT_OK", "NODE_SINGLE_OK"):
        assert marker in text.splitlines() and marker in session.peer.returned.splitlines(), text
        evidence[marker] = True
    assert ("MEMORY_SOURCE=v8" in text) != ("MEMORY_SOURCE=native" in text)
    evidence["memorySource"] = "v8" if "MEMORY_SOURCE=v8" in text else "native"
    assert ("TSC_DIAGNOSTIC_OK" in text) != ("TSC_NOT_INSTALLED" in text), text
    for key in ("PIL.Image", "lxml.etree", "openpyxl", "numpy", "pandas", "docx", "pptx"):
        result, = [line.split("=", 1)[1] for line in text.splitlines() if line.startswith(key + "=")]
        assert result == "verified", (key, result)
        evidence[key] = result
    evidence["compiler"] = "TS2322" if "TSC_DIAGNOSTIC_OK" in text else "not installed"


if __name__ == "__main__":
    device = support["Emulator"](sys.argv[1], 19699)
    assert device.hdc("shell", "param get const.product.model") == "emulator"
    evidence = {"ok": False, "model": "loopback"}
    try:
        with ExitStack() as stack:
            forward = ("tcp:19699", "tcp:19592")
            assert "Forwardport result:OK" in device.hdc("fport", *forward)
            stack.callback(device.hdc, "fport", "rm", *forward)
            device.ready("normal")
            verify(device, stack, evidence)
        evidence["ok"] = True
    finally:
        Path(sys.argv[2]).write_text(json.dumps(evidence, indent=2) + "\n")
