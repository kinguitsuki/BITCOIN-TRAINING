"""launcher.py の回帰テスト(実際の Node.js や Hardhat は起動しない)。"""
import http.server
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import launcher


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(launcher, "procs", [])
    return tmp_path


def test_windows_resolves_npx_to_cmd_file(monkeypatch):
    monkeypatch.setattr(launcher.sys, "platform", "win32")
    monkeypatch.setattr(launcher.shutil, "which", lambda n: r"C:\node\npx.cmd" if n == "npx.cmd" else None)
    assert launcher.resolve(["npx", "hardhat", "node"]) == [r"C:\node\npx.cmd", "hardhat", "node"]


def test_missing_command_exits_with_message(monkeypatch):
    monkeypatch.setattr(launcher.shutil, "which", lambda n: None)
    with pytest.raises(SystemExit, match="npx"):
        launcher.resolve(["npx"])


def test_child_with_large_output_does_not_block(isolated):
    """出力を PIPE で受けて読まないと、64 KB ほどで子プロセスが止まる。"""
    p = launcher.run_bg([sys.executable, "-c", "print('x' * 1_000_000)"], isolated, "noisy")
    try:
        assert p.wait(timeout=20) == 0
    except subprocess.TimeoutExpired:
        p.kill()
        pytest.fail("子プロセスが出力待ちで停止した")
    assert (isolated / "logs" / "noisy.log").stat().st_size >= 1_000_000


def test_stop_tree_kills_grandchildren(isolated):
    child = "import subprocess,sys,time; p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); print(p.pid, flush=True); time.sleep(60)"
    p = launcher.run_bg([sys.executable, "-c", child], isolated, "tree")
    log = isolated / "logs" / "tree.log"
    for _ in range(100):
        if log.read_text().strip():
            break
        threading.Event().wait(0.1)
    pid = int(log.read_text())
    launcher.stop_tree(p)
    p.wait(timeout=10)
    threading.Event().wait(0.5)
    if sys.platform == "win32":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, errors="replace").stdout
        assert str(pid) not in out
    else:
        stat = Path(f"/proc/{pid}/stat")
        assert not stat.exists() or stat.read_text().split(")")[-1].split()[0] == "Z"


@pytest.mark.parametrize("code,expected", [("0x", False), ("0x6080", True)])
def test_deployment_is_judged_by_code_on_chain(monkeypatch, code, expected):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert req["method"] == "eth_getCode" and req["params"][0] == launcher.FACTORY_ADDRESS
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "result": code}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(launcher, "HARDHAT_PORT", server.server_port)
        assert launcher.is_deployed() is expected
    finally:
        server.shutdown()
        server.server_close()


def test_factory_address_matches_frontend():
    ts = (ROOT / "frontend/src/config/contracts.ts").read_text(encoding="utf-8")
    assert re.search(r"FACTORY_ADDRESS\s*=\s*'(0x[0-9a-fA-F]{40})'", ts).group(1) == launcher.FACTORY_ADDRESS


def test_services_are_not_exposed_to_the_network():
    for f in ("launcher.py", "backend/main.py", "frontend/package.json"):
        assert "0.0.0.0" not in (ROOT / f).read_text(encoding="utf-8")
    scripts = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))["scripts"]
    assert "-H 127.0.0.1" in scripts["dev"] and "-H 127.0.0.1" in scripts["start"]
