'use client';
// ↑ このファイルはブラウザ側で動く（useState / WebSocket / setInterval を使うため必須）

import { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
// ↑ framer-motion: Reactネイティブのアニメーションライブラリ
//   motion.div  → アニメーション付きの div
//   AnimatePresence → リストの追加・削除時にアニメーションを制御する

import { Wifi, WifiOff, ChevronRight } from 'lucide-react';

// ── 型定義 ────────────────────────────────────────────────────────────────────
// ブロック 1 件分のデータ構造（Hardhat からも・モックでも同じ形）
interface Block {
  number:    number;  // ブロック番号（0, 1, 2, …）
  hash:      string;  // このブロックのハッシュ（指紋）
  parentHash: string; // ← チェーンの核心: 前ブロックのハッシュを記録する
  timestamp: number;  // 生成時刻（Unix 秒）
  txCount:   number;  // 含まれるトランザクション数
  gasUsed:   number;  // 実際に消費されたガス量
  gasLimit?: number;  // ブロックが受け入れられる最大ガス量
  isMock?:   boolean; // デモ用に作った偽ブロックか
}

// ── ユーティリティ関数 ────────────────────────────────────────────────────────

// Hardhat 未接続時のモック用: ランダムな16進数文字列を生成
// 本物のハッシュは SHA-256 だが、見た目の学習には疑似ランダムで十分
function randHex(len = 64) {
  return '0x' + Array.from({ length: len }, () =>
    '0123456789abcdef'[Math.floor(Math.random() * 16)]
  ).join('');
}

// モックブロックを 1 件生成する（Hardhat 未起動時のデモ用）
// parentHash には必ず前ブロックの hash を渡す（チェーンのつながりを画面で確かめられるように）
function mockBlock(number: number, parentHash: string): Block {
  return {
    number,
    hash:      randHex(),
    parentHash,
    // 0〜15 秒前のランダムな時刻（「○秒前」表示を自然に見せるため）
    timestamp: Math.floor(Date.now() / 1000) - Math.floor(Math.random() * 15),
    txCount:   Math.floor(Math.random() * 6),
    gasUsed:   Math.floor(Math.random() * 800_000),
    gasLimit:  30_000_000,
    isMock:    true,
  };
}

// つながったモックチェーンを count 件作る（最新が先頭）
function mockChain(count: number): Block[] {
  const chain: Block[] = [];
  for (let n = 1; n <= count; n++) {
    chain.unshift(mockBlock(n, chain[0]?.hash ?? randHex()));
  }
  return chain;
}

// ハッシュを短縮表示する（"0x1a2b…cd3e" 形式）
// 全64文字は長すぎるカードに入らないため先頭6・末尾4文字だけ表示
function shortHash(h: string) {
  return h.slice(0, 6) + '…' + h.slice(-4);
}

// タイムスタンプを「○秒前 / ○分前」の相対時刻に変換
function timeSince(ts: number) {
  const diff = Math.floor(Date.now() / 1000) - ts;
  if (diff < 60) return `${diff}秒前`;
  return `${Math.floor(diff / 60)}分前`;
}

// ════════════════════════════════════════════════════════════
// BlockVisualizer — ブロックチェーンをリアルタイムで可視化するコンポーネント
//
// 動作モード:
//   [Hardhat 起動中] WebSocket でリアルタイムに新ブロックを受信して表示
//   [Hardhat 未起動] 5 秒ごとにモックブロックを自動生成して表示
//
// 学習ポイント:
//   ブロックをクリックすると hash と parentHash が見え、
//   「前ブロックのハッシュを埋め込む」チェーン構造が体感できる
// ════════════════════════════════════════════════════════════
export default function BlockVisualizer() {
  // 表示中のブロックリスト（最新が先頭、最大 10 件）
  // 初期値は空にする。ここで乱数や現在時刻を使うと、サーバーで作った HTML と
  // ブラウザの初回描画が食い違う（hydration エラー）ため、下の useEffect の中で作る
  const [blocks, setBlocks] = useState<Block[]>([]);

  // クリックで選択されたブロック（詳細パネルに表示する）
  const [selected, setSelected] = useState<Block | null>(null);

  // FastAPI WebSocket への接続状態（true=実ノード接続中 / false=モック）
  const [connected, setConnected] = useState(false);

  // useRef: レンダーをまたいで値を保持する（useState と違い変更してもリレンダーしない）
  const wsRef    = useRef<WebSocket | null>(null);    // WebSocket インスタンスを保持
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null); // モック用タイマー

  // useCallback: addBlock を依存配列に含める際に同一参照を保証する
  const addBlock = useCallback((blk: Block) => {
    // 新ブロックをリスト先頭に追加し、古い方から切り捨てて最大 10 件を維持
    // 本物のブロックが届いたら、つながらないモックは取り除く
    setBlocks(prev => [blk, ...prev.filter(b => !b.isMock).slice(0, 9)]);
  }, []);

  // ── WebSocket 接続 & モックタイマー管理 ──────────────────────────────────
  // useEffect: コンポーネントのマウント時に 1 回だけ実行される副作用
  useEffect(() => {

    // ⓪ 起動直後に 6 件のモックブロックを表示しておく（ブラウザ側だけで実行される）
    setBlocks(prev => prev.length ? prev : mockChain(6));

    // ① FastAPI バックエンドの WebSocket に接続を試みる
    try {
      const ws = new WebSocket('ws://localhost:8000/ws');
      wsRef.current = ws;

      ws.onopen    = () => setConnected(true);   // 接続成功 → インジケーターを緑に
      ws.onclose   = () => setConnected(false);  // 切断 → インジケーターを黄色に
      ws.onerror   = () => setConnected(false);  // エラーも同様

      // バックエンドから "new_block" メッセージが届いたときの処理
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);           // JSON 文字列 → オブジェクトに変換
        if (msg.type === 'new_block') {
          addBlock(msg.data as Block);            // ブロックリストに追加
        }
      };
    } catch {
      // WebSocket が使えない環境（SSR など）でもクラッシュしないよう catch
    }

    // ② モックモード: WebSocket が繋がっていないときだけ 5 秒ごとに偽ブロックを追加
    timerRef.current = setInterval(() => {
      const isWsOpen = wsRef.current?.readyState === WebSocket.OPEN;
      if (!isWsOpen) {
        setBlocks(prev => {
          const nextNum = (prev[0]?.number ?? 0) + 1;
          return [mockBlock(nextNum, prev[0]?.hash ?? randHex()), ...prev.slice(0, 9)];
        });
      }
    }, 5000);

    // ③ クリーンアップ: コンポーネントがアンマウントされるときに後片付け
    //    （React の StrictMode では mount → unmount → mount が起きるため必須）
    return () => {
      wsRef.current?.close();
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [addBlock]); // addBlock は useCallback で安定しているので無限ループしない

  // ── JSX（見た目の定義）──────────────────────────────────────────────────────
  return (
    <div className="space-y-5">

      {/* ─── ヘッダー行: タイトル + 接続状態インジケーター ─────────────── */}
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-white">ライブ ブロックチェーン</h2>
        <div className="flex items-center gap-1.5 text-xs">
          {connected ? (
            // Hardhat に繋がっている → 緑のWifiアイコン
            <><Wifi className="w-3.5 h-3.5 text-success-green" /><span className="text-success-green">Hardhat接続中</span></>
          ) : (
            // 繋がっていない → 黄色のWifiOffアイコン（モックモード）
            <><WifiOff className="w-3.5 h-3.5 text-yellow-400" /><span className="text-yellow-400">モックモード</span></>
          )}
        </div>
      </div>

      {/* ─── ブロックチェーン横スクロール ─────────────────────────────────
          最新ブロックが左端、古いブロックが右に並ぶ（←チェーン方向）        */}
      <div className="overflow-x-auto pb-3">
        <div className="flex items-center gap-0 min-w-max py-2 px-1">

          {/* AnimatePresence: リスト内の要素が追加・削除されるとき
              initial=false → 初回レンダー時のアニメーションをスキップ
              mode="popLayout" → 削除アニメーションが完了してから追加アニメーション開始 */}
          <AnimatePresence initial={false} mode="popLayout">
            {blocks.map((blk, i) => (
              <motion.div
                key={blk.hash}  // ← key が変わると framer-motion が「新要素」と認識してアニメーション
                // 新ブロックが左からスライドインするアニメーション
                initial={{ opacity: 0, x: -50, scale: 0.85 }}
                animate={{ opacity: 1, x: 0,   scale: 1    }}
                exit=   {{ opacity: 0,           scale: 0.8  }}
                transition={{ duration: 0.35, ease: 'easeOut' }}
                className="flex items-center"
              >
                {/* ── ブロックカード ──────────────────────────────────── */}
                <button
                  onClick={() =>
                    // 同じブロックをクリックしたら閉じる（トグル）
                    setSelected(s => s?.hash === blk.hash ? null : blk)
                  }
                  className={`w-36 rounded-xl border p-3 text-left transition-all ${
                    selected?.hash === blk.hash
                      ? 'border-eth-blue bg-eth-blue/10 glow-eth'  // 選択中: 青くハイライト
                      : 'border-chain-border bg-chain-card hover:border-eth-blue/40'
                  } ${i === 0 ? 'ring-1 ring-accent-cyan/30' : ''}` // 最新ブロックだけシアンのリング
                  }
                >
                  <div className="text-xs text-slate-500 mb-0.5">Block</div>
                  <div className="text-xl font-bold text-white">#{blk.number}</div>
                  {/* shortHash: 全64文字は長いので先頭6・末尾4文字だけ表示 */}
                  <div className="hash text-slate-500 mt-1 text-xs">{shortHash(blk.hash)}</div>
                  <div className="mt-2 flex justify-between text-xs text-slate-400">
                    <span>{blk.txCount} TX</span>
                    <span>{timeSince(blk.timestamp)}</span>
                  </div>
                </button>

                {/* ── チェーン接続線（最後のブロックには表示しない）──────── */}
                {i < blocks.length - 1 && (
                  <div className="flex items-center shrink-0 w-7">
                    <div className="chain-line" />{/* globals.css で定義したグラデーション線 */}
                    <ChevronRight className="w-3 h-3 text-accent-purple shrink-0 -ml-0.5" />
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </div>

      {/* ─── ブロック詳細パネル（クリック時に表示） ────────────────────────
          AnimatePresence で selected が null↔Block に変わるときにフェードアニメーション */}
      <AnimatePresence>
        {selected && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit=   {{ opacity: 0, y: 8 }}
            transition={{ duration: 0.2 }}
            className="rounded-xl border border-eth-blue/30 bg-eth-blue/5 p-5"
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-bold text-eth-blue">Block #{selected.number} 詳細</h3>
              <button onClick={() => setSelected(null)} className="text-slate-500 hover:text-white text-xs">
                閉じる
              </button>
            </div>

            {/* ハッシュの親子関係をここで確認できる
                hash      = このブロックの指紋
                parentHash = 前ブロックの指紋（チェーン構造の証拠） */}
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

      {/* ─── 学習解説パネル ──────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 ブロックチェーンとは？</p>
        <p>各ブロックには <span className="text-accent-cyan">parentHash</span> フィールドがあり、前のブロックのハッシュを記録しています。</p>
        <p>これがチェーン（鎖）となり、過去のデータを改ざんできない仕組みを作ります。</p>
        <p>ブロックをクリックして <span className="text-eth-blue">Hash と parentHash</span> の関係を確認してみましょう。</p>
      </div>
    </div>
  );
}
