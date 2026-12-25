"""
Blockchain Training API  ─  FastAPI バックエンド
================================================
役割:
  1. Hardhat ローカルノード（:8545）のプロキシ
     └─ /api/blocks, /api/accounts, /api/status エンドポイントで情報を提供
  2. 新ブロックをリアルタイムでブラウザに WebSocket 配信
     └─ Hardhat を 2 秒ごとポーリング → 新ブロック検知 → 全接続クライアントに push

起動方法:
  python main.py   または   uvicorn main:app --reload
"""

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager, suppress
import asyncio


# ══════════════════════════════════════════════════════════════
# WebSocket 接続管理クラス
# 「現在ブラウザと繋がっている WebSocket の一覧」を管理する。
# 新ブロックが来たら全員に一斉送信（broadcast）する。
# ══════════════════════════════════════════════════════════════
class ConnectionManager:
    def __init__(self):
        # 現在接続中の WebSocket オブジェクトのリスト
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        """ブラウザから WebSocket 接続要求が来たときに呼ばれる"""
        await ws.accept()          # 接続を承認（HTTP → WebSocket にアップグレード）
        self.active.append(ws)     # 接続済みリストに追加

    def disconnect(self, ws: WebSocket):
        """ブラウザが切断したとき、またはエラーのときに呼ばれる"""
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, msg: dict):
        """全接続中ブラウザに同じメッセージを送信する"""
        dead = []  # 送信に失敗した（= 既に切断済みの）WebSocket を集める
        for ws in self.active:
            try:
                await ws.send_json(msg)   # dict を JSON 文字列に変換して送信
            except Exception:
                dead.append(ws)           # 失敗したら後でリストから除去
        for ws in dead:
            self.disconnect(ws)


# グローバル変数（アプリ全体で共有）
manager       = ConnectionManager()  # WebSocket 接続プール
w3            = None                 # web3.py の接続オブジェクト（Hardhat と通信する）
last_block_num = 0                   # 最後に確認したブロック番号（ポーリング用）


async def node_connected() -> bool:
    """Hardhat に繋がるか。未起動だと応答待ちで止まるため、別スレッドで確かめて他の処理を妨げない。"""
    return w3 is not None and await asyncio.to_thread(w3.is_connected)


# ══════════════════════════════════════════════════════════════
# アプリ起動・停止時の処理（lifespan）
# FastAPI の「起動したらやること」「停止したらやること」を定義する。
# ══════════════════════════════════════════════════════════════
@asynccontextmanager
async def lifespan(app: FastAPI):
    global w3
    poller = None
    try:
        from web3 import Web3
        # Hardhat ノードの JSON-RPC エンドポイントに接続
        # JSON-RPC = Ethereum ノードと通信するためのプロトコル
        w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545"))

        if await node_connected():
            print(f"[OK] Hardhat node connected — chain {w3.eth.chain_id}")
        else:
            print("[WARN] Hardhat node not running — mock mode active (waiting for it to start)")

        # バックグラウンドでブロックポーリングを開始（非同期タスク）。
        # Hardhat が後から起動しても検知できるよう、接続の有無に関係なく始める。
        # 変数に持っておかないと、タスクが途中で破棄されることがある。
        poller = asyncio.create_task(poll_blocks())
    except ImportError as e:  # 未インストールのほか、OS の制限で読み込めない場合もここに来る
        print(f"[WARN] web3 を読み込めません（モックモードで動きます）: {e}")

    yield  # ← アプリが動いている間はここで「待機」する

    # yield の後は「停止時の処理」: ポーリングを止める
    if poller:
        poller.cancel()
        with suppress(asyncio.CancelledError):
            await poller


# FastAPI アプリ本体を作成
app = FastAPI(
    title="Blockchain Training API",
    version="1.0.0",
    lifespan=lifespan
)

# ── CORS（クロスオリジン）設定 ────────────────────────────────────────────────
# ブラウザのセキュリティポリシーにより、異なるオリジン（ポート）へのリクエストは
# デフォルトでブロックされる。Next.js(:3000) → FastAPI(:8000) を許可するために必要。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],   # GET / POST / PUT / DELETE すべて許可
    allow_headers=["*"],   # すべてのヘッダーを許可
)


