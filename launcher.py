"""
ChainLab ワンクリックランチャー
==============================
実行すると：
  1. Hardhat ノードをバックグラウンド起動（ポート 8545）
  2. コントラクトをデプロイ（.deployed ファイルがない初回のみ）
  3. FastAPI バックエンドを起動（ポート 8000）
  4. Next.js フロントエンドを起動（ポート 3000）
  5. ブラウザで http://localhost:3000 を自動オープン

使い方:
    python launcher.py

前提:
    - Node.js 18+   https://nodejs.org
    - Python 3.10+
    - pip install -r backend/requirements.txt
"""

import subprocess  # 外部プロセス（npx hardhat / uvicorn / npm）を起動するための標準ライブラリ
import sys         # sys.exit でエラー終了、sys.executable で現在の Python パスを取得
import time        # time.sleep でプロセスの起動を待つ
import webbrowser  # ブラウザをプログラムから開く
import os
import signal      # Ctrl+C（SIGINT）をフックしてクリーンアップする
import urllib.request  # ポートが開いたか確認する HTTP リクエスト
from pathlib import Path  # OS に依存しないファイルパス操作

# ── プロジェクトディレクトリの定義 ────────────────────────────────────────────
# __file__ = このスクリプト自身のパス
# .parent  = そのディレクトリ（= プロジェクトルート）
BASE           = Path(__file__).parent
BLOCKCHAIN_DIR = BASE / "blockchain"  # Hardhat プロジェクト（contracts / scripts）
BACKEND_DIR    = BASE / "backend"     # FastAPI プロジェクト（main.py）
FRONTEND_DIR   = BASE / "frontend"   # Next.js プロジェクト（src/）

# ── 各サービスのポート番号 ────────────────────────────────────────────────────
HARDHAT_PORT  = 8545  # Ethereum JSON-RPC エンドポイント（MetaMask はここに接続）
BACKEND_PORT  = 8000  # FastAPI（WebSocket + REST API）
FRONTEND_PORT = 3000  # Next.js 開発サーバー

# 起動したプロセスを追跡するリスト（終了時に全て停止するために使う）
procs: list[subprocess.Popen] = []


# ── バナー表示 ────────────────────────────────────────────────────────────────
def banner(text: str):
    """コンソールに区切り線付きのセクションタイトルを表示する"""
    width = 50
    print("\n" + "─" * width)
    print(f"  {text}")
    print("─" * width)


