'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Wifi, WifiOff, ChevronRight } from 'lucide-react';

interface Block {
  number: number;
  hash: string;
  parentHash: string;
  timestamp: number;
  txCount: number;
  gasUsed: number;
  gasLimit?: number;
}

function randHex(len = 64) {
  return '0x' + Array.from({ length: len }, () =>
    '0123456789abcdef'[Math.floor(Math.random() * 16)]
  ).join('');
}

function mockBlock(number: number): Block {
  return {
    number,
    hash: randHex(),
    parentHash: randHex(),
    timestamp: Math.floor(Date.now() / 1000) - Math.floor(Math.random() * 15),
    txCount: Math.floor(Math.random() * 6),
    gasUsed: Math.floor(Math.random() * 800_000),
    gasLimit: 30_000_000,
  };
}

function shortHash(h: string) {
  return h.slice(0, 6) + '…' + h.slice(-4);
}

function timeSince(ts: number) {
  const diff = Math.floor(Date.now() / 1000) - ts;
  if (diff < 60) return `${diff}秒前`;
  return `${Math.floor(diff / 60)}分前`;
}

export default function BlockVisualizer() {
  const [blocks, setBlocks] = useState<Block[]>(() =>
    Array.from({ length: 6 }, (_, i) => mockBlock(i + 1)).reverse()
  );
  const [selected, setSelected] = useState<Block | null>(null);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const addBlock = useCallback((blk: Block) => {
    setBlocks(prev => [blk, ...prev.slice(0, 9)]);
  }, []);

  useEffect(() => {
    // WebSocket接続試行
    try {
      const ws = new WebSocket('ws://localhost:8000/ws');
      wsRef.current = ws;
      ws.onopen = () => setConnected(true);
      ws.onclose = () => setConnected(false);
      ws.onerror = () => setConnected(false);
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        if (msg.type === 'new_block') addBlock(msg.data as Block);
      };
    } catch {
      /* ignore */
    }

    // モックモード: 5秒ごとに新ブロック
    timerRef.current = setInterval(() => {
      if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
        setBlocks(prev => {
          const next = mockBlock((prev[0]?.number ?? 0) + 1);
          return [next, ...prev.slice(0, 9)];
        });
      }
    }, 5000);

    return () => {
      wsRef.current?.close();
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [addBlock]);

  return (
    <div className="space-y-5">
      {/* ヘッダー */}
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-white">ライブ ブロックチェーン</h2>
        <div className="flex items-center gap-1.5 text-xs">
          {connected ? (
            <><Wifi className="w-3.5 h-3.5 text-success-green" /><span className="text-success-green">Hardhat接続中</span></>
          ) : (
            <><WifiOff className="w-3.5 h-3.5 text-yellow-400" /><span className="text-yellow-400">モックモード</span></>
          )}
        </div>
      </div>

      {/* ブロックチェーン横スクロール */}
      <div className="overflow-x-auto pb-3">
        <div className="flex items-center gap-0 min-w-max py-2 px-1">
          <AnimatePresence initial={false} mode="popLayout">
            {blocks.map((blk, i) => (
              <motion.div
                key={blk.hash}
                initial={{ opacity: 0, x: -50, scale: 0.85 }}
                animate={{ opacity: 1, x: 0, scale: 1 }}
                exit={{ opacity: 0, scale: 0.8 }}
                transition={{ duration: 0.35, ease: 'easeOut' }}
                className="flex items-center"
              >
                {/* ブロックカード */}
                <button
                  onClick={() => setSelected(s => s?.hash === blk.hash ? null : blk)}
                  className={`w-36 rounded-xl border p-3 text-left transition-all ${
                    selected?.hash === blk.hash
                      ? 'border-eth-blue bg-eth-blue/10 glow-eth'
                      : 'border-chain-border bg-chain-card hover:border-eth-blue/40'
                  } ${i === 0 ? 'ring-1 ring-accent-cyan/30' : ''}`}
                >
                  <div className="text-xs text-slate-500 mb-0.5">Block</div>
                  <div className="text-xl font-bold text-white">#{blk.number}</div>
                  <div className="hash text-slate-500 mt-1 text-xs">{shortHash(blk.hash)}</div>
                  <div className="mt-2 flex justify-between text-xs text-slate-400">
                    <span>{blk.txCount} TX</span>
                    <span>{timeSince(blk.timestamp)}</span>
                  </div>
                </button>

                {/* チェーン接続線 */}
                {i < blocks.length - 1 && (
                  <div className="flex items-center shrink-0 w-7">
                    <div className="chain-line" />
                    <ChevronRight className="w-3 h-3 text-accent-purple shrink-0 -ml-0.5" />
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </div>

      {/* ブロック詳細パネル */}
      <AnimatePresence>
        {selected && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.2 }}
            className="rounded-xl border border-eth-blue/30 bg-eth-blue/5 p-5"
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-bold text-eth-blue">Block #{selected.number} 詳細</h3>
              <button
                onClick={() => setSelected(null)}
                className="text-slate-500 hover:text-white text-xs"
              >
                閉じる
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
              {[
                ['Hash',       selected.hash],
                ['Parent Hash', selected.parentHash],
                ['Timestamp',  new Date(selected.timestamp * 1000).toLocaleString('ja')],
                ['TX数',        String(selected.txCount)],
                ['Gas Used',   selected.gasUsed.toLocaleString()],
                ['Gas Limit',  (selected.gasLimit ?? 30_000_000).toLocaleString()],
              ].map(([label, value]) => (
                <div key={label}>
                  <div className="text-slate-500 text-xs mb-0.5">{label}</div>
                  <div className={`text-white break-all ${label.includes('Hash') ? 'hash text-xs' : 'font-medium'}`}>
                    {value}
                  </div>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ブロックチェーン解説 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 ブロックチェーンとは？</p>
        <p>各ブロックには <span className="text-accent-cyan">parentHash</span> フィールドがあり、前のブロックのハッシュを記録しています。</p>
        <p>これがチェーン（鎖）となり、過去のデータを改ざんできない仕組みを作ります。</p>
        <p>ブロックをクリックして <span className="text-eth-blue">Hash と parentHash</span> の関係を確認してみましょう。</p>
      </div>
    </div>
  );
}
