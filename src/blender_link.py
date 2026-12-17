"""Run a local script through the Blender server already listening on 9876."""

import argparse
import json
import socket
from pathlib import Path


def execute(code, timeout=600):
    payload = {"type": "execute_code", "params": {"code": code}}
    with socket.create_connection(("127.0.0.1", 9876), timeout=10) as client:
        client.settimeout(timeout)
        client.sendall(json.dumps(payload).encode("utf-8"))
        response = bytearray()
        while True:
            chunk = client.recv(65536)
            if not chunk:
                raise RuntimeError("Blender closed the connection before replying")
            response.extend(chunk)
            try:
                result = json.loads(response)
                break
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
    if result.get("status") != "success":
        raise RuntimeError(result)
    return result["result"]["result"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("script", type=Path)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    import subprocess

    path = subprocess.check_output(
        ["wslpath", "-w", str(args.script.resolve())], text=True
    ).strip()
    code = (
        "from pathlib import Path\n"
        f"p=Path({path!r})\n"
        f"exec(compile(p.read_bytes(),str(p),'exec'),"
        f"{{'__file__':str(p),'publish':{args.publish!r}}})\n"
    )
    print(execute(code))
