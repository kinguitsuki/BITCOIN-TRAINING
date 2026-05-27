'use client';
// ↑ useState（タブの選択状態）と framer-motion を使うためクライアント専用

import { useState } from 'react';
import { motion } from 'framer-motion';
import { Wallet, Cpu, BookOpen } from 'lucide-react';

// ── タブごとに表示するコンポーネントをインポート ──────────────────────────────
import UTXOVisualizer  from '@/components/UTXOVisualizer';  // UTXO コインの送受信シミュレーター
import MiningSimulator from '@/components/MiningSimulator'; // SHA-256 Proof of Work 体験
import BlockStructure  from '@/components/BlockStructure';  // ブロックヘッダーのバイナリ構造解説

// ── タブ定義 ─────────────────────────────────────────────────────────────────
// `as const` で TABS を読み取り専用のリテラル型タプルにする。
// typeof TABS[number]['id'] で 'utxo' | 'mining' | 'structure' のユニオン型が得られる。
const TABS = [
  { id: 'utxo',      label: 'UTXO モデル',   icon: Wallet   },
  { id: 'mining',    label: 'マイニング',     icon: Cpu      },
  { id: 'structure', label: 'ブロック構造',   icon: BookOpen },
] as const;

// TABS の id フィールドの型を取り出す（'utxo' | 'mining' | 'structure'）
type TabId = typeof TABS[number]['id'];

// ════════════════════════════════════════════════════════════
// BitcoinPage — Bitcoin 学習コーナーのページ
//
// タブ切り替えで 3 つのコンポーネントを切り替えて表示する。
// Ethereum ページと同じ構造だが、カラーテーマが btc-orange（オレンジ）になる。
//
// ① utxo      → UTXOVisualizer   (Alice / Bob のコイン選択と送受信)
// ② mining    → MiningSimulator  (SHA-256 PoW の難易度調整体験)
// ③ structure → BlockStructure   (80バイトのブロックヘッダー分解)
// ════════════════════════════════════════════════════════════
export default function BitcoinPage() {

  // 現在選択されているタブ ID（初期値は 'utxo'）
  const [tab, setTab] = useState<TabId>('utxo');

  return (
    <div className="max-w-5xl mx-auto px-4 py-10 space-y-8">

      {/* ─── ページヘッダー ──────────────────────────────────────────────
          ページロード時に上から下へ 12px 動くフェードインアニメーション          */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-2xl bg-btc-orange/15 flex items-center justify-center text-3xl">₿</div>
          <div>
            <h1 className="text-3xl font-bold text-white">Bitcoin</h1>
            <p className="text-slate-400 text-sm">UTXO・Proof of Work・ブロック構造の仕組みを体験する</p>
          </div>
        </div>
      </motion.div>

      {/* ─── タブバー ────────────────────────────────────────────────────
          Bitcoin ページのアクティブカラーは btc-orange（オレンジ）。
          Ethereum ページの eth-blue（青）と区別することでブランドを明確化。   */}
      <div className="flex gap-1 bg-chain-card border border-chain-border rounded-xl p-1">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-medium transition-all ${
              tab === id
                ? 'bg-btc-orange/15 text-btc-orange'               // アクティブ: オレンジ
                : 'text-slate-400 hover:text-white hover:bg-white/5' // 非アクティブ: グレー
            }`}
          >
            <Icon className="w-4 h-4" />
            {/* hidden sm:inline: 画面が小さいときはアイコンのみ表示 */}
            <span className="hidden sm:inline">{label}</span>
          </button>
        ))}
      </div>

      {/* ─── タブコンテンツ ──────────────────────────────────────────────
          key={tab}: タブが変わると framer-motion がフェードインを再実行する。
          y: 8→0 のわずかな縦移動で「切り替わった感」を演出する。             */}
      <motion.div
        key={tab}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
      >
        {/* 選択中のタブ ID に対応するコンポーネントだけ描画する */}
        {tab === 'utxo'      && <UTXOVisualizer />}
        {tab === 'mining'    && <MiningSimulator />}
        {tab === 'structure' && <BlockStructure />}
      </motion.div>

    </div>
  );
}
