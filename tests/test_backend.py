"""backend/main.py の回帰テスト。 Hardhat と web3.py は偽物に差し替える(実物との接続は確かめない)。
要: pip install -r requirements-dev.txt(fastapi と httpx が無ければスキップ)"""
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
import main


class FakeNode:
    """Hardhat の代わり。up を切り替えて、起動・停止を再現する。"""
    to_hex = staticmethod(lambda b: "0x" + b.hex())

    def __init__(self, up):
        self.up, self.eth = up, self
        self.chain_id, self.block_number = 31337, 3

    def is_connected(self):
        return self.up

    def get_block(self, n):
        blk = dict(number=n, hash=bytes([n % 256]) * 32, parentHash=bytes([(n - 1) % 256]) * 32,
                   timestamp=n, transactions=[], gasUsed=0, gasLimit=1)
        return SimpleNamespace(**blk, get=lambda k, d=None: blk.get(k, d))


@pytest.fixture
def start(monkeypatch):
    def _start(up):
        node = FakeNode(up)
        fake = ModuleType("web3")
        fake.Web3 = type("Web3", (), {"HTTPProvider": staticmethod(lambda url: None),
                                      "__new__": lambda cls, provider: node})
        monkeypatch.setitem(sys.modules, "web3", fake)
        monkeypatch.setattr(main, "last_block_num", 0)
        return node, TestClient(main.app)
    return _start


def test_polling_starts_even_if_node_comes_up_later(start):
    node, client = start(up=False)
    with client:
        assert client.get("/api/status").json()["connected"] is False
        with client.websocket_connect("/ws") as ws:
            node.up = True                              # 後から Hardhat が起動した
            deadline = time.time() + 6
            while main.last_block_num == 0 and time.time() < deadline:
                time.sleep(0.1)
            assert main.last_block_num == 3, "ポーリングが始まっていない"
            msg = ws.receive_json()
            assert msg["type"] == "new_block" and msg["data"]["hash"] == "0x" + "01" * 32


@pytest.mark.parametrize("limit,status", [(0, 422), (-5, 422), (101, 422), (1, 200), (100, 200)])
def test_limit_is_bounded(start, limit, status):
    _, client = start(up=True)
    with client:
        assert client.get(f"/api/blocks?limit={limit}").status_code == status


def test_hashes_have_0x_prefix(start):
    _, client = start(up=True)
    with client:
        assert client.get("/api/blocks?limit=1").json()["blocks"][0]["parentHash"] == "0x" + "02" * 32
