"""Run with `python3 examples/tcpLocalMock.py`; uses localhost only."""
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading

root = Path(__file__).resolve().parents[1]
source = '''net = impor("net/net.ns")
buf = net.NetworkBuffer()
buf.write("abc--xyz")
print(buf.find("--"), buf.cari("zz"), buf.readUntil("--"), buf.read(3))
print(net.sendEmail("127.0.0.1", PORT, "from@example.test", "to@example.test", "subject", "body"))
'''


def check(interpreter):
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        transcript = []
        errors = []

        def serve():
            try:
                conn, _ = server.accept()
                with conn, conn.makefile("rb") as reader:
                    conn.sendall(b"220 mock\r\n")
                    in_data = False
                    while line := reader.readline():
                        line = line.rstrip(b"\r\n").decode()
                        transcript.append(line)
                        if in_data:
                            if line == ".":
                                conn.sendall(b"250 accepted\r\n")
                                in_data = False
                        elif line == "QUIT":
                            conn.sendall(b"221 bye\r\n")
                            break
                        elif line == "DATA":
                            conn.sendall(b"354 continue\r\n")
                            in_data = True
                        else:
                            conn.sendall(b"250 ok\r\n")
            except Exception as error:
                errors.append(error)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "tcpLocalMock.ns"
            script.write_text(source.replace("PORT", str(port)))
            env = os.environ.copy()
            if interpreter:
                env["NusaInterp"] = "1"
            else:
                env.pop("NusaInterp", None)
                route = subprocess.run([str(root / "nusa"), "why", str(script)], cwd=root, text=True, capture_output=True, timeout=30)
                assert route.returncode == 0 and "nusa: native" in route.stderr, route.stderr
            run = subprocess.run([str(root / "nusa"), str(script)], cwd=root, env=env, text=True, capture_output=True, timeout=30)
        thread.join(timeout=3)
        assert not thread.is_alive() and not errors, errors
        assert run.returncode == 0, run.stderr
        assert run.stdout == "3 -1 abc xyz\nbenar\n", run.stdout
        assert transcript == ["EHLO nusantara", "MAIL FROM:<from@example.test>", "RCPT TO:<to@example.test>", "DATA", "From: from@example.test", "To: to@example.test", "Subject: subject", "", "body", ".", "QUIT"], transcript
        return run.stdout


assert check(False) == check(True)
print("TCP/SMTP native and interpreter: PASS")
