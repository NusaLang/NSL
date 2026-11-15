"""Run `python3 examples/webServerLocalTest.py`; add `--arm` for an ADB ARM64 device."""
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

root = Path(__file__).resolve().parents[1]
source = (root / "examples/webServer.ns").read_text()
source = source.replace('app.get("/broken", broken)', 'app.get("/broken", broken)\n\nfunc clientIp(req):\n    return req.ip\n\nfunc nestedJson(req):\n    return {"items": [1, {"text": "a\\\"b"}]}\n\nfunc echo(req):\n    return req.body\n\napp.get("/ip", clientIp)\napp.get("/nested", nestedJson)\napp.post("/echo", echo)')


def freePort():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def noCore():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def request(port, path):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=4) as reply:
            return reply.status, reply.headers.get("Content-Type"), reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Content-Type"), error.read().decode()


def check(mode):
    port = freePort()
    script = root / "examples" / f".webServerLocalTest{os.getpid()}.ns"
    binary = f"/tmp/nusa-web-{mode}-{os.getpid()}"
    script.write_text(source.replace("8080", str(port)))
    forwarded = False
    process = None
    try:
        if mode == "interpreter":
            env = os.environ.copy()
            env["NusaInterp"] = "1"
            command = [str(root / "nusa"), str(script)]
        else:
            if mode == "arm64":
                env = os.environ.copy()
                env["NusaHome"] = str(root)
                env["NUSA_HOME"] = str(root)
                build = [str(root / "nusa-engine"), "compiler/driver.ns", str(script), "-o", binary, "--target", "arm64"]
            else:
                env = None
                build = [str(root / "nusa"), "build", str(script), "-o", binary]
            result = subprocess.run(build, cwd=root, env=env, capture_output=True, text=True, timeout=65)
            assert result.returncode == 0, result.stdout + result.stderr
            kind = subprocess.check_output(["file", binary], text=True)
            assert "ELF 64-bit" in kind and ("ARM aarch64" if mode == "arm64" else "x86-64") in kind, kind
            if mode == "arm64":
                subprocess.run(["adb", "push", binary, "/data/local/tmp/nusa-web-local-test"], check=True, stdout=subprocess.DEVNULL)
                subprocess.run(["adb", "forward", f"tcp:{port}", f"tcp:{port}"], check=True, stdout=subprocess.DEVNULL)
                forwarded = True
                command = ["adb", "shell", "chmod 700 /data/local/tmp/nusa-web-local-test; /data/local/tmp/nusa-web-local-test"]
            else:
                route = subprocess.run([str(root / "nusa"), "why", str(script)], cwd=root, capture_output=True, text=True, timeout=65)
                assert route.returncode == 0 and "nusa: native" in route.stderr, route.stderr
                command = [binary]
        process = subprocess.Popen(command, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, preexec_fn=noCore)
        for attempt in range(40):
            if process.poll() is not None:
                raise AssertionError(f"{mode} exited before serving: {process.returncode}")
            try:
                response = request(port, "/")
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise AssertionError(f"{mode} did not listen on {port}")
        assert response == (200, "text/plain", "Halo dari Nusantara"), response
        hello = request(port, "/hello?name=Nopal")
        assert hello[0:2] == (200, "application/json") and json.loads(hello[2]) == {"pesan": "halo Nopal"}, hello
        missing = request(port, "/missing")
        assert missing == (404, "text/plain", "404 Not Found"), missing
        broken = request(port, "/broken")
        assert broken[0:2] == (500, "text/plain") and broken[2].startswith("Internal Server Error: sengaja gagal"), broken
        ip = request(port, "/ip")
        assert ip == (200, "text/plain", "127.0.0.1"), ip
        nested = request(port, "/nested")
        assert nested[0:2] == (200, "application/json") and json.loads(nested[2]) == {"items": [1, {"text": 'a"b'}]}, nested
        post = urllib.request.Request(f"http://127.0.0.1:{port}/echo", data=b"hello body", method="POST")
        with urllib.request.urlopen(post, timeout=4) as reply:
            assert (reply.status, reply.read()) == (200, b"hello body")
        assert process.poll() is None, f"{mode} exited after handler error"
        duplicate = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=8, preexec_fn=noCore)
        assert duplicate.returncode != 0 and "http_dengar" in duplicate.stdout + duplicate.stderr, (duplicate.returncode, duplicate.stdout, duplicate.stderr)
        print(mode, "PASS", [response[0], hello[0], missing[0], broken[0]], ip[2])
    finally:
        if process is not None:
            process.terminate()
            try:
                process.communicate(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
        if forwarded:
            subprocess.run(["adb", "forward", "--remove", f"tcp:{port}"], check=True, stdout=subprocess.DEVNULL)
        script.unlink(missing_ok=True)


check("interpreter")
check("x86_64")
if "--arm" in sys.argv:
    check("arm64")
