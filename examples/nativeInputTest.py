"""Run with python3 examples/nativeInputTest.py."""

import os
from pathlib import Path
import subprocess
import tempfile


root = Path(__file__).resolve().parents[1]
source = 'first = input("Nama: ")\nsecond = input()\nprint(len(first), len(second), "a" in first)\n'

with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / "input.ns"
    binary = Path(directory) / "input"
    script.write_text(source)
    build = subprocess.run(
        [str(root / "nusa"), "build", str(script), "-o", str(binary)],
        cwd=root, capture_output=True, text=True, timeout=90,
    )
    assert build.returncode == 0, build.stdout + build.stderr
    kind = subprocess.check_output(["file", str(binary)], text=True)
    assert "ELF 64-bit" in kind and "x86-64" in kind, kind
    route = subprocess.run(
        [str(root / "nusa"), "why", str(script)],
        cwd=root, capture_output=True, text=True, timeout=90,
    )
    assert route.returncode == 0 and "nusa: native" in route.stderr, route.stderr
    for data in (b"abc\nx\r\n", b"a" * 5000 + b"\nz\n", b"", "café\nq\n".encode()):
        native = subprocess.run([str(binary)], input=data, capture_output=True, timeout=5)
        interpreter = subprocess.run(
            [str(root / "nusa"), str(script)], input=data, capture_output=True,
            env={**os.environ, "NusaInterp": "1"}, timeout=5,
        )
        assert (native.returncode, native.stdout, native.stderr) == (
            interpreter.returncode, interpreter.stdout, interpreter.stderr
        ), (data, native, interpreter)
    print("native input PASS")