# ══════════════════════════════════════════════════════════════
# poll_blocks — Hardhat の新ブロックを検知して WebSocket で配信する
#
# 仕組み:
#   2 秒ごとに eth.block_number を確認
#   → 番号が増えていたら新ブロックとして全ブラウザに通知
#
# なぜポーリング？:
#   Hardhat は「新ブロックを push 通知する」仕組みを持っていないため、
#   こちらから定期的に確認（ポーリング）する必要がある。
# ══════════════════════════════════════════════════════════════
async def poll_blocks():
    global last_block_num, w3
    while True:  # アプリが動いている間ずっと繰り返す
        try:
            if await node_connected():
                current = w3.eth.block_number  # 現在の最新ブロック番号を取得

                if current < last_block_num:   # Hardhat が再起動してチェーンが最初に戻った
                    last_block_num = 0

                if current > last_block_num:   # 新しいブロックが存在する場合
                    # 見逃したブロックがあれば 1 件ずつ順番に処理する
                    for num in range(last_block_num + 1, current + 1):
                        blk = w3.eth.get_block(num)  # ブロックの全データを取得

                        # ── フロントエンドに送るデータを整形 ──────────────────
                        # bytes 型のハッシュは w3.to_hex() で "0x..." の文字列に変換する
                        # （.hex() は web3.py v7 から先頭の "0x" が付かなくなった）
                        await manager.broadcast({
                            "type": "new_block",   # フロントが種別を識別するためのキー
                            "data": {
                                "number":     blk.number,
                                "hash":       w3.to_hex(blk.hash),        # このブロックのハッシュ
                                "parentHash": w3.to_hex(blk.parentHash),  # 前ブロックのハッシュ ← チェーンの鎖
                                "timestamp":  blk.timestamp,         # Unix 秒
                                "txCount":    len(blk.transactions), # 含まれる TX 数
                                "gasUsed":    blk.gasUsed,           # 実際に使ったガス
                                "gasLimit":   blk.gasLimit,          # 最大ガス上限
                                "miner":      blk.get("miner", "0x0000"),  # マイナーアドレス
                            }
                        })

                    last_block_num = current  # 処理済み番号を更新

        except Exception as e:
            print(f"[POLL ERROR] {e}")  # エラーが出ても止まらずに継続

        # 2 秒待ってから次の確認へ
        # await で待つことで、この間も他のリクエスト処理を続けられる（非同期の利点）
        await asyncio.sleep(2)


# ══════════════════════════════════════════════════════════════
# REST API エンドポイント
# ══════════════════════════════════════════════════════════════

@app.get("/api/status")
async def get_status():
    """Hardhat ノードへの接続状態を返す。フロントの接続インジケーター用。"""
    connected = await node_connected()
    return {
        "connected":   connected,
        "chainId":     w3.eth.chain_id    if connected else None,
        "blockNumber": w3.eth.block_number if connected else None,
    }


@app.get("/api/blocks")
async def get_blocks(limit: int = Query(10, ge=1, le=100)):
    """最新ブロック一覧を返す。?limit=N で件数を指定（1〜100、デフォルト 10）。範囲外は 422 を返す。"""
    if not await node_connected():
        return {"blocks": [], "connected": False}  # Hardhat 未起動ならから返す

    latest = w3.eth.block_number
    blocks = []

    # latest から limit 件分さかのぼって取得
    for i in range(max(0, latest - limit + 1), latest + 1):
        blk = w3.eth.get_block(i)
        blocks.append({
            "number":     blk.number,
            "hash":       w3.to_hex(blk.hash),
            "parentHash": w3.to_hex(blk.parentHash),
            "timestamp":  blk.timestamp,
            "txCount":    len(blk.transactions),
            "gasUsed":    blk.gasUsed,
            "gasLimit":   blk.gasLimit,
        })

    # reversed: 最新が先頭になるよう並べ替えて返す
    return {"blocks": list(reversed(blocks)), "connected": True}


@app.get("/api/accounts")
async def get_accounts():
    """Hardhat のテストアカウント上位 5 件を残高付きで返す。アカウント一覧 UI 用。"""
    if not await node_connected():
        return {"accounts": []}  # 未接続なら空リスト（フロントがモック表示に切り替える）

    accounts = []
    for addr in w3.eth.accounts[:5]:   # 先頭 5 アカウントだけ取得
        bal = w3.eth.get_balance(addr)  # Wei 単位で残高取得
        accounts.append({
            "address": addr,
            "balance": float(w3.from_wei(bal, "ether")),  # Wei → ETH に変換（1 ETH = 10^18 Wei）
        })
    return {"accounts": accounts}


# ══════════════════════════════════════════════════════════════
# WebSocket エンドポイント
# ブラウザが ws://localhost:8000/ws に接続してきたときに呼ばれる。
# 接続を維持しながら、poll_blocks からの broadcast を待ち受ける。
# ══════════════════════════════════════════════════════════════
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await manager.connect(websocket)     # 接続プールに登録
    try:
        while True:
            # ブラウザからのメッセージを待つ（ブラウザは基本何も送らないが、
            # この receive_text() がないと接続が即切れてしまう）
            await websocket.receive_text()
    except WebSocketDisconnect:
        # ブラウザがタブを閉じたり、リロードしたりすると発生する
        manager.disconnect(websocket)    # 接続プールから除去


# ── スクリプト直接実行時のエントリーポイント ─────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    # reload=True にすると main.py を保存するたびにサーバーが自動再起動する（開発便利）
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
