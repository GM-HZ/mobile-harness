"""Exercise real attachment bytes and home resolution through one approved Bash call."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request
import uuid

from extension_session import agent, support, local_session


def verify(device, stack, evidence):
    name = "mhfiles" + uuid.uuid4().hex[:10]
    folder = "alpine/workspace-native/" + name
    profile = "alpine/native-benchmark-home/" + name
    assert device.app(f"mkdir {folder} && printf OK") == "OK"
    stack.callback(device.app, f"rm -rf {folder}")
    assert device.app(f"test ! -e {profile} && printf GLOBAL > {profile} && printf OK") == "OK"
    stack.callback(device.app, f"rm -f {profile}")
    assert device.app(f"mkdir {folder}/.dsh && printf LOCAL > {folder}/.dsh/{name} && printf OK") == "OK"
    session = stack.enter_context(local_session(device, name))
    body = ("MH_BYTES_" + name).encode()
    digest = sha256(body).hexdigest()
    filename = "报表 12月.txt"
    query = urlencode({"sessionId": session.sid, "name": filename})
    request = Request(device.url + "/api/session/uploadFileBinary?" + query, data=body, headers={
        "Host": "127.0.0.1:19592", "Content-Type": "application/octet-stream", "Cookie": device.cookie()})
    with device.opener.open(request, timeout=30) as response:
        result = json.load(response)
    assert result["ok"] and result["value"]["receiptId"], result.get("error")
    obj = f"attachments/v1/files/{digest[:2]}/{digest}/{filename}"
    assert device.app(f"cat 'alpine/native-benchmark-home/{obj}'") == body.decode()
    evidence["uploadBytes"] = len(body)
    command = (f'cat ~/.dsh/{name} && cat "$DSH_HOME/{name}" && cat .dsh/{name} && '
               f'cat "$DSH_HOME/{obj}" && printf MH_MOBILE_FILES_DONE')
    args = {"command": command, "description": "Read the isolated mobile file test",
            "sandbox_permissions": "danger-full-access", "justification": "仅读取本次模拟器的临时文件。"}
    session.peer.expected = "bash", args
    toolkit = agent["toolkit"]
    with toolkit["approval"]["approval_events"](device) as events:
        calls, results = toolkit["prompt"](device, session.sid, "Read the fixture once.", events, command)
    assert len(calls) == len(results) == 1 and calls[0]["name"] == "bash"
    assert json.loads(calls[0]["arguments"]) == args
    text = toolkit["texts"](results)
    marker = "GLOBALGLOBALLOCAL" + body.decode() + "MH_MOBILE_FILES_DONE"
    assert not results[0]["isError"] and marker in text and marker in session.peer.returned, text
    evidence.update(homeAlias=True, projectIsolated=True, attachmentRead=True, toolReply=True)


if __name__ == "__main__":
    device = support["Emulator"](sys.argv[1], 19698)
    assert device.hdc("shell", "param get const.product.model") == "emulator"
    evidence = {"ok": False, "model": "loopback"}
    try:
        with ExitStack() as stack:
            forward = ("tcp:19698", "tcp:19592")
            assert "Forwardport result:OK" in device.hdc("fport", *forward)
            stack.callback(device.hdc, "fport", "rm", *forward)
            device.ready("normal")
            verify(device, stack, evidence)
        evidence["ok"] = True
    finally:
        Path(sys.argv[2]).write_text(json.dumps(evidence, indent=2) + "\n")
