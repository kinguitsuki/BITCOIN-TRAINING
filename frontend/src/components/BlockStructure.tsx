'use client';
// ↑ useState（アコーディオンの開閉状態）を使うためブラウザ専用にする

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
// ↑ motion.div  → アニメーション付き div
//   AnimatePresence → アコーディオンの開閉時にスムーズなアニメーションをかける

import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';

// ── 型定義 ────────────────────────────────────────────────────────────────────
// ブロックヘッダーの各フィールドを表す型
interface Field {
  name:  string; // フィールド名（例: "Nonce"）
  size:  string; // バイト数（例: "4 bytes"）
  value: string; // サンプル値（学習用の具体的な数値）
  color: string; // カラーコード（フィールドを色分けして見分けやすくする）
  desc:  string; // クリックで開く詳細説明
}

// ── ブロックヘッダーフィールドの定義（計 80 bytes）────────────────────────────
// ビットコインのブロックヘッダーは常に固定 80 bytes。
// この 80 bytes だけで「有効なブロックかどうか」を SPV クライアントが検証できる。
const BLOCK_FIELDS: Field[] = [
  {
    name:  'Version',
    size:  '4 bytes',
    value: '0x20000000',
    color: '#627EEA',
    desc:  'ブロックフォーマットのバージョン番号。ソフトフォークのシグナリングにも使われる。',
  },
  {
    name:  'Previous Hash',
    size:  '32 bytes',
    value: '0000...a3b2',
    color: '#8b5cf6',
    // ← チェーンの核心: 前のブロックのハッシュをここに埋め込む。
    //   1 ビットでも変えると全後続ブロックの再計算が必要になり、改ざんが事実上不可能になる。
    desc:  '前のブロックの SHA-256(SHA-256(ヘッダー))。これがチェーンを形成する鍵。',
  },
  {
    name:  'Merkle Root',
    size:  '32 bytes',
    value: 'f4a1...9c03',
    color: '#10b981',
    // ← ブロック内の全 TX を二分木状にハッシュした「要約値」。
    //   1 件の TX を改ざんすると Merkle Root が変わり、ヘッダーのハッシュも変わる。
    desc:  '全トランザクションのハッシュツリー（マークルツリー）の根。TX改ざんを検知できる。',
  },
  {
    name:  'Timestamp',
    size:  '4 bytes',
    value: '1716825600',
    color: '#f59e0b',
    // Unix エポック秒（1970-01-01 00:00:00 UTC からの秒数）
    desc:  'Unix エポック秒。採掘開始時刻の近似値（±2時間まで許容される）。',
  },
  {
    name:  'Difficulty Bits',
    size:  '4 bytes',
    value: '0x1703a30c',
    color: '#F7931A',
    // コンパクト形式の難易度ターゲット。値が小さいほど先頭ゼロが多く必要 = 難しい。
    // ビットコインは 2 週間ごとに全ノードが自動調整する。
    desc:  'コンパクト形式のターゲット難易度。先頭ゼロ桁数を決める値。',
  },
  {
    name:  'Nonce',
    size:  '4 bytes',
    value: '3,141,592,653',
    color: '#ec4899',
    // ← Proof of Work の本体。マイナーはこの 32bit 値を 0〜2^32 まで変えながら
    //   「ハッシュが難易度ターゲット以下」になる値を総当たりで探す。
    //   これが計算コスト = 電力消費 = 改ざんコストになる。
    desc:  'マイナーがハッシュ条件を満たすまで変化させる32bitカウンター。これがPoWの計算コスト。',
  },
];

// ── トランザクション構造の定義 ────────────────────────────────────────────────
// ビットコインの TX は Version / Inputs / Outputs / Locktime で構成される。
// 各フィールドのサイズは「varint（可変長整数）」や「variable」で、固定長ではない。
const TX_STRUCTURE = [
  { name: 'Version',      size: '4',        color: '#627EEA' },
  { name: 'Input Count',  size: 'varint',   color: '#8b5cf6' },
  {
    name: 'Inputs',
    size: 'variable',
    color: '#10b981',
    // Inputs の中に UTXO への参照（TxID + Vout）と署名（ScriptSig）が入る
    sub: ['TxID (32b)', 'Vout (4b)', 'ScriptSig', 'Sequence (4b)'],
  },
  { name: 'Output Count', size: 'varint',   color: '#f59e0b' },
  {
    name: 'Outputs',
    size: 'variable',
    color: '#F7931A',
    // Outputs の中に送金額（サトシ単位）と受取条件スクリプトが入る
    sub: ['Value (8b)', 'ScriptPubKey'],
  },
  { name: 'Locktime',     size: '4',        color: '#ec4899' },
];

