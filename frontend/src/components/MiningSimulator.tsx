'use client';

import { useState, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Cpu, Play, Square, RefreshCw } from 'lucide-react';

// ── 型定義 ────────────────────────────────────────────────────────────────────
// マイニングの現在状態をひとまとめにする型
interface MineState {
  status:   'idle' | 'mining' | 'found' | 'gaveup'; // 待機中 / 計算中 / 発見済み / 上限で打ち切り
  nonce:    number;   // 現在試している Nonce（毎回 +1 される）
  attempts: number;   // 累計試行回数（UI 表示用）
  hash:     string;   // 直近の SHA-256 結果（64 文字の 16 進数）
  elapsed:  number;   // 経過時間（秒）
}

// ── ユーティリティ関数 ────────────────────────────────────────────────────────

// ブラウザ内蔵の Web Crypto API で本物の SHA-256 を計算する
// 外部ライブラリ不要・Node.js なしでもブラウザだけで動く
// 返り値: 64 文字の 16 進数文字列（例: "0000a1b2c3..."）
async function sha256(data: string): Promise<string> {
  // 文字列 → バイト列（Uint8Array）に変換
  const buf = new TextEncoder().encode(data);

  // SHA-256 ハッシュを計算（ArrayBuffer が返る）
  const digest = await crypto.subtle.digest('SHA-256', buf);

  // ArrayBuffer → バイト配列 → 16進数文字列 に変換
  return Array.from(new Uint8Array(digest))
    .map(b => b.toString(16).padStart(2, '0')) // 1バイト = 2文字（"0a" 形式）
    .join('');
}

// 打ち切りまでの試行回数 = 平均試行回数（16^難易度）の何倍まで続けるか
// 平均の 8 倍まで試して見つからない確率は e^-8 ≈ 0.03%（難易度によらない）
const MAX_ATTEMPTS_FACTOR = 8;

// ブロックヘッダーの初期値生成用: ランダムな 16 進数文字列
function randomHex(len = 64) {
  return Array.from({ length: len }, () =>
    '0123456789abcdef'[Math.floor(Math.random() * 16)]
  ).join('');
}

