"""
ChainLab ワンクリックランチャー
==============================
実行すると：
  1. Hardhat ノードをバックグラウンド起動
  2. コントラクトをデプロイ（初回のみ）
  3. FastAPI バックエンドを起動
  4. ブラウザで http://localhost:3000 を開く

使い方:
    python launcher.py

前提:
    - Node.js 18+   https://nodejs.org
    - Python 3.10+
    - pip install -r backend/requirements.txt
"""

import subprocess
import sys
import time
import webbrowser
import os
import signal
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
BLOCKCHAIN_DIR = BASE / "blockchain"
BACKEND_DIR    = BASE / "backend"
FRONTEND_DIR   = BASE / "frontend"

HARDHAT_PORT  = 8545
BACKEND_PORT  = 8000
FRONTEND_PORT = 3000

procs: list[subprocess.Popen] = []


def banner(text: str):
    width = 50
    print("\n" + "─" * width)
    print(f"  {text}")
    print("─" * width)


def wait_for_port(port: int, timeout: int = 30, label: str = "") -> bool:
    """ポートが開くまで最大 timeout 秒待つ"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=1)
            return True
        except Exception:
            time.sleep(1)
    print(f"[WARN] {label or port} がタイムアウトしました")
    return False


def run_bg(cmd: list[str], cwd: Path, label: str) -> subprocess.Popen:
    print(f"[START] {label}")
    p = subprocess.Popen(
        cmd, cwd=cwd,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace"
    )
    procs.append(p)
    return p


def npm_install(directory: Path, label: str):
    if not (directory / "node_modules").exists():
        banner(f"npm install — {label}")
        result = subprocess.run(
            ["npm", "install"], cwd=directory,
            capture_output=False, text=True
        )
        if result.returncode != 0:
            sys.exit(f"[ERROR] npm install failed in {directory}")


def cleanup(sig=None, frame=None):
    print("\n[STOP] 全プロセスを停止します…")
    for p in reversed(procs):
        try:
            p.terminate()
        except Exception:
            pass
    sys.exit(0)


def main():
    signal.signal(signal.SIGINT, cleanup)
    if sys.platform == "win32":
        signal.signal(signal.SIGBREAK, cleanup)  # type: ignore[attr-defined]

    print("""
   ⛓  ChainLab Launcher
   ─────────────────────
   Ctrl+C で全プロセスを停止
    """)

    # 1. npm install (blockchain)
    npm_install(BLOCKCHAIN_DIR, "blockchain")

    # 2. Hardhat ノード起動
    banner("Hardhat ローカルノード起動")
    run_bg(["npx", "hardhat", "node"], cwd=BLOCKCHAIN_DIR, label="Hardhat")
    print("Hardhat が起動するまで待機中…")
    time.sleep(5)

    # 3. コントラクトデプロイ
    deploy_flag = BASE / ".deployed"
    if not deploy_flag.exists():
        banner("コントラクトをデプロイ")
        result = subprocess.run(
            ["npx", "hardhat", "run", "scripts/deploy.js", "--network", "localhost"],
            cwd=BLOCKCHAIN_DIR, capture_output=False, text=True
        )
        if result.returncode == 0:
            deploy_flag.touch()
            print("[OK] デプロイ完了")
        else:
            print("[WARN] デプロイに失敗しました。Hardhat ノードを確認してください。")
    else:
        print("[SKIP] コントラクトは既にデプロイ済み（.deployed ファイルが存在）")
        print("       再デプロイするには .deployed ファイルを削除してください")

    # 4. FastAPI バックエンド起動
    banner("FastAPI バックエンド起動")
    run_bg(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", str(BACKEND_PORT)],
        cwd=BACKEND_DIR,
        label="FastAPI"
    )
    time.sleep(2)

    # 5. npm install (frontend)
    npm_install(FRONTEND_DIR, "frontend")

    # 6. Next.js 起動
    banner("Next.js フロントエンド起動")
    run_bg(["npm", "run", "dev"], cwd=FRONTEND_DIR, label="Next.js")
    print("Next.js が起動するまで待機中（初回は30秒ほどかかる場合があります）…")

    # 7. ブラウザを開く
    time.sleep(8)
    url = f"http://localhost:{FRONTEND_PORT}"
    print(f"\n✅  ブラウザで {url} を開きます")
    webbrowser.open(url)

    # 8. プロセス監視ループ
    print("\n全サービスが起動しました。Ctrl+C で停止できます。\n")
    while True:
        time.sleep(5)
        dead = [p for p in procs if p.poll() is not None]
        if dead:
            print(f"[WARN] {len(dead)} プロセスが終了しました")


if __name__ == "__main__":
    main()
