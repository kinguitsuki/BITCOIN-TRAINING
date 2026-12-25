'use client';

import { useState } from 'react';
import { useWriteContract, useWaitForTransactionReceipt, useAccount } from 'wagmi';
// ↑ wagmi のフック群
//   useAccount               → 現在接続中のウォレット情報（アドレス・接続状態）
//   useWriteContract         → コントラクトへの書き込み（トランザクション送信）
//   useWaitForTransactionReceipt → TX がブロックに含まれるまで待つ

import { motion, AnimatePresence } from 'framer-motion';
import { Coins, CheckCircle, Copy, Loader2, AlertCircle } from 'lucide-react';
import { FACTORY_ADDRESS, FACTORY_ABI } from '@/config/contracts';

// ── 型定義 ────────────────────────────────────────────────────────────────────
// デプロイ済みトークンの記録（UI上の履歴表示用）
interface DeployedToken {
  name:     string;
  symbol:   string;
  supply:   string;
  decimals: string;
  txHash:   string; // トランザクションハッシュ（ブロックチェーン上の証拠）
}

// 発行枚数の検証。問題があればメッセージを、なければ null を返す。
// BigInt('1.5') や BigInt('1e6') は例外を投げるので、渡す前に「正の整数の文字列」であることを確かめる。
// 上限: コントラクトは supply × 10^decimals を uint256 で計算するため、それが 2^256（約 1.16×10^77）未満であること。
// ここでは切りのよい 10^77 で止める。
function supplyError(supply: string, decimals: string): string | null {
  if (!/^[0-9]+$/.test(supply)) return '発行枚数は、小数点や記号のない整数で入力してください。';
  if (BigInt(supply) === BigInt(0)) return '発行枚数は 1 以上にしてください。';
  if (BigInt(supply) * BigInt('1' + '0'.repeat(Number(decimals))) >= BigInt('1' + '0'.repeat(77))) {
    return '発行枚数が大きすぎます。';
  }
  return null;
}

