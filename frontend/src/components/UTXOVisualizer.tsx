'use client';

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ArrowRight, Wallet, RefreshCw } from 'lucide-react';

// ── 型定義 ────────────────────────────────────────────────────────────────────

// UTXO = Unspent Transaction Output（未使用トランザクション出力）
// ビットコインにおける「コインの最小単位」。
// 銀行の「残高」ではなく、それぞれ独立した「硬貨」のイメージ。
interface UTXO {
  id:     string; // このUTXOを一意に識別するID（消費されたかの判定に使う）
  amount: number; // 金額（BTC。本来は satoshi 単位だが学習用に BTC 表示）
  color:  string; // UI上の色（どのウォレット由来かを視覚的に分かりやすくする）
}

// ウォレット = UTXOの集合体。「所有するUTXOリスト」が実質的な残高。
interface WalletData {
  name:  string;  // ウォレットの名前（Alice / Bob / Charlie）
  emoji: string;  // 表示用の絵文字
  color: string;  // ウォレットのテーマカラー
  utxos: UTXO[];  // このウォレットが所有する未使用UTXO一覧
}

// TX（トランザクション）のログ。送金のたびに追記される。
interface TxLog {
  id:     string;   // TX ID の先頭 8 文字（表示用略称）
  from:   string;   // 送信者名
  to:     string;   // 受信者名
  amount: number;   // 送金額
  inputs: number[]; // 消費した UTXO の金額リスト（インプット）
  change: number;   // お釣り（= inputs の合計 - amount）
  txid:   string;   // フルTX ID（64文字の16進数）
}

// ── 定数 ──────────────────────────────────────────────────────────────────────

// UTXOチップの色パレット（インデックスで循環して使う）
const COLORS = ['#627EEA', '#F7931A', '#10b981', '#8b5cf6', '#f59e0b', '#ec4899'];

// 新しい UTXO を生成するファクトリー関数
// id はランダムに生成して各UTXOを一意に識別できるようにする
function mkUtxo(amount: number, colorIdx: number): UTXO {
  return {
    id:     Math.random().toString(36).slice(2), // ランダムな短い文字列
    amount,
    color:  COLORS[colorIdx % COLORS.length],    // パレットを循環
  };
}

// 初期ウォレット状態（ページロード・リセット時に使う）
// Alice: 3 BTC + 1.5 BTC の UTXO を 2 枚所有
// Bob:   2 BTC の UTXO を 1 枚所有
// Charlie: UTXO なし（残高ゼロ）
const INITIAL_WALLETS: WalletData[] = [
  { name: 'Alice',   emoji: '👩', color: '#627EEA', utxos: [mkUtxo(3, 0), mkUtxo(1.5, 2)] },
  { name: 'Bob',     emoji: '🧑', color: '#F7931A', utxos: [mkUtxo(2, 1)] },
  { name: 'Charlie', emoji: '👦', color: '#8b5cf6', utxos: [] },
];

