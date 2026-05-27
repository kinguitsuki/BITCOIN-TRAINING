"""
Blockchain Training API
FastAPI + web3.py でHardhatローカルノードをブリッジする
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Optional
import asyncio
import json


class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, msg: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()
w3 = None
last_block_num = 0


@asynccontextmanager
async def lifespan(app: FastAPI):
    global w3
    try:
        from web3 import Web3
        w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545"))
        if w3.is_connected():
            print(f"[OK] Hardhat node connected — chain {w3.eth.chain_id}")
            asyncio.create_task(poll_blocks())
        else:
            print("[WARN] Hardhat node not running; mock mode active")
    except ImportError:
        print("[WARN] web3 not installed; run: pip install web3")
    yield


app = FastAPI(title="Blockchain Training API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def poll_blocks():
    global last_block_num, w3
    while True:
        try:
            if w3 and w3.is_connected():
                current = w3.eth.block_number
                if current > last_block_num:
                    for num in range(last_block_num + 1, current + 1):
                        blk = w3.eth.get_block(num)
                        await manager.broadcast({
                            "type": "new_block",
                            "data": {
                                "number": blk.number,
                                "hash": blk.hash.hex(),
                                "parentHash": blk.parentHash.hex(),
                                "timestamp": blk.timestamp,
                                "txCount": len(blk.transactions),
                                "gasUsed": blk.gasUsed,
                                "gasLimit": blk.gasLimit,
                                "miner": blk.get("miner", "0x0000"),
                            }
                        })
                    last_block_num = current
        except Exception as e:
            print(f"[POLL] {e}")
        await asyncio.sleep(2)


@app.get("/api/status")
async def get_status():
    connected = w3 is not None and w3.is_connected()
    return {
        "connected": connected,
        "chainId": w3.eth.chain_id if connected else None,
        "blockNumber": w3.eth.block_number if connected else None,
    }


@app.get("/api/blocks")
async def get_blocks(limit: int = 10):
    if not w3 or not w3.is_connected():
        return {"blocks": [], "connected": False}
    latest = w3.eth.block_number
    blocks = []
    for i in range(max(0, latest - limit + 1), latest + 1):
        blk = w3.eth.get_block(i)
        blocks.append({
            "number": blk.number,
            "hash": blk.hash.hex(),
            "parentHash": blk.parentHash.hex(),
            "timestamp": blk.timestamp,
            "txCount": len(blk.transactions),
            "gasUsed": blk.gasUsed,
            "gasLimit": blk.gasLimit,
        })
    return {"blocks": list(reversed(blocks)), "connected": True}


@app.get("/api/accounts")
async def get_accounts():
    if not w3 or not w3.is_connected():
        return {"accounts": []}
    accounts = []
    for addr in w3.eth.accounts[:5]:
        bal = w3.eth.get_balance(addr)
        accounts.append({
            "address": addr,
            "balance": float(w3.from_wei(bal, "ether")),
        })
    return {"accounts": accounts}


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