# ── ポート開放待機 ────────────────────────────────────────────────────────────
def wait_for_port(port: int, timeout: int = 30, label: str = "") -> bool:
    """
    指定ポートが HTTP リクエストを受け付けるまで最大 timeout 秒待つ。
    サーバーが起動するまで次のステップに進まないようにするためのポーリング関数。
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            # 1 秒のタイムアウト付きで HTTP GET を送り、応答があれば起動済みと判断
            urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=1)
            return True
        except Exception:
            # 接続拒否・タイムアウトは「まだ起動していない」を意味する → 再試行
            time.sleep(1)
    print(f"[WARN] {label or port} がタイムアウトしました")
    return False


# ── バックグラウンドプロセス起動 ──────────────────────────────────────────────
def run_bg(cmd: list[str], cwd: Path, label: str) -> subprocess.Popen:
    """
    コマンドをバックグラウンドで起動し、プロセスオブジェクトを返す。
    stdout と stderr を PIPE でキャプチャし、親プロセスのコンソールに流さない。
    encoding="utf-8" / errors="replace" で文字化けを防ぐ。
    """
    print(f"[START] {label}")
    p = subprocess.Popen(
        cmd, cwd=cwd,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,  # stderr を stdout に統合
        text=True, encoding="utf-8", errors="replace"      # バイト列ではなく文字列として扱う
    )
    procs.append(p)  # 後で cleanup() で止めるためにリストへ追加
    return p


# ── npm install ───────────────────────────────────────────────────────────────
def npm_install(directory: Path, label: str):
    """
    node_modules が存在しない場合だけ npm install を実行する。
    毎回実行すると数十秒かかるので、初回のみに限定している。
    """
    if not (directory / "node_modules").exists():
        banner(f"npm install — {label}")
        result = subprocess.run(
            ["npm", "install"], cwd=directory,
            capture_output=False, text=True  # npm の進捗を標準出力にそのまま流す
        )
        if result.returncode != 0:
            # npm install に失敗した場合は続行しても意味がないので即座に終了
            sys.exit(f"[ERROR] npm install failed in {directory}")


# ── クリーンアップ（Ctrl+C 時の後片付け）──────────────────────────────────────
def cleanup(sig=None, frame=None):
    """
    SIGINT（Ctrl+C）または SIGBREAK（Windows の Ctrl+Break）を受信したとき、
    起動した全プロセスを逆順に終了させる。
    逆順（reversed）にするのは依存関係を逆にたどるため
    （Next.js → FastAPI → Hardhat の順で停止）。
    """
    print("\n[STOP] 全プロセスを停止します…")
    for p in reversed(procs):
        try:
            p.terminate()  # SIGTERM を送って正常終了を促す
        except Exception:
            pass  # すでに終了しているプロセスは無視
    sys.exit(0)


# ── メイン処理 ────────────────────────────────────────────────────────────────
def main():

    # ① シグナルハンドラを登録（Ctrl+C で cleanup が呼ばれるようにする）
    signal.signal(signal.SIGINT, cleanup)
    if sys.platform == "win32":
        # Windows 固有: Ctrl+Break（SIGBREAK）も同じハンドラで処理
        signal.signal(signal.SIGBREAK, cleanup)  # type: ignore[attr-defined]

    print("""
   ⛓  ChainLab Launcher
   ─────────────────────
   Ctrl+C で全プロセスを停止
    """)

    # ② blockchain/ の npm install（node_modules がなければ実行）
    npm_install(BLOCKCHAIN_DIR, "blockchain")

    # ③ Hardhat ローカルノード起動
    #    `npx hardhat node` = Chain ID 31337 の Ethereum ノードを 8545 番で起動
    #    20 個のテストアカウント（各 10,000 ETH）が自動生成される
    banner("Hardhat ローカルノード起動")
    run_bg(["npx", "hardhat", "node"], cwd=BLOCKCHAIN_DIR, label="Hardhat")
    print("Hardhat が起動するまで待機中…")
    time.sleep(5)  # Hardhat は起動に数秒かかるため固定で待つ（ポーリングより安定）

    # ④ コントラクトデプロイ（初回のみ）
    #    .deployed ファイルが存在する = 既にデプロイ済みとみなしてスキップ
    #    再デプロイしたい場合は `.deployed` ファイルを削除して再実行する
    deploy_flag = BASE / ".deployed"
    if not deploy_flag.exists():
        banner("コントラクトをデプロイ")
        result = subprocess.run(
            ["npx", "hardhat", "run", "scripts/deploy.js", "--network", "localhost"],
            cwd=BLOCKCHAIN_DIR, capture_output=False, text=True
        )
        if result.returncode == 0:
            deploy_flag.touch()  # 成功したら .deployed ファイルを作成してフラグを立てる
            print("[OK] デプロイ完了")
        else:
            print("[WARN] デプロイに失敗しました。Hardhat ノードを確認してください。")
    else:
        print("[SKIP] コントラクトは既にデプロイ済み（.deployed ファイルが存在）")
        print("       再デプロイするには .deployed ファイルを削除してください")

    # ⑤ FastAPI バックエンド起動
    #    sys.executable = 現在実行中の Python インタープリタのフルパス
    #    （仮想環境が有効なら venv 内の python を指す）
    banner("FastAPI バックエンド起動")
    run_bg(
        [sys.executable, "-m", "uvicorn", "main:app",
         "--host", "0.0.0.0", "--port", str(BACKEND_PORT)],
        cwd=BACKEND_DIR,
        label="FastAPI"
    )
    time.sleep(2)  # FastAPI の起動を待ってから Next.js を起動する

    # ⑥ frontend/ の npm install（node_modules がなければ実行）
    npm_install(FRONTEND_DIR, "frontend")

    # ⑦ Next.js 開発サーバー起動
    banner("Next.js フロントエンド起動")
    run_bg(["npm", "run", "dev"], cwd=FRONTEND_DIR, label="Next.js")
    print("Next.js が起動するまで待機中（初回は30秒ほどかかる場合があります）…")

    # ⑧ ブラウザを開く（8 秒待ってから）
    #    wait_for_port を使わないのは、Next.js がポートを開いてもビルドが終わっていない場合があるため
    time.sleep(8)
    url = f"http://localhost:{FRONTEND_PORT}"
    print(f"\n✅  ブラウザで {url} を開きます")
    webbrowser.open(url)  # OS デフォルトのブラウザで URL を開く

    # ⑨ プロセス監視ループ（メインスレッドをブロックし続ける）
    #    何かプロセスが意図せず終了した場合に警告を表示する。
    #    Ctrl+C が押されると cleanup() に移行して全プロセスを停止する。
    print("\n全サービスが起動しました。Ctrl+C で停止できます。\n")
    while True:
        time.sleep(5)
        # poll() = プロセスが終了していれば終了コードを返す（None = まだ動いている）
        dead = [p for p in procs if p.poll() is not None]
        if dead:
            print(f"[WARN] {len(dead)} プロセスが終了しました")


if __name__ == "__main__":
    main()
