'use client';

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';

interface Field {
  name: string;
  size: string;
  value: string;
  color: string;
  desc: string;
}

const BLOCK_FIELDS: Field[] = [
  { name: 'Version',         size: '4 bytes',  value: '0x20000000',    color: '#627EEA', desc: 'ブロックフォーマットのバージョン番号。ソフトフォークのシグナリングにも使われる。' },
  { name: 'Previous Hash',   size: '32 bytes', value: '0000...a3b2',   color: '#8b5cf6', desc: '前のブロックの SHA-256(SHA-256(ヘッダー))。これがチェーンを形成する鍵。' },
  { name: 'Merkle Root',     size: '32 bytes', value: 'f4a1...9c03',   color: '#10b981', desc: '全トランザクションのハッシュツリー（マークルツリー）の根。TX改ざんを検知できる。' },
  { name: 'Timestamp',       size: '4 bytes',  value: '1716825600',    color: '#f59e0b', desc: 'Unix エポック秒。採掘開始時刻の近似値（±2時間まで許容される）。' },
  { name: 'Difficulty Bits', size: '4 bytes',  value: '0x1703a30c',    color: '#F7931A', desc: 'コンパクト形式のターゲット難易度。先頭ゼロ桁数を決める値。' },
  { name: 'Nonce',           size: '4 bytes',  value: '3,141,592,653', color: '#ec4899', desc: 'マイナーがハッシュ条件を満たすまで変化させる32bitカウンター。これがPoWの計算コスト。' },
];

const TX_STRUCTURE = [
  { name: 'Version',    size: '4',  color: '#627EEA' },
  { name: 'Input Count', size: 'varint', color: '#8b5cf6' },
  { name: 'Inputs',     size: 'variable', color: '#10b981', sub: ['TxID (32b)', 'Vout (4b)', 'ScriptSig', 'Sequence (4b)'] },
  { name: 'Output Count', size: 'varint', color: '#f59e0b' },
  { name: 'Outputs',    size: 'variable', color: '#F7931A', sub: ['Value (8b)', 'ScriptPubKey'] },
  { name: 'Locktime',   size: '4',  color: '#ec4899' },
];

export default function BlockStructure() {
  const [expandedField, setExpandedField] = useState<string | null>(null);

  return (
    <div className="space-y-6">
      {/* ヘッダー */}
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-btc-orange/15 flex items-center justify-center shrink-0">
          <BookOpen className="w-5 h-5 text-btc-orange" />
        </div>
        <div>
          <h2 className="text-lg font-bold text-white">ブロック構造</h2>
          <p className="text-sm text-slate-400 mt-0.5">ビットコインブロックのバイナリ構造を解剖する</p>
        </div>
      </div>

      {/* ブロックヘッダーフィールド */}
      <div>
        <h3 className="text-sm font-medium text-white mb-3">ブロックヘッダー（80 bytes）</h3>
        <div className="space-y-2">
          {BLOCK_FIELDS.map((field) => (
            <div key={field.name} className="rounded-xl border border-chain-border bg-chain-card overflow-hidden">
              <button
                onClick={() => setExpandedField(s => s === field.name ? null : field.name)}
                className="w-full flex items-center gap-3 p-3 hover:bg-white/3 transition-colors"
              >
                <div
                  className="w-3 h-8 rounded shrink-0"
                  style={{ backgroundColor: field.color + '50', borderLeft: `3px solid ${field.color}` }}
                />
                <div className="flex-1 text-left">
                  <div className="flex items-center justify-between">
                    <span className="text-white font-medium text-sm">{field.name}</span>
                    <span className="text-slate-500 text-xs font-mono">{field.size}</span>
                  </div>
                  <div className="hash text-xs mt-0.5" style={{ color: field.color }}>
                    {field.value}
                  </div>
                </div>
                {expandedField === field.name
                  ? <ChevronUp className="w-4 h-4 text-slate-500 shrink-0" />
                  : <ChevronDown className="w-4 h-4 text-slate-500 shrink-0" />
                }
              </button>
              <AnimatePresence>
                {expandedField === field.name && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className="overflow-hidden"
                  >
                    <div className="px-4 pb-3 text-sm text-slate-400 border-t border-chain-border pt-3">
                      {field.desc}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          ))}
        </div>
      </div>

      {/* ブロックサイズ内訳 */}
      <div>
        <h3 className="text-sm font-medium text-white mb-3">ブロック構成（最大 4 MB weight）</h3>
        <div className="rounded-xl border border-chain-border bg-chain-card p-4 space-y-3">
          {[
            { label: 'Header',        pct: 2,  color: '#627EEA', desc: '80 bytes 固定' },
            { label: 'Coinbase TX',   pct: 5,  color: '#F7931A', desc: 'マイナー報酬TX' },
            { label: 'Transactions',  pct: 88, color: '#10b981', desc: '通常のユーザーTX（可変）' },
            { label: 'Witness Data',  pct: 5,  color: '#8b5cf6', desc: 'SegWit署名データ' },
          ].map(({ label, pct, color, desc }) => (
            <div key={label}>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-white">{label}</span>
                <span className="text-slate-400">{desc}</span>
              </div>
              <div className="h-2 bg-chain-bg rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${pct}%` }}
                  transition={{ duration: 0.8, ease: 'easeOut' }}
                  className="h-full rounded-full"
                  style={{ backgroundColor: color }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* トランザクション構造 */}
      <div>
        <h3 className="text-sm font-medium text-white mb-3">トランザクション構造</h3>
        <div className="flex flex-wrap gap-1.5">
          {TX_STRUCTURE.map((field) => (
            <div key={field.name} className="rounded-lg px-3 py-2 text-xs"
              style={{ backgroundColor: field.color + '20', border: `1px solid ${field.color}40` }}>
              <div className="font-medium" style={{ color: field.color }}>{field.name}</div>
              <div className="text-slate-500 font-mono">{field.size}</div>
              {field.sub && (
                <div className="mt-1 space-y-0.5">
                  {field.sub.map(s => (
                    <div key={s} className="text-slate-500">└ {s}</div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* 解説 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 なぜ80バイトのヘッダーが重要？</p>
        <p>ライトクライアント（SPV）はヘッダーだけをダウンロードすれば、ブロックの有効性をほぼ検証できます。</p>
        <p><span className="text-accent-cyan">Merkle Root</span> を使うことで、特定のTXがそのブロックに含まれるかを <span className="text-btc-orange">O(log n)</span> で証明できます。</p>
      </div>
    </div>
  );
}
