'use client';

import Link from 'next/link';
import { motion } from 'framer-motion';
import { ArrowRight, Blocks, Cpu, Coins, Wallet } from 'lucide-react';
import BlockVisualizer from '@/components/BlockVisualizer';

const FEATURES_ETH = [
  { icon: Blocks,  label: 'ブロック可視化',      desc: 'リアルタイムでブロック生成を観察' },
  { icon: Coins,   label: 'ERC-20 トークン発行', desc: '自分のコインをチェーン上に作成'   },
];

const FEATURES_BTC = [
  { icon: Wallet,  label: 'UTXO モデル',         desc: 'ビットコインの所有権管理を体験'   },
  { icon: Cpu,     label: 'マイニング体験',        desc: '本物の SHA-256 で PoW を実感'   },
];

export default function Home() {
  return (
    <div className="max-w-7xl mx-auto px-4 py-12 space-y-16">
      {/* Hero */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="text-center space-y-4"
      >
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-eth-blue/10 border border-eth-blue/20 text-eth-blue text-sm mb-2">
          <span className="w-1.5 h-1.5 rounded-full bg-eth-blue animate-pulse" />
          Testnet · 学習用 · 完全無料
        </div>
        <h1 className="text-5xl font-bold text-white">
          ⛓ ChainLab
        </h1>
        <p className="text-xl text-slate-400 max-w-xl mx-auto">
          ブロックチェーンを<span className="text-white">視覚的</span>・<span className="text-white">インタラクティブ</span>に学ぶプラットフォーム
        </p>
        <p className="text-sm text-slate-500">
          Ethereum（Hardhat/Sepolia）と Bitcoin（Regtest/Testnet）を両方カバー
        </p>
      </motion.div>

      {/* 学習コースカード */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Ethereum カード */}
        <motion.div
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
        >
          <Link href="/ethereum" className="block group">
            <div className="rounded-2xl border border-eth-blue/20 bg-chain-card hover:border-eth-blue/50 hover:glow-eth p-6 transition-all h-full">
              <div className="flex items-start justify-between mb-4">
                <div className="w-14 h-14 rounded-2xl bg-eth-blue/15 flex items-center justify-center">
                  <span className="text-3xl">⟠</span>
                </div>
                <ArrowRight className="w-5 h-5 text-slate-600 group-hover:text-eth-blue group-hover:translate-x-1 transition-all" />
              </div>
              <h2 className="text-2xl font-bold text-white mb-1">Ethereum</h2>
              <p className="text-slate-400 text-sm mb-5">スマートコントラクト・ERC-20・DeFiの基礎</p>
              <div className="space-y-3">
                {FEATURES_ETH.map(({ icon: Icon, label, desc }) => (
                  <div key={label} className="flex items-start gap-3">
                    <Icon className="w-4 h-4 text-eth-blue mt-0.5 shrink-0" />
                    <div>
                      <div className="text-white text-sm font-medium">{label}</div>
                      <div className="text-slate-500 text-xs">{desc}</div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-5 flex gap-2">
                <span className="text-xs px-2 py-0.5 rounded-full bg-eth-blue/10 text-eth-blue border border-eth-blue/20">Hardhat Local</span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-chain-border text-slate-400">Sepolia Testnet</span>
              </div>
            </div>
          </Link>
        </motion.div>

        {/* Bitcoin カード */}
        <motion.div
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5, delay: 0.2 }}
        >
          <Link href="/bitcoin" className="block group">
            <div className="rounded-2xl border border-btc-orange/20 bg-chain-card hover:border-btc-orange/50 hover:glow-btc p-6 transition-all h-full">
              <div className="flex items-start justify-between mb-4">
                <div className="w-14 h-14 rounded-2xl bg-btc-orange/15 flex items-center justify-center">
                  <span className="text-3xl">₿</span>
                </div>
                <ArrowRight className="w-5 h-5 text-slate-600 group-hover:text-btc-orange group-hover:translate-x-1 transition-all" />
              </div>
              <h2 className="text-2xl font-bold text-white mb-1">Bitcoin</h2>
              <p className="text-slate-400 text-sm mb-5">UTXO・Proof of Work・ブロック構造の基礎</p>
              <div className="space-y-3">
                {FEATURES_BTC.map(({ icon: Icon, label, desc }) => (
                  <div key={label} className="flex items-start gap-3">
                    <Icon className="w-4 h-4 text-btc-orange mt-0.5 shrink-0" />
                    <div>
                      <div className="text-white text-sm font-medium">{label}</div>
                      <div className="text-slate-500 text-xs">{desc}</div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-5 flex gap-2">
                <span className="text-xs px-2 py-0.5 rounded-full bg-btc-orange/10 text-btc-orange border border-btc-orange/20">Regtest</span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-chain-border text-slate-400">Testnet3</span>
              </div>
            </div>
          </Link>
        </motion.div>
      </div>

      {/* ライブブロックビジュアライザー */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.3 }}
        className="rounded-2xl border border-chain-border bg-chain-card p-6"
      >
        <BlockVisualizer />
      </motion.div>

      {/* 環境セットアップ */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.4 }}
        className="rounded-2xl border border-chain-border bg-chain-card p-6"
      >
        <h3 className="text-lg font-bold text-white mb-4">🚀 クイックスタート</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          {[
            {
              step: '1',
              title: 'Hardhat 起動',
              cmd: 'cd blockchain\nnpm install\nnpm run node',
              color: 'eth-blue',
            },
            {
              step: '2',
              title: 'コントラクトデプロイ',
              cmd: 'npm run deploy:local',
              color: 'accent-purple',
            },
            {
              step: '3',
              title: 'フロントエンド起動',
              cmd: 'cd frontend\nnpm install\nnpm run dev',
              color: 'success-green',
            },
          ].map(({ step, title, cmd, color }) => (
            <div key={step} className="space-y-2">
              <div className="flex items-center gap-2">
                <span className={`w-6 h-6 rounded-full bg-${color}/20 text-${color} text-xs font-bold flex items-center justify-center`}>
                  {step}
                </span>
                <span className="font-medium text-white">{title}</span>
              </div>
              <pre className="hash text-xs bg-chain-bg border border-chain-border rounded-lg p-3 text-accent-cyan whitespace-pre-wrap">
                {cmd}
              </pre>
            </div>
          ))}
        </div>
        <p className="text-xs text-slate-500 mt-4">
          または <code className="text-accent-cyan">python launcher.py</code> でワンクリック一括起動
        </p>
      </motion.div>
    </div>
  );
}