// ════════════════════════════════════════════════════════════
// TokenFactory — ERC-20 トークンをデプロイするフォームコンポーネント
//
// 処理の流れ:
//   ① フォーム入力 → deploy() 呼び出し
//   ② useWriteContract → MetaMask ポップアップ（ユーザーが署名）
//   ③ 署名済みTXが Hardhat に送信される
//   ④ Hardhat がマイニングして TokenFactory.createToken() を実行
//   ⑤ useWaitForTransactionReceipt が isSuccess=true を検知
//   ⑥ 「デプロイ成功！」カードがアニメーションで表示される
// ════════════════════════════════════════════════════════════
export default function TokenFactory() {

  // 接続中ウォレットの情報（isConnected が false なら MetaMask 未接続）
  const { isConnected } = useAccount();

  // フォームの入力値をまとめて管理する state
  const [form, setForm] = useState({
    name:     '',         // トークン名
    symbol:   '',         // シンボル（自動で大文字化）
    supply:   '1000000', // 発行枚数（デフォルト 100 万）
    decimals: '18',      // 小数桁数（ETH 標準は 18）
  });

  // デプロイ完了したトークンの履歴（画面下部に並べて表示）
  const [history, setHistory] = useState<DeployedToken[]>([]);

  // コピーしたTXハッシュを 2 秒間「コピー済み」と表示するための state
  const [copiedHash, setCopiedHash] = useState('');

  // 同じTXを二重に履歴追加しないためのガード（isSuccess は複数回発火することがある）
  const [savedTx, setSavedTx] = useState('');

  // ── wagmi フック ───────────────────────────────────────────────────────────
  // writeContract  : コントラクト関数を呼び出す。呼ぶと MetaMask が開く。
  // txHash         : 承認されたTXのハッシュ（確定前から取得できる）
  // isPending      : MetaMask 承認待ち中 = true
  // error          : 承認拒否・ガス不足など
  // reset          : フックの状態をリセット（次のデプロイに備える）
  const { writeContract, data: txHash, isPending, error, reset } = useWriteContract();

  // txHash をもとに「ブロックに含まれたか」をポーリングで確認する
  // isConfirming : マイニング待ち中 = true
  // isSuccess    : ブロックに含まれ確定した = true
  const { isLoading: isConfirming, isSuccess } = useWaitForTransactionReceipt({ hash: txHash });

  // ── デプロイ成功時の副作用（レンダー中に直接記述） ───────────────────────
  // isSuccess が true になったタイミングで履歴に追加する。
  // savedTx でガードして重複追加を防ぐ（isSuccess は複数回 true になりうる）。
  if (isSuccess && txHash && txHash !== savedTx) {
    setSavedTx(txHash);
    setHistory(prev => [{
      name:     form.name,
      symbol:   form.symbol,
      supply:   form.supply,
      decimals: form.decimals,
      txHash,
    }, ...prev]);
    // 次のデプロイに備えてトークン名とシンボルだけクリア
    setForm(f => ({ ...f, name: '', symbol: '' }));
  }

  const invalidSupply = supplyError(form.supply, form.decimals);

  // ── デプロイ実行 ──────────────────────────────────────────────────────────
  const deploy = () => {
    if (!form.name || !form.symbol || invalidSupply) return; // 入力バリデーション
    reset();       // 前回の状態をリセット（エラー表示を消す）
    setSavedTx(''); // 重複ガードもリセット

    // コントラクトへの書き込みを指示する
    // wagmi がデータをエンコードして MetaMask に渡す
    writeContract({
      address:      FACTORY_ADDRESS,   // TokenFactory のアドレス
      abi:          FACTORY_ABI,       // 関数定義（引数の型情報）
      functionName: 'createToken',     // 呼び出す関数名
      args: [
        form.name,                     // string
        form.symbol,                   // string
        BigInt(form.supply),           // uint256 → JS の number は精度不足なので BigInt に変換
        Number(form.decimals),         // uint8
      ],
    });
  };

  // ── TX ハッシュをクリップボードにコピー ──────────────────────────────────
  const copy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(text);
    setTimeout(() => setCopiedHash(''), 2000); // 2 秒後に「コピー済み」を消す
  };

  // MetaMask 承認待ち OR ブロック確認待ち = ローディング中
  const isLoading = isPending || isConfirming;

  // ── JSX ──────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-6">

      {/* ─── ヘッダー ──────────────────────────────────────────────────── */}
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-eth-blue/15 flex items-center justify-center shrink-0">
          <Coins className="w-5 h-5 text-eth-blue" />
        </div>
        <div>
          <h2 className="text-lg font-bold text-white">ERC-20 トークン発行</h2>
          <p className="text-sm text-slate-400 mt-0.5">
            自分だけのコインをブロックチェーン上に作成・デプロイしよう
          </p>
        </div>
      </div>

      {/* ─── 未接続警告（MetaMask が繋がっていない間だけ表示）─────────── */}
      {!isConnected && (
        <div className="flex items-start gap-2 rounded-xl border border-yellow-500/30 bg-yellow-500/5 p-3.5 text-sm text-yellow-300">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            MetaMaskをHardhatローカルネット（Chain ID: 31337）に接続してください。<br />
            右上の「Connect Wallet」ボタンから接続できます。
          </span>
        </div>
      )}

      {/* ─── デプロイフォーム ────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">

          {/* トークン名: ERC-20 の name() 関数が返す文字列になる */}
          <label className="block">
            <span className="text-sm text-slate-400 mb-1.5 block">トークン名</span>
            <input
              type="text"
              value={form.name}
              onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
              placeholder="例: My Awesome Coin"
              className="w-full bg-chain-bg border border-chain-border rounded-lg px-3 py-2.5 text-white placeholder-slate-600 focus:border-eth-blue focus:outline-none transition-colors"
            />
          </label>

          {/* シンボル: "ETH" や "USDC" のような略称。大文字に自動変換 */}
          <label className="block">
            <span className="text-sm text-slate-400 mb-1.5 block">シンボル</span>
            <input
              type="text"
              value={form.symbol}
              onChange={e => setForm(f => ({ ...f, symbol: e.target.value.toUpperCase().slice(0, 10) }))}
              placeholder="例: MAC"
              maxLength={10}
              className="w-full bg-chain-bg border border-chain-border rounded-lg px-3 py-2.5 text-white placeholder-slate-600 focus:border-eth-blue focus:outline-none transition-colors"
            />
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">

          {/* 発行枚数: コントラクトに uint256 で渡す（BigInt に変換される） */}
          <label className="block">
            <span className="text-sm text-slate-400 mb-1.5 block">発行枚数</span>
            <input
              // type="number" だと 1e6 や 1.5 も入り、不正な入力は空文字に見えるため、テキストで受けて検証する
              type="text"
              inputMode="numeric"
              value={form.supply}
              onChange={e => setForm(f => ({ ...f, supply: e.target.value.trim() }))}
              aria-invalid={invalidSupply !== null}
              className="w-full bg-chain-bg border border-chain-border rounded-lg px-3 py-2.5 text-white placeholder-slate-600 focus:border-eth-blue focus:outline-none transition-colors"
            />
            {invalidSupply && <span role="alert" className="text-red-400 text-xs mt-1 block">{invalidSupply}</span>}
          </label>

          {/* Decimals: 内部の最小単位。ETH は 18 = 1ETH を 10^18 に分割できる */}
          <label className="block">
            <span className="text-sm text-slate-400 mb-1.5 block">小数桁数 (Decimals)</span>
            <select
              value={form.decimals}
              onChange={e => setForm(f => ({ ...f, decimals: e.target.value }))}
              className="w-full bg-chain-bg border border-chain-border rounded-lg px-3 py-2.5 text-white focus:border-eth-blue focus:outline-none transition-colors"
            >
              <option value="18">18（ETH標準）</option>
              <option value="6">6（USDC/USDT標準）</option>
              <option value="8">8（BTC標準）</option>
              <option value="0">0（整数のみ）</option>
            </select>
          </label>
        </div>

        {/* ─── デプロイボタン ────────────────────────────────────────────
            状態によってボタンのラベルが変化する:
            初期 → MetaMask承認待ち → ブロック確認中 → 完了（ボタンリセット）  */}
        <button
          onClick={deploy}
          disabled={!isConnected || isLoading || !form.name || !form.symbol || invalidSupply !== null}
          className="w-full py-3 rounded-xl bg-eth-blue hover:bg-eth-blue/80 disabled:opacity-40 disabled:cursor-not-allowed text-white font-semibold transition-all flex items-center justify-center gap-2"
        >
          {isPending ? (
            <><Loader2 className="w-4 h-4 animate-spin" />MetaMask承認待ち…</>
          ) : isConfirming ? (
            <><Loader2 className="w-4 h-4 animate-spin" />ブロック確認中…</>
          ) : (
            <>🚀 トークンをデプロイ</>
          )}
        </button>

        {/* エラー表示（MetaMask で拒否・ガス不足など）*/}
        {error && (
          <p className="text-red-400 text-sm bg-red-400/5 border border-red-400/20 rounded-lg p-3">
            {error.message.split('\n')[0]}
          </p>
        )}
      </div>

      {/* ─── デプロイ成功履歴（アニメーション付きで上に積み上がる）────── */}
      <AnimatePresence>
        {history.map((token) => (
          <motion.div
            key={token.txHash}
            // 下からフェードインで登場するアニメーション
            initial={{ opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1,    y: 0  }}
            className="rounded-xl border border-success-green/30 bg-success-green/5 p-4"
          >
            <div className="flex items-center gap-2 mb-3">
              <CheckCircle className="w-4 h-4 text-success-green" />
              <span className="text-success-green font-semibold text-sm">デプロイ成功！</span>
            </div>
            <div className="grid grid-cols-3 gap-3 text-sm mb-3">
              <div>
                <div className="text-slate-500 text-xs">名前</div>
                <div className="text-white font-medium">{token.name}</div>
              </div>
              <div>
                <div className="text-slate-500 text-xs">シンボル</div>
                <div className="text-white font-bold text-lg">{token.symbol}</div>
              </div>
              <div>
                <div className="text-slate-500 text-xs">発行枚数</div>
                <div className="text-white font-medium">{BigInt(token.supply).toLocaleString()}</div>
              </div>
            </div>

            {/* TX ハッシュ: ブロックチェーン上の取引証明。コピーして Explorer で確認できる */}
            <div className="flex items-center gap-2 bg-chain-bg rounded-lg px-3 py-2">
              <span className="text-slate-500 text-xs whitespace-nowrap">TX Hash:</span>
              <span className="hash text-slate-300 text-xs flex-1 truncate">{token.txHash}</span>
              <button
                onClick={() => copy(token.txHash)}
                className="text-slate-400 hover:text-white transition-colors shrink-0"
              >
                <Copy className="w-3.5 h-3.5" />
              </button>
              {copiedHash === token.txHash && (
                <span className="text-success-green text-xs">コピー済み</span>
              )}
            </div>
          </motion.div>
        ))}
      </AnimatePresence>

      {/* ─── 学習解説パネル ──────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 ERC-20 とは？</p>
        <p><span className="text-eth-blue">ERC-20</span> はイーサリアム上のトークン標準規格です。</p>
        <p>すべての ERC-20 トークンは <code className="text-accent-cyan">transfer()</code>・<code className="text-accent-cyan">balanceOf()</code>・<code className="text-accent-cyan">approve()</code> などの共通インターフェースを持ちます。</p>
        <p>MetaMaskに接続した状態でデプロイすると、ガス代（ETH）が消費されスマートコントラクトがチェーンに刻まれます。</p>
      </div>
    </div>
  );
}
