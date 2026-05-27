'use client';

import { useState, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Cpu, Play, Square, RefreshCw } from 'lucide-react';

interface MineState {
  status: 'idle' | 'mining' | 'found';
  nonce: number;
  attempts: number;
  hash: string;
  elapsed: number;
}

async function sha256(data: string): Promise<string> {
  const buf = new TextEncoder().encode(data);
  const digest = await crypto.subtle.digest('SHA-256', buf);
  return Array.from(new Uint8Array(digest))
    .map(b => b.toString(16).padStart(2, '0'))
    .join('');
}

function randomHex(len = 64) {
  return Array.from({ length: len }, () =>
    '0123456789abcdef'[Math.floor(Math.random() * 16)]
  ).join('');
}

export default function MiningSimulator() {
  const [difficulty, setDifficulty] = useState(3);
  const [blockData] = useState({
    prevHash: randomHex(),
    merkleRoot: randomHex(),
    timestamp: Math.floor(Date.now() / 1000),
    height: 850_000,
  });
  const [state, setState] = useState<MineState>({
    status: 'idle',
    nonce: 0,
    attempts: 0,
    hash: '0'.repeat(64),
    elapsed: 0,
  });
  const [recentHashes, setRecentHashes] = useState<string[]>([]);
  const miningRef = useRef(false);
  const startTimeRef = useRef(0);

  const target = '0'.repeat(difficulty);

  const mine = useCallback(async () => {
    miningRef.current = true;
    startTimeRef.current = Date.now();

    setState(s => ({ ...s, status: 'mining', attempts: 0 }));
    setRecentHashes([]);

    let nonce = 0;
    const header = `${blockData.prevHash}${blockData.merkleRoot}${blockData.timestamp}`;

    while (miningRef.current) {
      const hash = await sha256(`${header}:${nonce}`);
      const elapsed = (Date.now() - startTimeRef.current) / 1000;

      // 10試行ごとに表示更新（UIDの負荷を下げる）
      if (nonce % 10 === 0) {
        setState({ status: 'mining', nonce, attempts: nonce, hash, elapsed });
        setRecentHashes(prev => [hash, ...prev.slice(0, 4)]);
        await new Promise(r => setTimeout(r, 0));
      }

      if (hash.startsWith(target)) {
        setState({ status: 'found', nonce, attempts: nonce, hash, elapsed });
        setRecentHashes(prev => [hash, ...prev.slice(0, 4)]);
        miningRef.current = false;
        return;
      }

      nonce++;

      // 安全策: difficulty 1でも最大10万回まで
      if (nonce > 100_000) {
        miningRef.current = false;
        break;
      }
    }
    setState(s => s.status === 'mining' ? { ...s, status: 'idle' } : s);
  }, [blockData, target]);

  const stop = () => {
    miningRef.current = false;
    setState(s => ({ ...s, status: 'idle' }));
  };

  const reset = () => {
    stop();
    setState({ status: 'idle', nonce: 0, attempts: 0, hash: '0'.repeat(64), elapsed: 0 });
    setRecentHashes([]);
  };

  const difficultyExpected = Math.pow(16, difficulty);

  return (
    <div className="space-y-5">
      {/* ヘッダー */}
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-btc-orange/15 flex items-center justify-center shrink-0">
          <Cpu className="w-5 h-5 text-btc-orange" />
        </div>
        <div>
          <h2 className="text-lg font-bold text-white">マイニング シミュレーター</h2>
          <p className="text-sm text-slate-400 mt-0.5">
            本物の SHA-256 ハッシュで Proof of Work を体験
          </p>
        </div>
      </div>

      {/* ブロックヘッダー表示 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 space-y-2 text-xs font-mono">
        <div className="text-slate-400 font-sans text-sm font-medium mb-2">ブロックヘッダー</div>
        {[
          ['高さ',           String(blockData.height)],
          ['前ブロックHash', blockData.prevHash.slice(0, 32) + '…'],
          ['MerkleRoot',    blockData.merkleRoot.slice(0, 32) + '…'],
          ['Timestamp',     String(blockData.timestamp)],
          ['Nonce',         String(state.nonce)],
        ].map(([k, v]) => (
          <div key={k} className="flex gap-3">
            <span className="text-slate-500 w-32 shrink-0">{k}:</span>
            <span className={`text-slate-200 ${k === 'Nonce' ? 'text-accent-cyan font-bold' : ''}`}>{v}</span>
          </div>
        ))}
      </div>

      {/* 難易度設定 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4">
        <div className="flex items-center justify-between mb-3">
          <span className="text-sm font-medium text-white">難易度（先頭0の個数）</span>
          <div className="flex items-center gap-2">
            <span className="text-btc-orange font-bold text-lg">{difficulty}</span>
            <span className="text-slate-500 text-xs">≈ {difficultyExpected.toLocaleString()} 試行</span>
          </div>
        </div>
        <input
          type="range"
          min={1}
          max={5}
          value={difficulty}
          onChange={e => { reset(); setDifficulty(Number(e.target.value)); }}
          className="w-full accent-btc-orange"
        />
        <div className="flex justify-between text-xs text-slate-500 mt-1">
          <span>1（簡単）</span>
          <span>5（本番並み）</span>
        </div>
      </div>

      {/* 現在のハッシュ */}
      <div className={`rounded-xl border p-4 transition-colors ${
        state.status === 'found'
          ? 'border-success-green bg-success-green/5'
          : state.status === 'mining'
          ? 'border-btc-orange/40 bg-btc-orange/5'
          : 'border-chain-border bg-chain-card'
      }`}>
        <div className="text-xs text-slate-400 mb-2">現在の Hash</div>
        <div className={`hash text-sm break-all ${
          state.status === 'found' ? 'text-success-green' : 'text-white'
        } ${state.status === 'mining' ? 'hash-flicker' : ''}`}>
          <span className="text-btc-orange">{state.hash.slice(0, difficulty)}</span>
          {state.hash.slice(difficulty)}
        </div>
        {state.status !== 'idle' && (
          <div className="mt-3 flex gap-4 text-xs text-slate-400">
            <span>試行回数: <span className="text-white font-mono">{state.attempts.toLocaleString()}</span></span>
            <span>経過時間: <span className="text-white font-mono">{state.elapsed.toFixed(1)}s</span></span>
            {state.attempts > 0 && (
              <span>ハッシュレート: <span className="text-white font-mono">{Math.floor(state.attempts / Math.max(state.elapsed, 0.1)).toLocaleString()} H/s</span></span>
            )}
          </div>
        )}
      </div>

      {/* 最近のハッシュ一覧 */}
      <AnimatePresence>
        {recentHashes.length > 0 && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="space-y-1"
          >
            <div className="text-xs text-slate-500 mb-1.5">最近の試行</div>
            {recentHashes.map((h, i) => (
              <div key={i} className="hash text-xs text-slate-600 truncate">
                {h}
              </div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>

      {/* コントロールボタン */}
      <div className="flex gap-3">
        {state.status !== 'mining' ? (
          <button
            onClick={mine}
            className="flex-1 py-3 rounded-xl bg-btc-orange hover:bg-btc-orange/80 text-white font-semibold flex items-center justify-center gap-2 transition-all"
          >
            <Play className="w-4 h-4" />
            マイニング開始
          </button>
        ) : (
          <button
            onClick={stop}
            className="flex-1 py-3 rounded-xl bg-red-600 hover:bg-red-500 text-white font-semibold flex items-center justify-center gap-2 transition-all"
          >
            <Square className="w-4 h-4" />
            停止
          </button>
        )}
        <button
          onClick={reset}
          className="px-4 py-3 rounded-xl border border-chain-border hover:border-slate-500 text-slate-400 hover:text-white transition-all"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* 成功メッセージ */}
      <AnimatePresence>
        {state.status === 'found' && (
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="rounded-xl border border-success-green/40 bg-success-green/10 p-4 text-center"
          >
            <div className="text-2xl mb-1">🎉</div>
            <div className="text-success-green font-bold">ブロック発見！</div>
            <div className="text-sm text-slate-300 mt-1">
              Nonce <span className="text-accent-cyan font-mono">{state.nonce.toLocaleString()}</span> で
              ハッシュが <span className="text-btc-orange">先頭{difficulty}桁ゼロ</span> の条件を満たしました
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 解説 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 Proof of Work とは？</p>
        <p>ビットコインのマイナーは、ハッシュ値が <span className="text-btc-orange">ターゲット以下</span> になる Nonce を探す計算を繰り返します。</p>
        <p>難易度が高いほど先頭のゼロが増え、平均試行回数は <span className="text-accent-cyan">16^難易度</span> 倍になります。</p>
        <p>本番のビットコインは難易度約 <span className="text-btc-orange">73桁</span> もあり、世界中のマシンが協力して10分に1ブロック発見します。</p>
      </div>
    </div>
  );
}