// ════════════════════════════════════════════════════════════
// BlockStructure — ビットコインブロックのバイナリ構造を解説するコンポーネント
//
// 構成:
//   ① ブロックヘッダー（80 bytes）を色分けアコーディオンで表示
//   ② ブロック構成比（Header / CoinbaseTX / Transactions / Witness）をプログレスバーで表示
//   ③ トランザクションの各フィールドをタグカード形式で表示
//
// 学習ポイント:
//   - Nonce を変えながら SHA-256 をかけ続けるのが「マイニング」の本質
//   - Previous Hash がチェーン構造の鍵
//   - Merkle Root が TX 改ざん検知の仕組み
// ════════════════════════════════════════════════════════════
export default function BlockStructure() {

  // 現在開いているアコーディオンのフィールド名（null = 全て閉じた状態）
  const [expandedField, setExpandedField] = useState<string | null>(null);

  return (
    <div className="space-y-6">

      {/* ─── ヘッダー ──────────────────────────────────────────────────── */}
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-btc-orange/15 flex items-center justify-center shrink-0">
          <BookOpen className="w-5 h-5 text-btc-orange" />
        </div>
        <div>
          <h2 className="text-lg font-bold text-white">ブロック構造</h2>
          <p className="text-sm text-slate-400 mt-0.5">ビットコインブロックのバイナリ構造を解剖する</p>
        </div>
      </div>

      {/* ─── ブロックヘッダーフィールド（アコーディオン）────────────────
          クリックしたフィールドだけが開く。同じフィールドをもう一度クリックで閉じる。
          AnimatePresence + height: 0→auto でスムーズな開閉アニメーション。          */}
      <div>
        <h3 className="text-sm font-medium text-white mb-3">ブロックヘッダー（80 bytes）</h3>
        <div className="space-y-2">
          {BLOCK_FIELDS.map((field) => (
            <div key={field.name} className="rounded-xl border border-chain-border bg-chain-card overflow-hidden">

              {/* クリック可能なヘッダー行 */}
              <button
                onClick={() => setExpandedField(s => s === field.name ? null : field.name)}
                className="w-full flex items-center gap-3 p-3 hover:bg-white/3 transition-colors"
              >
                {/* 左端のカラーバー: そのフィールドの「色」を視覚的に示す */}
                <div
                  className="w-3 h-8 rounded shrink-0"
                  style={{ backgroundColor: field.color + '50', borderLeft: `3px solid ${field.color}` }}
                />
                <div className="flex-1 text-left">
                  <div className="flex items-center justify-between">
                    <span className="text-white font-medium text-sm">{field.name}</span>
                    <span className="text-slate-500 text-xs font-mono">{field.size}</span>
                  </div>
                  {/* サンプル値（実際のビットコインブロックから取った具体的な値）*/}
                  <div className="hash text-xs mt-0.5" style={{ color: field.color }}>
                    {field.value}
                  </div>
                </div>
                {/* 開いているかどうかでアイコンを切り替え */}
                {expandedField === field.name
                  ? <ChevronUp className="w-4 h-4 text-slate-500 shrink-0" />
                  : <ChevronDown className="w-4 h-4 text-slate-500 shrink-0" />
                }
              </button>

              {/* ── 展開パネル ────────────────────────────────────────────
                  AnimatePresence の exit があるので、閉じるときにもアニメーションする */}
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

      {/* ─── ブロック構成比プログレスバー ───────────────────────────────
          実際のブロックのデータ構成をおおまかな割合で可視化する。
          motion.div の width アニメーション: 0% → pct% でバーが伸びる。       */}
      <div>
        <h3 className="text-sm font-medium text-white mb-3">ブロック構成（最大 4 MB weight）</h3>
        <div className="rounded-xl border border-chain-border bg-chain-card p-4 space-y-3">
          {[
            { label: 'Header',       pct:  2, color: '#627EEA', desc: '80 bytes 固定' },
            { label: 'Coinbase TX',  pct:  5, color: '#F7931A', desc: 'マイナー報酬TX' },
            { label: 'Transactions', pct: 88, color: '#10b981', desc: '通常のユーザーTX（可変）' },
            { label: 'Witness Data', pct:  5, color: '#8b5cf6', desc: 'SegWit署名データ' },
          ].map(({ label, pct, color, desc }) => (
            <div key={label}>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-white">{label}</span>
                <span className="text-slate-400">{desc}</span>
              </div>
              {/* バーが画面に入ったときに伸びるアニメーション */}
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

      {/* ─── トランザクション構造タグカード ─────────────────────────────
          TX の各フィールドをカード形式で並べる。
          sub プロパティがあるフィールドは「└ 子フィールド」を字下げで表示。  */}
      <div>
        <h3 className="text-sm font-medium text-white mb-3">トランザクション構造</h3>
        <div className="flex flex-wrap gap-1.5">
          {TX_STRUCTURE.map((field) => (
            <div
              key={field.name}
              className="rounded-lg px-3 py-2 text-xs"
              style={{ backgroundColor: field.color + '20', border: `1px solid ${field.color}40` }}
            >
              {/* フィールド名（色付き）*/}
              <div className="font-medium" style={{ color: field.color }}>{field.name}</div>
              {/* バイト数・型情報 */}
              <div className="text-slate-500 font-mono">{field.size}</div>
              {/* サブフィールドがあれば字下げで列挙 */}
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

      {/* ─── 学習解説パネル ──────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 なぜ80バイトのヘッダーが重要？</p>
        <p>ライトクライアント（SPV）はヘッダーだけをダウンロードすれば、ブロックの有効性をほぼ検証できます。</p>
        <p><span className="text-accent-cyan">Merkle Root</span> を使うことで、特定のTXがそのブロックに含まれるかを <span className="text-btc-orange">O(log n)</span> で証明できます。</p>
      </div>
    </div>
  );
}
