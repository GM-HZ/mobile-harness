"""Switching back to older native sources must invalidate existing Ninja objects."""
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "scripts/build"))
stage = runpy.run_path(str(root / "scripts/build/stage-harmonyos.py"))
copy = stage["copy"]
with TemporaryDirectory() as directory:
    tmp = Path(directory)
    cpp = tmp / "cpp"
    copy.__globals__["CPP"] = cpp
    source, target, obj = tmp / "nativehost.c", cpp / "nativehost.c", tmp / "nativehost.c.o"
    source.write_text("old")
    os.utime(source, (100, 100))
    cpp.mkdir()
    target.write_text("new")
    obj.touch()
    os.utime(obj, (200, 200))
    copy(source, target)
    assert target.read_text() == "old"
    assert target.stat().st_mtime_ns > obj.stat().st_mtime_ns, "rolled-back content predates compiled object"
    os.utime(target, (300, 300))
    copy(source, target)
    assert target.stat().st_mtime == 300, "unchanged source was rewritten"