// ════════════════════════════════════════════════════════════
// MiningSimulator — Proof of Work を体験するコンポーネント
//
// PoW（Proof of Work）の仕組み:
//   ブロックヘッダーデータ + Nonce を SHA-256 でハッシュ計算
//   → 結果が「先頭 N 個がゼロ」になる Nonce を探し続ける
//   → 見つかれば「ブロック発見！」
//
// なぜこれが「仕事の証明」になるの？:
//   正しい Nonce を見つけるには大量の計算が必要
//   → 計算コストが「仕事の証明」になる
//   → 改ざんするには全部やり直す必要があり、現実的に不可能
//
// 実装上の工夫:
//   async/await + setTimeout(0) で UI をブロックせずに計算を継続する
//   miningRef で「停止ボタンが押されたか」を async 関数の外から制御する
// ════════════════════════════════════════════════════════════
export default function MiningSimulator() {

  // 難易度 = ハッシュの先頭に必要なゼロの個数（1〜5）
  // 難易度 N → 平均 16^N 回の試行が必要（16進数の確率）
  const [difficulty, setDifficulty] = useState(3);

  // ブロックヘッダーの固定データ（ページロード時に 1 回だけ生成）
  // 本番のビットコインも同じフィールドを持つ
  const [blockData] = useState({
    prevHash:   randomHex(),                    // 前のブロックのハッシュ
    merkleRoot: randomHex(),                    // トランザクション一覧のハッシュ
    timestamp:  Math.floor(Date.now() / 1000), // 現在時刻（Unix 秒）
    height:     850_000,                        // ブロック高さ（本番 BTC 相当の値）
  });

  // マイニングの現在状態（UI 全体で使う）
  const [state, setState] = useState<MineState>({
    status:   'idle',
    nonce:    0,
    attempts: 0,
    hash:     '0'.repeat(64), // 初期表示用のダミーハッシュ
    elapsed:  0,
  });

  // 最近試したハッシュの一覧（「計算してる感」を見せるための表示）
  const [recentHashes, setRecentHashes] = useState<string[]>([]);

  // useRef: async ループの外から「停止」を伝えるフラグ
  // useState と違い変更してもリレンダーしないため、async ループのフラグに最適
  const miningRef   = useRef(false);
  const startTimeRef = useRef(0); // 開始時刻（経過時間の計算用）

  // 難易度に対応するターゲット文字列（例: difficulty=3 → "000"）
  const target = '0'.repeat(difficulty);

  // 難易度に対応する平均試行回数（16進数なので 16^difficulty）と、打ち切りの上限
  const difficultyExpected = Math.pow(16, difficulty);
  const maxAttempts = difficultyExpected * MAX_ATTEMPTS_FACTOR;

  // ── マイニングループ ────────────────────────────────────────────────────────
  // useCallback: blockData と難易度が変わらない限り同じ関数参照を維持する
  const mine = useCallback(async () => {
    // ① フラグと開始時刻をセット
    miningRef.current  = true;
    startTimeRef.current = Date.now();

    setState(s => ({ ...s, status: 'mining', attempts: 0 }));
    setRecentHashes([]);

    let nonce = 0;
    // ブロックヘッダーの固定部分を先に文字列結合しておく（ループ内の処理を軽くする）
    const header = `${blockData.prevHash}${blockData.merkleRoot}${blockData.timestamp}`;

    // 画面更新の間隔。難易度が高いと試行が多いので、待ち時間（1 回 数ミリ秒）が積み重ならないよう広げる
    const batch = difficulty >= 4 ? 500 : 10;

    // ② Nonce を 0 から 1 ずつ増やしながら SHA-256 を計算し続けるループ
    while (miningRef.current) {
      const hash    = await sha256(`${header}:${nonce}`); // 本物の SHA-256 計算
      const elapsed = (Date.now() - startTimeRef.current) / 1000;

      // ③ 一定回数ごとに UI を更新（毎回だと描画負荷が高すぎるため間引く）
      if (nonce % batch === 0) {
        setState({ status: 'mining', nonce, attempts: nonce, hash, elapsed });
        setRecentHashes(prev => [hash, ...prev.slice(0, 4)]); // 最新 5 件だけ保持
        // await setTimeout(0): 一瞬だけ JS スレッドを解放して UI スレッドに仕事をさせる
        // これがないとブラウザが固まる（イベントループをブロックしないための工夫）
        await new Promise(r => setTimeout(r, 0));
      }

      // ④ 条件達成チェック: ハッシュの先頭が target（"000..."）で始まれば成功
      if (hash.startsWith(target)) {
        setState({ status: 'found', nonce, attempts: nonce, hash, elapsed });
        setRecentHashes(prev => [hash, ...prev.slice(0, 4)]);
        miningRef.current = false; // ループ終了フラグを立てる
        return;
      }

      nonce++;

      // ⑤ 安全策: 無限ループにならないよう上限を設ける。黙って止めず、打ち切ったことを画面に出す
      if (nonce >= maxAttempts) {
        miningRef.current = false;
        setState({ status: 'gaveup', nonce, attempts: nonce, hash, elapsed });
        return;
      }
    }

    // 停止ボタンで抜けた場合、状態を idle に戻す
    setState(s => s.status === 'mining' ? { ...s, status: 'idle' } : s);
  }, [blockData, target, maxAttempts, difficulty]);

  // 停止ボタン: miningRef を false にすると次のループで while が終わる
  const stop = () => {
    miningRef.current = false;
    setState(s => ({ ...s, status: 'idle' }));
  };

  // リセット: 停止 + 全状態を初期値に戻す
  const reset = () => {
    stop();
    setState({ status: 'idle', nonce: 0, attempts: 0, hash: '0'.repeat(64), elapsed: 0 });
    setRecentHashes([]);
  };

  // ── JSX ──────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-5">

      {/* ─── ヘッダー ──────────────────────────────────────────────────── */}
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

      {/* ─── ブロックヘッダー表示 ───────────────────────────────────────
          Nonce だけが変化し続け、他のフィールドは固定
          本番ビットコインも全く同じ構造を持つ                          */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 space-y-2 text-xs font-mono">
        <div className="text-slate-400 font-sans text-sm font-medium mb-2">ブロックヘッダー</div>
        {[
          ['高さ',           String(blockData.height)],
          ['前ブロックHash', blockData.prevHash.slice(0, 32) + '…'],
          ['MerkleRoot',    blockData.merkleRoot.slice(0, 32) + '…'],
          ['Timestamp',     String(blockData.timestamp)],
          ['Nonce',         String(state.nonce)], // ← ここだけがマイニング中に変化する
        ].map(([k, v]) => (
          <div key={k} className="flex gap-3">
            <span className="text-slate-500 w-32 shrink-0">{k}:</span>
            {/* Nonce だけシアンで強調表示（マイナーが操作できる唯一の値） */}
            <span className={`text-slate-200 ${k === 'Nonce' ? 'text-accent-cyan font-bold' : ''}`}>{v}</span>
          </div>
        ))}
      </div>

      {/* ─── 難易度スライダー ────────────────────────────────────────────
          難易度 N → 先頭 N 個のゼロが必要 → 平均 16^N 回の試行
          本番ビットコインは約 20 桁（2024 年ごろ。ハッシュ全体は 64 桁） */}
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
          min={1} max={5} value={difficulty}
          // 難易度を変えたらリセットして新しい条件でやり直す
          onChange={e => { reset(); setDifficulty(Number(e.target.value)); }}
          className="w-full accent-btc-orange"
        />
        <div className="flex justify-between text-xs text-slate-500 mt-1">
          <span>1（簡単 / 約16回）</span>
          <span>5（時間がかかる / 約100万回）</span>
        </div>
      </div>

      {/* ─── 現在のハッシュ表示 ─────────────────────────────────────────
          先頭 N 文字をオレンジで強調 → 「ゼロが何個揃っているか」が一目でわかる
          mining 中は hash-flicker（CSS アニメ）でちらつかせる          */}
      <div className={`rounded-xl border p-4 transition-colors ${
        state.status === 'found'  ? 'border-success-green bg-success-green/5' :
        state.status === 'mining' ? 'border-btc-orange/40 bg-btc-orange/5'   :
                                    'border-chain-border bg-chain-card'
      }`}>
        <div className="text-xs text-slate-400 mb-2">現在の Hash（SHA-256 計算結果）</div>
        <div className={`hash text-sm break-all ${
          state.status === 'found' ? 'text-success-green' : 'text-white'
        } ${state.status === 'mining' ? 'hash-flicker' : ''}`}>
          {/* 先頭 difficulty 文字（ゼロ部分）をオレンジ色で目立たせる */}
          <span className="text-btc-orange">{state.hash.slice(0, difficulty)}</span>
          {state.hash.slice(difficulty)}
        </div>

        {/* 統計情報（マイニング中 or 完了後に表示） */}
        {state.status !== 'idle' && (
          <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-400">
            <span>試行回数: <span className="text-white font-mono">{state.attempts.toLocaleString()}</span></span>
            <span>経過時間: <span className="text-white font-mono">{state.elapsed.toFixed(1)}s</span></span>
            {state.attempts > 0 && (
              // ハッシュレート = 試行回数 / 経過秒数（H/s = Hashes per second）
              <span>ハッシュレート: <span className="text-white font-mono">
                {Math.floor(state.attempts / Math.max(state.elapsed, 0.1)).toLocaleString()} H/s
              </span></span>
            )}
          </div>
        )}
      </div>

      {/* ─── 最近の試行ハッシュ一覧（計算してる感の可視化）────────────── */}
      <AnimatePresence>
        {recentHashes.length > 0 && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-1">
            <div className="text-xs text-slate-500 mb-1.5">最近の試行（先頭がゼロになるまで繰り返す）</div>
            {recentHashes.map((h, i) => (
              <div key={i} className="hash text-xs text-slate-600 truncate">{h}</div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>

      {/* ─── コントロールボタン ────────────────────────────────────────── */}
      <div className="flex gap-3">
        {state.status !== 'mining' ? (
          <button onClick={mine}
            className="flex-1 py-3 rounded-xl bg-btc-orange hover:bg-btc-orange/80 text-white font-semibold flex items-center justify-center gap-2 transition-all">
            <Play className="w-4 h-4" />マイニング開始
          </button>
        ) : (
          // 停止ボタン: miningRef.current = false にしてループを抜けさせる
          <button onClick={stop}
            className="flex-1 py-3 rounded-xl bg-red-600 hover:bg-red-500 text-white font-semibold flex items-center justify-center gap-2 transition-all">
            <Square className="w-4 h-4" />停止
          </button>
        )}
        <button onClick={reset}
          className="px-4 py-3 rounded-xl border border-chain-border hover:border-slate-500 text-slate-400 hover:text-white transition-all">
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* ─── ブロック発見！成功メッセージ ──────────────────────────────── */}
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

      {/* ─── 上限まで試して見つからなかったとき ─────────────────────────── */}
      {state.status === 'gaveup' && (
        <div role="status" className="rounded-xl border border-yellow-500/40 bg-yellow-500/10 p-4 text-center text-sm text-yellow-200">
          {state.attempts.toLocaleString()} 回（平均の {MAX_ATTEMPTS_FACTOR} 倍）試しても見つからなかったため、打ち切りました。
          難易度を下げて試してください。
        </div>
      )}

      {/* ─── 学習解説パネル ──────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 Proof of Work とは？</p>
        <p>ビットコインのマイナーは、ハッシュ値が <span className="text-btc-orange">ターゲット以下</span> になる Nonce を探す計算を繰り返します。</p>
        <p>難易度が高いほど先頭のゼロが増え、平均試行回数は <span className="text-accent-cyan">16^難易度</span> 回になります。</p>
        <p>本番のビットコインは、64桁のハッシュのうち先頭の約 <span className="text-btc-orange">20桁</span> がゼロになる必要があり、世界中のマシンが協力して10分に1ブロック発見します。</p>
      </div>
    </div>
  );
}
