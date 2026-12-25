"""
ChainLab ワンクリックランチャー
==============================
実行すると：
  1. Hardhat ノードをバックグラウンド起動（ポート 8545）
  2. コントラクトをデプロイ（チェーン上にまだ無いときだけ。eth_getCode で確認）
  3. FastAPI バックエンドを起動（ポート 8000）
  4. Next.js フロントエンドを起動（ポート 3000）
  5. ブラウザで http://localhost:3000 を自動オープン

使い方:
    python launcher.py

前提:
    - Node.js 22+   https://nodejs.org
    - Python 3.10〜3.14
    - pip install -r backend/requirements.txt
"""

import json
import shutil      # npx / npm の実体（Windows では npx.cmd）を探す
import subprocess  # 外部プロセス（npx hardhat / uvicorn / npm）を起動するための標準ライブラリ
import sys         # sys.exit でエラー終了、sys.executable で現在の Python パスを取得
import time        # time.sleep でプロセスの起動を待つ
import webbrowser  # ブラウザをプログラムから開く
import os
import signal      # Ctrl+C（SIGINT）をフックしてクリーンアップする
import urllib.request  # Hardhat への JSON-RPC（HTTP）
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

# TokenFactory のアドレス。新しいチェーンで最初にデプロイすると必ずこの値になる
# （frontend/src/config/contracts.ts の FACTORY_ADDRESS と同じ値）
FACTORY_ADDRESS = "0x5FbDB2315678afecb367f032d93F642f64180aa3"

# 各サービスの出力先。問題が起きたらここのログを見る
LOG_DIR = BASE / ".launcher-logs"

# 起動したプロセス（名前つき）を追跡するリスト（終了時に全て停止するために使う）
procs: list[tuple[str, subprocess.Popen]] = []


# ── コマンドの実体を探す ──────────────────────────────────────────────────────
def resolve(cmd: list[str]) -> list[str]:
    """
    cmd[0] を実行ファイルのフルパスに置き換える。
    Windows の npx / npm は npx.cmd / npm.cmd で、名前だけ渡すと FileNotFoundError になる。
    """
    names = [f"{cmd[0]}.cmd", cmd[0]] if sys.platform == "win32" else [cmd[0]]
    for name in names:
        path = shutil.which(name)
        if path:
            return [path, *cmd[1:]]
    sys.exit(f"[ERROR] {cmd[0]} が見つかりません。インストールと PATH を確認してください。")


# ── Hardhat への問い合わせ ────────────────────────────────────────────────────
def rpc(method: str, params: list) -> object:
    """Hardhat ノードに JSON-RPC を 1 回送り、result を返す（失敗したら例外）"""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{HARDHAT_PORT}", data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=2) as res:
        return json.load(res)["result"]


def wait_for_node(p: subprocess.Popen, timeout: int = 60) -> bool:
    """Hardhat が RPC に応答するまで待つ。先にプロセスが終了したら、すぐに諦める。"""
    deadline = time.time() + timeout
    while time.time() < deadline and p.poll() is None:
        try:
            rpc("eth_chainId", [])
            return True
        except Exception:
            time.sleep(1)
    return False


def is_deployed() -> bool:
    """
    TokenFactory がチェーン上にあるかを、コードの有無で判定する。
    Hardhat のチェーンはメモリ上にあり、再起動で消えるため、ファイルの目印では判定できない。
    """
    return rpc("eth_getCode", [FACTORY_ADDRESS, "latest"]) not in ("0x", "", None)


# ── バナー表示 ────────────────────────────────────────────────────────────────
def banner(text: str):
    """コンソールに区切り線付きのセクションタイトルを表示する"""
    width = 50
    print("\n" + "─" * width)
    print(f"  {text}")
    print("─" * width)


# ── バックグラウンドプロセス起動 ──────────────────────────────────────────────
def run_bg(cmd: list[str], cwd: Path, label: str) -> subprocess.Popen:
    """
    コマンドをバックグラウンドで起動し、プロセスオブジェクトを返す。
    出力は .launcher-logs/<名前>.log に書く。PIPE で受けて読まずに放置すると、
    バッファが一杯になった時点で相手のプロセスが止まってしまうため。
    """
    print(f"[START] {label}")
    LOG_DIR.mkdir(exist_ok=True)
    with open(LOG_DIR / f"{label}.log", "wb") as log:      # 子プロセスが引き継ぐので、親側は閉じてよい
        p = subprocess.Popen(
            resolve(cmd), cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT,          # stderr を stdout に統合
            start_new_session=sys.platform != "win32"      # 終了時に子孫ごと止められるようにする
        )
    procs.append((label, p))  # 後で cleanup() で止めるためにリストへ追加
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
            resolve(["npm", "install"]), cwd=directory,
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
    for _, p in reversed(procs):
        stop_tree(p)
    sys.exit(0)


def stop_tree(p: subprocess.Popen):
    """npx / npm は中で node を起動するので、親だけでなく子孫のプロセスも止める"""
    if p.poll() is not None:
        return  # すでに終了している
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            os.killpg(p.pid, signal.SIGTERM)
    except OSError:
        pass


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
    node = run_bg(
        ["npx", "hardhat", "node", "--hostname", "127.0.0.1"], cwd=BLOCKCHAIN_DIR, label="Hardhat"
    )
    print("Hardhat が起動するまで待機中…")
    node_ready = wait_for_node(node)

    # ④ コントラクトデプロイ（チェーン上にまだ無いときだけ）
    if not node_ready:
        print(f"[WARN] Hardhat が起動しませんでした。ログ: {LOG_DIR / 'Hardhat.log'}")
        print("       画面はモックモードで動きます（ERC-20 の発行は使えません）")
    elif is_deployed():
        print("[SKIP] コントラクトは既にデプロイ済み")
    else:
        banner("コントラクトをデプロイ")
        result = subprocess.run(
            resolve(["npx", "hardhat", "run", "scripts/deploy.js", "--network", "localhost"]),
            cwd=BLOCKCHAIN_DIR
        )
        if result.returncode == 0:
            print("[OK] デプロイ完了")
        else:
            print("[WARN] デプロイに失敗しました。Hardhat ノードを確認してください。")

    # ⑤ FastAPI バックエンド起動
    #    sys.executable = 現在実行中の Python インタープリタのフルパス
    #    （仮想環境が有効なら venv 内の python を指す）
    banner("FastAPI バックエンド起動")
    run_bg(
        [sys.executable, "-m", "uvicorn", "main:app",
         "--host", "127.0.0.1", "--port", str(BACKEND_PORT)],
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
    #    Next.js がポートを開いてもビルドが終わっていない場合があるので、固定で待つ
    time.sleep(8)
    url = f"http://localhost:{FRONTEND_PORT}"
    print(f"\n✅  ブラウザで {url} を開きます")
    webbrowser.open(url)  # OS デフォルトのブラウザで URL を開く

    # ⑨ プロセス監視ループ（メインスレッドをブロックし続ける）
    #    何かプロセスが意図せず終了した場合に警告を表示する。
    #    Ctrl+C が押されると cleanup() に移行して全プロセスを停止する。
    print("\n全サービスが起動しました。Ctrl+C で停止できます。\n")
    warned = set()
    while True:
        time.sleep(5)
        # poll() = プロセスが終了していれば終了コードを返す（None = まだ動いている）
        for label, p in procs:
            if p.poll() is not None and label not in warned:
                warned.add(label)  # 同じ警告を 5 秒ごとに繰り返さない
                print(f"[WARN] {label} が終了しました。ログ: {LOG_DIR / (label + '.log')}")


if __name__ == "__main__":
    main()
