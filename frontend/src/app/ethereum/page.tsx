'use client';
// ↑ useState（タブの選択状態）と framer-motion を使うためクライアント専用

import { useState } from 'react';
import { motion } from 'framer-motion';
import { Blocks, Coins, Users } from 'lucide-react';

// ── タブごとに表示するコンポーネントをインポート ──────────────────────────────
import BlockVisualizer  from '@/components/BlockVisualizer';  // ブロックチェーンのリアルタイム可視化
import TokenFactory     from '@/components/TokenFactory';      // ERC-20 トークンのデプロイフォーム
import AccountBalances  from '@/components/AccountBalances';   // ウォレット残高 & Hardhat アカウント

// ── タブ定義 ─────────────────────────────────────────────────────────────────
// `as const` で型を「リテラル型のタプル」に絞り込む。
// これにより TABS[number]['id'] が 'blocks' | 'tokens' | 'accounts' という
// ユニオン型になる（string より厳密な型安全）。
const TABS = [
  { id: 'blocks',   label: 'ブロック可視化', icon: Blocks },
  { id: 'tokens',   label: 'ERC-20 発行',   icon: Coins  },
  { id: 'accounts', label: 'アカウント',     icon: Users  },
] as const;

// TABS 配列から id の型だけを取り出す（'blocks' | 'tokens' | 'accounts'）
// これで setTab に無効な文字列を渡した場合に TypeScript がコンパイルエラーを出す
type TabId = typeof TABS[number]['id'];

// ════════════════════════════════════════════════════════════
// EthereumPage — Ethereum 学習コーナーのページ
//
// タブ切り替えで 3 つのコンポーネントを切り替えて表示する。
// タブが変わると key={tab} が変わり motion.div がフェードインアニメーションを再実行する。
//
// ① blocks   → BlockVisualizer  (WebSocket or モックのリアルタイムチェーン)
// ② tokens   → TokenFactory     (ERC-20 トークンをデプロイするフォーム)
// ③ accounts → AccountBalances  (ウォレット残高 & Hardhat テストアカウント)
// ════════════════════════════════════════════════════════════
export default function EthereumPage() {

  // 現在選択されているタブ ID（初期値は 'blocks'）
  const [tab, setTab] = useState<TabId>('blocks');

  return (
    <div className="max-w-5xl mx-auto px-4 py-10 space-y-8">

      {/* ─── ページヘッダー ──────────────────────────────────────────────
          ページ表示時に上から下へ 12px 動くフェードインアニメーション          */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-2xl bg-eth-blue/15 flex items-center justify-center text-3xl">⟠</div>
          <div>
            <h1 className="text-3xl font-bold text-white">Ethereum</h1>
            <p className="text-slate-400 text-sm">スマートコントラクト・ERC-20 トークン・ブロック構造を学ぶ</p>
          </div>
        </div>
      </motion.div>

      {/* ─── タブバー ────────────────────────────────────────────────────
          選択中のタブ: bg-eth-blue/15 text-eth-blue（青背景 + 青テキスト）
          それ以外: text-slate-400（グレー）+ ホバー時に白に変化               */}
      <div className="flex gap-1 bg-chain-card border border-chain-border rounded-xl p-1">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-medium transition-all ${
              tab === id
                ? 'bg-eth-blue/15 text-eth-blue'               // アクティブ状態
                : 'text-slate-400 hover:text-white hover:bg-white/5' // 非アクティブ状態
            }`}
          >
            <Icon className="w-4 h-4" />
            {/* hidden sm:inline: スマホではラベルを非表示にしてアイコンだけ見せる */}
            <span className="hidden sm:inline">{label}</span>
          </button>
        ))}
      </div>

      {/* ─── タブコンテンツ ──────────────────────────────────────────────
          key={tab} が変わるたびに framer-motion が新しいアニメーションを開始する。
          これにより「タブが切り替わるたびにコンテンツがフェードインする」演出になる。 */}
      <motion.div
        key={tab}                              // tab が変わると要素が再マウントされアニメーション再実行
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
      >
        {/* 選択中のタブIDに対応するコンポーネントだけ描画する */}
        {tab === 'blocks'   && <BlockVisualizer />}
        {tab === 'tokens'   && <TokenFactory />}
        {tab === 'accounts' && <AccountBalances />}
      </motion.div>

    </div>
  );
}