// ════════════════════════════════════════════════════════════
// UTXOVisualizer — Bitcoin の UTXO モデルをインタラクティブに体験する
//
// 学習ポイント:
//   ・Bitcoin に「残高」という概念は存在しない
//   ・所有するUTXOの合計が「残高」として見える
//   ・送金時: 入力UTXOを全額消費 → 受取人UTXO + おつりUTXO を新規作成
//   ・元のUTXOは消滅し、新しいUTXOが生まれる（コインが移転する）
// ════════════════════════════════════════════════════════════
export default function UTXOVisualizer() {

  // 3 つのウォレットの状態（UTXOリストが送金のたびに変化する）
  const [wallets, setWallets] = useState<WalletData[]>(INITIAL_WALLETS);

  // 送金フォームの状態
  const [fromIdx,     setFromIdx]     = useState(0);   // 送信元ウォレットのインデックス
  const [toIdx,       setToIdx]       = useState(1);   // 送信先ウォレットのインデックス
  const [sendAmount,  setSendAmount]  = useState('1'); // 送金額（文字列で管理してフォームと同期）

  // TX ログ（最大 5 件）
  const [logs,   setLogs]   = useState<TxLog[]>([]);
  const [error,  setError]  = useState('');

  // 直前のTXをオレンジでハイライトするための state
  // 1 秒後に null に戻ってハイライトが消える
  const [animTx, setAnimTx] = useState<string | null>(null);

  // 送信元ウォレットの総残高（UTXOの合計）
  const fromBalance = wallets[fromIdx].utxos.reduce((s, u) => s + u.amount, 0);

  // ── 送金処理 ──────────────────────────────────────────────────────────────
  const send = () => {
    setError('');
    const amount = parseFloat(sendAmount);

    // ─ バリデーション ─
    if (isNaN(amount) || amount <= 0) { setError('金額を入力してください'); return; }
    if (fromIdx === toIdx)            { setError('送信元と送信先が同じです'); return; }
    if (amount > fromBalance)         { setError(`残高不足（残高: ${fromBalance} BTC）`); return; }

    // ─ コインセレクション（どのUTXOを使うか選ぶ）─
    // 「小さいUTXOを優先的に消費する」戦略（Smallest-First）
    // これにより UTXO の数が増えすぎるのを防ぐ（本番ウォレットでも使われる手法）
    const sorted = [...wallets[fromIdx].utxos].sort((a, b) => a.amount - b.amount);
    const selected: UTXO[] = [];
    let total = 0;
    for (const u of sorted) {
      selected.push(u);
      total += u.amount;
      if (total >= amount) break; // 送金額を超えたら選択完了
    }

    // お釣り計算: 浮動小数点誤差を避けるために satoshi レベルで丸める
    // 例: 3 + 1.5 = 4.5 BTC 消費 → 2 BTC 送金 → 2.5 BTC おつり
    const change = Math.round((total - amount) * 1e8) / 1e8;

    // 疑似TX ID（学習用。本番では SHA-256 ダブルハッシュで生成される）
    const txid = Math.random().toString(16).slice(2).padEnd(64, '0');

    // TX ログに記録
    const log: TxLog = {
      id:     txid.slice(0, 8),
      from:   wallets[fromIdx].name,
      to:     wallets[toIdx].name,
      amount,
      inputs: selected.map(u => u.amount), // 消費したUTXOの金額リスト
      change,
      txid,
    };

    // ハイライトアニメーション: 1 秒間だけ直前のTXをオレンジ表示
    setAnimTx(txid.slice(0, 8));
    setTimeout(() => setAnimTx(null), 1000);

    // ─ ウォレット状態の更新 ─
    // immutable に更新（Reactのルール: stateを直接変更してはいけない）
    setWallets(prev =>
      prev.map((w, i) => {
        if (i === fromIdx) {
          // 送信者: 選択したUTXOを除去し、おつりがあれば新しいUTXOを追加
          const remaining = w.utxos.filter(u => !selected.find(s => s.id === u.id));
          if (change > 0) remaining.push(mkUtxo(change, 3)); // お釣りUTXO（紫色）
          return { ...w, utxos: remaining };
        }
        if (i === toIdx) {
          // 受信者: 受け取り額の新しいUTXOを追加
          return { ...w, utxos: [...w.utxos, mkUtxo(amount, toIdx + 1)] };
        }
        return w; // 関係ないウォレットはそのまま
      })
    );

    // ログを先頭に追加（最大 5 件を維持）
    setLogs(prev => [log, ...prev.slice(0, 4)]);
  };

  // リセット: INITIAL_WALLETS に戻す（id だけ新しく生成してアニメーションを発火）
  const reset = () => {
    setWallets(INITIAL_WALLETS.map(w => ({
      ...w,
      utxos: w.utxos.map(u => ({ ...u, id: Math.random().toString(36).slice(2) })),
    })));
    setLogs([]);
    setError('');
  };

  // ── JSX ──────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-5">

      {/* ─── ヘッダー ──────────────────────────────────────────────────── */}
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

      {/* ─── 3つのウォレット表示 ────────────────────────────────────────
          各カードに「UTXO チップ」が並ぶ。送金すると:
            送信者: チップが消える（消費）
            受信者: チップが増える（新UTXO作成）
            お釣り: 送信者に色が違うチップが戻る              */}
      <div className="grid grid-cols-3 gap-3">
        {wallets.map((wallet) => {
          // ウォレットの残高 = 保有UTXOの合計（残高という概念は本来ない）
          const balance = wallet.utxos.reduce((s, u) => s + u.amount, 0);
          return (
            <div
              key={wallet.name}
              className="rounded-xl border border-chain-border bg-chain-card p-3"
              style={{ borderColor: `${wallet.color}30` }} // ウォレット色で薄くボーダー着色
            >
              <div className="flex items-center gap-1.5 mb-2">
                <span className="text-lg">{wallet.emoji}</span>
                <span className="font-bold text-white text-sm">{wallet.name}</span>
              </div>
              <div className="text-xs text-slate-400 mb-2">
                残高: <span className="text-white font-mono">{balance.toFixed(8)} BTC</span>
              </div>

              {/* UTXOチップ一覧（AnimatePresence で追加・削除がアニメーションされる） */}
              <div className="flex flex-wrap gap-1.5 min-h-8">
                <AnimatePresence>
                  {wallet.utxos.map(utxo => (
                    <motion.div
                      key={utxo.id} // IDが変わると framer-motion が「別要素」と認識してアニメ
                      initial={{ opacity: 0, scale: 0.5 }}
                      animate={{ opacity: 1, scale: 1   }}
                      exit=   {{ opacity: 0, scale: 0.5 }}
                      className="rounded-md px-2 py-0.5 text-xs font-mono text-white font-medium"
                      style={{
                        backgroundColor: utxo.color + '40', // 40 = 25% 透明度（16進数）
                        border:          `1px solid ${utxo.color}60`,
                      }}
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

      {/* ─── 送金フォーム ────────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 space-y-3">
        <div className="text-sm font-medium text-white">送金シミュレーション</div>
        <div className="flex items-center gap-3">
          {/* 送信元選択（fromIdx が変わるとコインセレクションの対象が変わる） */}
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
              step="0.1" min="0.01"
              className="w-full bg-chain-bg border border-chain-border rounded-lg px-3 py-2.5 text-white text-sm focus:border-btc-orange focus:outline-none"
              placeholder="金額"
            />
            <span className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 text-xs">BTC</span>
          </div>
          <button onClick={send}
            className="px-5 py-2.5 rounded-xl bg-btc-orange hover:bg-btc-orange/80 text-white font-semibold text-sm transition-all">
            送金
          </button>
          <button onClick={reset}
            className="p-2.5 rounded-xl border border-chain-border hover:border-slate-500 text-slate-400 hover:text-white transition-all">
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
        {error && <p className="text-red-400 text-sm">{error}</p>}
      </div>

      {/* ─── TX ログ（送金のたびにアニメーション付きで積み上がる）────────
          左: 消費したUTXO（インプット）
          右: 作成したUTXO（アウトプット = 受取人 + お釣り）              */}
      <AnimatePresence>
        {logs.map(log => (
          <motion.div
            key={log.txid}
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            // 直前のTXは 1 秒間だけオレンジでハイライト（animTx で管理）
            className={`rounded-xl border p-3 text-xs transition-all ${
              animTx === log.id
                ? 'border-btc-orange/60 bg-btc-orange/10'
                : 'border-chain-border bg-chain-card'
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <span className="font-medium text-white">TX #{log.id}</span>
              <span className="text-slate-500">{log.from} → {log.to}</span>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {/* インプット: 消費したUTXO */}
              <div>
                <div className="text-slate-500 mb-1">入力（UTXO消費）</div>
                {log.inputs.map((v, i) => (
                  <div key={i} className="text-btc-orange font-mono">- {v} BTC</div>
                ))}
              </div>
              <div className="flex items-center justify-center">
                <ArrowRight className="w-4 h-4 text-slate-500" />
              </div>
              {/* アウトプット: 新規作成されたUTXO */}
              <div>
                <div className="text-slate-500 mb-1">出力（新UTXO作成）</div>
                <div className="text-success-green font-mono">{log.amount} BTC → {log.to}</div>
                {log.change > 0 && (
                  // お釣りも新しいUTXOとして作成される（元のUTXOは丸ごと消える）
                  <div className="text-slate-300 font-mono">{log.change} BTC → お釣り</div>
                )}
              </div>
            </div>
          </motion.div>
        ))}
      </AnimatePresence>

      {/* ─── 学習解説パネル ──────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 UTXO モデルとは？</p>
        <p>ビットコインは銀行口座のように「残高」を記録しません。代わりに <span className="text-btc-orange">UTXO（未使用トランザクション出力）</span> の集合で所有を管理します。</p>
        <p>送金時は自分のUTXOを<span className="text-accent-cyan">全額消費</span>し、受取人向けと自分へのお釣り用の新しいUTXOを作成します。</p>
        <p>送金ではコインの総量は増えません。入力の合計と出力の合計の差は手数料になり、採掘者が受け取ります（この画面では手数料 0 です）。</p>
      </div>
    </div>
  );
}
