'use client';

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ArrowRight, Wallet, RefreshCw } from 'lucide-react';

interface UTXO {
  id: string;
  amount: number;
  color: string;
}

interface WalletData {
  name: string;
  emoji: string;
  color: string;
  utxos: UTXO[];
}

const COLORS = ['#627EEA', '#F7931A', '#10b981', '#8b5cf6', '#f59e0b', '#ec4899'];

function mkUtxo(amount: number, colorIdx: number): UTXO {
  return {
    id: Math.random().toString(36).slice(2),
    amount,
    color: COLORS[colorIdx % COLORS.length],
  };
}

const INITIAL_WALLETS: WalletData[] = [
  {
    name: 'Alice',
    emoji: '👩',
    color: '#627EEA',
    utxos: [mkUtxo(3, 0), mkUtxo(1.5, 2)],
  },
  {
    name: 'Bob',
    emoji: '🧑',
    color: '#F7931A',
    utxos: [mkUtxo(2, 1)],
  },
  {
    name: 'Charlie',
    emoji: '👦',
    color: '#8b5cf6',
    utxos: [],
  },
];

interface TxLog {
  id: string;
  from: string;
  to: string;
  amount: number;
  inputs: number[];
  change: number;
  txid: string;
}

export default function UTXOVisualizer() {
  const [wallets, setWallets] = useState<WalletData[]>(INITIAL_WALLETS);
  const [fromIdx, setFromIdx] = useState(0);
  const [toIdx, setToIdx] = useState(1);
  const [sendAmount, setSendAmount] = useState('1');
  const [logs, setLogs] = useState<TxLog[]>([]);
  const [error, setError] = useState('');
  const [animTx, setAnimTx] = useState<string | null>(null);

  const fromWallet = wallets[fromIdx];
  const toWallet = wallets[toIdx];
  const fromBalance = fromWallet.utxos.reduce((s, u) => s + u.amount, 0);

  const send = () => {
    setError('');
    const amount = parseFloat(sendAmount);
    if (isNaN(amount) || amount <= 0) { setError('金額を入力してください'); return; }
    if (fromIdx === toIdx) { setError('送信元と送信先が同じです'); return; }
    if (amount > fromBalance) { setError(`残高不足（残高: ${fromBalance} BTC）`); return; }

    // Coinselection: 小さいUTXOから選ぶ
    const sorted = [...fromWallet.utxos].sort((a, b) => a.amount - b.amount);
    const selected: UTXO[] = [];
    let total = 0;
    for (const u of sorted) {
      selected.push(u);
      total += u.amount;
      if (total >= amount) break;
    }

    const change = Math.round((total - amount) * 1e8) / 1e8;
    const txid = Math.random().toString(16).slice(2).padEnd(64, '0');

    const log: TxLog = {
      id: txid.slice(0, 8),
      from: fromWallet.name,
      to: toWallet.name,
      amount,
      inputs: selected.map(u => u.amount),
      change,
      txid,
    };

    setAnimTx(txid.slice(0, 8));
    setTimeout(() => setAnimTx(null), 1000);

    setWallets(prev =>
      prev.map((w, i) => {
        if (i === fromIdx) {
          const remaining = w.utxos.filter(u => !selected.find(s => s.id === u.id));
          if (change > 0) remaining.push(mkUtxo(change, 3));
          return { ...w, utxos: remaining };
        }
        if (i === toIdx) {
          return { ...w, utxos: [...w.utxos, mkUtxo(amount, toIdx + 1)] };
        }
        return w;
      })
    );

    setLogs(prev => [log, ...prev.slice(0, 4)]);
  };

  const reset = () => {
    setWallets(INITIAL_WALLETS.map(w => ({
      ...w,
      utxos: w.utxos.map(u => ({ ...u, id: Math.random().toString(36).slice(2) })),
    })));
    setLogs([]);
    setError('');
  };

  return (
    <div className="space-y-5">
      {/* ヘッダー */}
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-btc-orange/15 flex items-center justify-center shrink-0">
          <Wallet className="w-5 h-5 text-btc-orange" />
        </div>
        <div>
          <h2 className="text-lg font-bold text-white">UTXO モデル</h2>
          <p className="text-sm text-slate-400 mt-0.5">
            ビットコインの「未使用トランザクション出力」を体験的に学ぼう
          </p>
        </div>
      </div>

      {/* ウォレット一覧 */}
      <div className="grid grid-cols-3 gap-3">
        {wallets.map((wallet, i) => {
          const balance = wallet.utxos.reduce((s, u) => s + u.amount, 0);
          return (
            <div
              key={wallet.name}
              className="rounded-xl border border-chain-border bg-chain-card p-3"
              style={{ borderColor: `${wallet.color}30` }}
            >
              <div className="flex items-center gap-1.5 mb-2">
                <span className="text-lg">{wallet.emoji}</span>
                <span className="font-bold text-white text-sm">{wallet.name}</span>
              </div>
              <div className="text-xs text-slate-400 mb-2">
                残高: <span className="text-white font-mono">{balance.toFixed(8)} BTC</span>
              </div>
              {/* UTXOチップ */}
              <div className="flex flex-wrap gap-1.5 min-h-8">
                <AnimatePresence>
                  {wallet.utxos.map(utxo => (
                    <motion.div
                      key={utxo.id}
                      initial={{ opacity: 0, scale: 0.5 }}
                      animate={{ opacity: 1, scale: 1 }}
                      exit={{ opacity: 0, scale: 0.5 }}
                      className="rounded-md px-2 py-0.5 text-xs font-mono text-white font-medium"
                      style={{ backgroundColor: utxo.color + '40', border: `1px solid ${utxo.color}60` }}
                    >
                      {utxo.amount}
                    </motion.div>
                  ))}
                </AnimatePresence>
                {wallet.utxos.length === 0 && (
                  <div className="text-xs text-slate-600 italic">UTXOなし</div>
                )}
              </div>
              <div className="text-xs text-slate-600 mt-1.5">{wallet.utxos.length} UTXO</div>
            </div>
          );
        })}
      </div>

      {/* 送金フォーム */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 space-y-3">
        <div className="text-sm font-medium text-white">送金シミュレーション</div>
        <div className="flex items-center gap-3">
          <select
            value={fromIdx}
            onChange={e => setFromIdx(Number(e.target.value))}
            className="flex-1 bg-chain-bg border border-chain-border rounded-lg px-3 py-2 text-white text-sm focus:border-btc-orange focus:outline-none"
          >
            {wallets.map((w, i) => (
              <option key={i} value={i}>{w.emoji} {w.name}</option>
            ))}
          </select>
          <ArrowRight className="w-4 h-4 text-btc-orange shrink-0" />
          <select
            value={toIdx}
            onChange={e => setToIdx(Number(e.target.value))}
            className="flex-1 bg-chain-bg border border-chain-border rounded-lg px-3 py-2 text-white text-sm focus:border-btc-orange focus:outline-none"
          >
            {wallets.map((w, i) => (
              <option key={i} value={i}>{w.emoji} {w.name}</option>
            ))}
          </select>
        </div>
        <div className="flex gap-3">
          <div className="relative flex-1">
            <input
              type="number"
              value={sendAmount}
              onChange={e => setSendAmount(e.target.value)}
              step="0.1"
              min="0.01"
              className="w-full bg-chain-bg border border-chain-border rounded-lg px-3 py-2.5 text-white text-sm focus:border-btc-orange focus:outline-none"
              placeholder="金額"
            />
            <span className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 text-xs">BTC</span>
          </div>
          <button
            onClick={send}
            className="px-5 py-2.5 rounded-xl bg-btc-orange hover:bg-btc-orange/80 text-white font-semibold text-sm transition-all"
          >
            送金
          </button>
          <button
            onClick={reset}
            className="p-2.5 rounded-xl border border-chain-border hover:border-slate-500 text-slate-400 hover:text-white transition-all"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
        {error && <p className="text-red-400 text-sm">{error}</p>}
      </div>

      {/* TX ログ */}
      <AnimatePresence>
        {logs.map(log => (
          <motion.div
            key={log.txid}
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className={`rounded-xl border p-3 text-xs transition-all ${
              animTx === log.id
                ? 'border-btc-orange/60 bg-btc-orange/10'
                : 'border-chain-border bg-chain-card'
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <span className="font-medium text-white">TX #{log.id}</span>
              <span className="text-slate-500">
                {log.from} → {log.to}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <div className="text-slate-500 mb-1">入力（UTXO消費）</div>
                {log.inputs.map((v, i) => (
                  <div key={i} className="text-btc-orange font-mono">- {v} BTC</div>
                ))}
              </div>
              <div className="flex items-center justify-center">
                <ArrowRight className="w-4 h-4 text-slate-500" />
              </div>
              <div>
                <div className="text-slate-500 mb-1">出力（新UTXO作成）</div>
                <div className="text-success-green font-mono">{log.amount} BTC → {log.to}</div>
                {log.change > 0 && (
                  <div className="text-slate-300 font-mono">{log.change} BTC → お釣り</div>
                )}
              </div>
            </div>
          </motion.div>
        ))}
      </AnimatePresence>

      {/* 解説 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 UTXO モデルとは？</p>
        <p>ビットコインは銀行口座のように「残高」を記録しません。代わりに <span className="text-btc-orange">UTXO（未使用トランザクション出力）</span> の集合で所有を管理します。</p>
        <p>送金時は自分のUTXOを<span className="text-accent-cyan">全額消費</span>し、受取人向けと自分へのお釣り用の新しいUTXOを作成します。</p>
        <p>コインは増えも減りもせず、所有権だけが移転します（これが「ビットコイン」という名前の由来）。</p>
      </div>
    </div>
  );
}
