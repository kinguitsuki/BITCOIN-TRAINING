'use client';
// ↑ useState / useEffect / wagmi フックを使うためブラウザ側で動かす必要がある

import { useEffect, useState } from 'react';
import { useAccount, useBalance } from 'wagmi';
// ↑ wagmi フック
//   useAccount  → 現在接続中のウォレットアドレスと接続状態を取得
//   useBalance  → 指定アドレスの ETH 残高をポーリングして取得

import { motion } from 'framer-motion';
import { Users, Wallet } from 'lucide-react';

// ── 型定義 ────────────────────────────────────────────────────────────────────
// FastAPI /api/accounts エンドポイントが返すアカウント 1 件分の形
interface HardhatAccount {
  address: string; // 0x… の 42 文字アドレス
  balance: number; // ETH 単位の残高（Hardhat テストアカウントは全員 10,000 ETH）
}

// ════════════════════════════════════════════════════════════
// AccountBalances — 接続ウォレット残高 & Hardhat テストアカウント一覧を表示する
//
// データソース:
//   ① 接続中ウォレット → wagmi useBalance が MetaMask / Hardhat からリアルタイム取得
//   ② Hardhat アカウント一覧 → FastAPI /api/accounts を fetch
//      バックエンド未起動時: catch で固定のモックデータを表示してクラッシュを防ぐ
// ════════════════════════════════════════════════════════════
export default function AccountBalances() {

  // 接続中ウォレットのアドレスと接続状態
  const { address, isConnected } = useAccount();

  // 接続中アドレスの ETH 残高（未接続なら address=undefined → balance=undefined）
  // balance.formatted は「1.2345」のような小数文字列、balance.symbol は「ETH」
  const { data: balance } = useBalance({ address });

  // FastAPI から取得した（またはモックの）Hardhat テストアカウント一覧
  const [hardhatAccounts, setHardhatAccounts] = useState<HardhatAccount[]>([]);

  // ── Hardhat アカウント取得 ────────────────────────────────────────────────
  // コンポーネントマウント時に 1 回だけ実行（依存配列が空 = [] のため）
  useEffect(() => {
    fetch('http://localhost:8000/api/accounts')
      .then(r => r.json())
      .then(d => setHardhatAccounts(d.accounts ?? []))
      .catch(() => {
        // FastAPI バックエンドが起動していない場合は fetch が失敗する。
        // エラーを握りつぶしてモックデータを表示することで UI がクラッシュしない。
        // これらは Hardhat のデフォルトアカウント（秘密鍵公開済みの開発専用アドレス）
        setHardhatAccounts([
          { address: '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266', balance: 10000 },
          { address: '0x70997970C51812dc3A010C7d01b50e0d17dc79C8', balance: 10000 },
          { address: '0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC', balance: 10000 },
          { address: '0x90F79bf6EB2c4f870365E785982E1f101E93b906', balance: 10000 },
          { address: '0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65', balance: 10000 },
        ]);
      });
  }, []); // [] = マウント時 1 回のみ。アドレス変更後も再取得しない（一覧は固定のため）

  // アドレスの先頭6文字 + "…" + 末尾4文字 に短縮する（カード幅に収めるため）
  function shortAddr(addr: string) {
    return addr.slice(0, 6) + '…' + addr.slice(-4);
  }

  // ── JSX ──────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-5">

      {/* ─── ヘッダー ──────────────────────────────────────────────────── */}
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-eth-blue/15 flex items-center justify-center shrink-0">
          <Users className="w-5 h-5 text-eth-blue" />
        </div>
        <div>
          <h2 className="text-lg font-bold text-white">アカウント & 残高</h2>
          <p className="text-sm text-slate-400 mt-0.5">
            接続中ウォレット & Hardhat テストアカウント
          </p>
        </div>
      </div>

      {/* ─── 接続中ウォレットカード ─────────────────────────────────────
          isConnected = true のときだけ表示する。
          motion.div でフェードイン + わずかなスケールアップのアニメーション。  */}
      {isConnected && address ? (
        <motion.div
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          className="rounded-xl border border-eth-blue/30 bg-eth-blue/5 p-4"
        >
          <div className="flex items-center gap-2 mb-3">
            <Wallet className="w-4 h-4 text-eth-blue" />
            <span className="text-sm font-medium text-eth-blue">接続中ウォレット</span>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <div className="text-slate-400 text-xs mb-0.5">アドレス</div>
              {/* hash クラス = globals.css で定義したモノスペースフォント */}
              <div className="hash text-white">{address}</div>
            </div>
            <div>
              <div className="text-slate-400 text-xs mb-0.5">残高</div>
              {/* parseFloat で余分な末尾ゼロを取り除き、toFixed(4) で小数4桁に丸める */}
              <div className="text-white font-bold text-lg">
                {balance ? `${parseFloat(balance.formatted).toFixed(4)} ${balance.symbol}` : '…'}
              </div>
            </div>
          </div>
        </motion.div>
      ) : (
        // MetaMask 未接続のときは案内テキストだけ表示
        <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400">
          MetaMaskに接続すると残高が表示されます
        </div>
      )}

      {/* ─── Hardhat テストアカウント一覧 ──────────────────────────────
          staggered アニメーション: delay: i * 0.05 で各行が順番に滑り込む  */}
      <div>
        <h3 className="text-sm font-medium text-slate-300 mb-3">Hardhat テストアカウント（各 10,000 ETH）</h3>
        <div className="space-y-2">
          {hardhatAccounts.map((acc, i) => (
            <motion.div
              key={acc.address}
              initial={{ opacity: 0, x: -10 }}  // 左から滑り込む
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.05 }}  // 0.05秒ずつずらして順番に表示
              className="flex items-center justify-between rounded-xl border border-chain-border bg-chain-card px-4 py-3"
            >
              <div className="flex items-center gap-3">
                {/* アカウント番号バッジ（#0〜#4） */}
                <div className="w-7 h-7 rounded-full bg-eth-blue/10 flex items-center justify-center text-xs text-eth-blue font-mono">
                  #{i}
                </div>
                {/* shortAddr: 42文字は長すぎるので先頭6・末尾4文字に短縮して表示 */}
                <span className="hash text-slate-300 text-sm">{shortAddr(acc.address)}</span>
              </div>
              {/* toLocaleString: "10,000" のようにカンマ区切りで表示 */}
              <span className="text-white font-medium text-sm font-mono">
                {acc.balance.toLocaleString()} ETH
              </span>
            </motion.div>
          ))}
        </div>
      </div>

      {/* ─── 学習解説パネル ──────────────────────────────────────────────── */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 Hardhat のテストアカウントとは？</p>
        <p><span className="text-eth-blue">Hardhat</span> はローカル Ethereum ノードを起動し、デフォルトで 20 個のアカウントを生成します。</p>
        <p>各アカウントには <span className="text-accent-cyan">10,000 ETH</span>（偽物）が事前に入っており、ガス代を気にせずトランザクションをテストできます。</p>
        <p>秘密鍵も公開されているため、MetaMask にインポートして直接使えます。</p>
      </div>
    </div>
  );
}
