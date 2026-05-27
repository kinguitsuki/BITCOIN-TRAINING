'use client';

import { useState } from 'react';
import { motion } from 'framer-motion';
import { Blocks, Coins, Users } from 'lucide-react';
import BlockVisualizer from '@/components/BlockVisualizer';
import TokenFactory from '@/components/TokenFactory';
import AccountBalances from '@/components/AccountBalances';

const TABS = [
  { id: 'blocks',  label: 'ブロック可視化', icon: Blocks },
  { id: 'tokens',  label: 'ERC-20 発行',   icon: Coins  },
  { id: 'accounts', label: 'アカウント',   icon: Users  },
] as const;

type TabId = typeof TABS[number]['id'];

export default function EthereumPage() {
  const [tab, setTab] = useState<TabId>('blocks');

  return (
    <div className="max-w-5xl mx-auto px-4 py-10 space-y-8">
      {/* ページヘッダー */}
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

      {/* タブ */}
      <div className="flex gap-1 bg-chain-card border border-chain-border rounded-xl p-1">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-medium transition-all ${
              tab === id
                ? 'bg-eth-blue/15 text-eth-blue'
                : 'text-slate-400 hover:text-white hover:bg-white/5'
            }`}
          >
            <Icon className="w-4 h-4" />
            <span className="hidden sm:inline">{label}</span>
          </button>
        ))}
      </div>

      {/* タブコンテンツ */}
      <motion.div
        key={tab}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
      >
        {tab === 'blocks'   && <BlockVisualizer />}
        {tab === 'tokens'   && <TokenFactory />}
        {tab === 'accounts' && <AccountBalances />}
      </motion.div>
    </div>
  );
}
