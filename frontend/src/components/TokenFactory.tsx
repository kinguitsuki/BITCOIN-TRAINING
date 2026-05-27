'use client';

import { useState } from 'react';
import { useWriteContract, useWaitForTransactionReceipt, useAccount } from 'wagmi';
import { motion, AnimatePresence } from 'framer-motion';
import { Coins, CheckCircle, Copy, Loader2, AlertCircle } from 'lucide-react';
import { FACTORY_ADDRESS, FACTORY_ABI } from '@/config/contracts';

interface DeployedToken {
  name: string;
  symbol: string;
  supply: string;
  decimals: string;
  txHash: string;
}

export default function TokenFactory() {
  const { isConnected } = useAccount();
  const [form, setForm] = useState({
    name: '',
    symbol: '',
    supply: '1000000',
    decimals: '18',
  });
  const [history, setHistory] = useState<DeployedToken[]>([]);
  const [copiedHash, setCopiedHash] = useState('');
  const [savedTx, setSavedTx] = useState('');

  const { writeContract, data: txHash, isPending, error, reset } = useWriteContract();
  const { isLoading: isConfirming, isSuccess } = useWaitForTransactionReceipt({ hash: txHash });

  // デプロイ成功時に履歴へ追加（1回だけ）
  if (isSuccess && txHash && txHash !== savedTx) {
    setSavedTx(txHash);
    setHistory(prev => [{
      name: form.name,
      symbol: form.symbol,
      supply: form.supply,
      decimals: form.decimals,
      txHash,
    }, ...prev]);
    setForm(f => ({ ...f, name: '', symbol: '' }));
  }

  const deploy = () => {
    if (!form.name || !form.symbol || !form.supply) return;
    reset();
    setSavedTx('');
    writeContract({
      address: FACTORY_ADDRESS,
      abi: FACTORY_ABI,
      functionName: 'createToken',
      args: [form.name, form.symbol, BigInt(form.supply), Number(form.decimals)],
    });
  };

  const copy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(text);
    setTimeout(() => setCopiedHash(''), 2000);
  };

  const isLoading = isPending || isConfirming;

  return (
    <div className="space-y-6">
      {/* ヘッダー */}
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

      {/* 未接続警告 */}
      {!isConnected && (
        <div className="flex items-start gap-2 rounded-xl border border-yellow-500/30 bg-yellow-500/5 p-3.5 text-sm text-yellow-300">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            MetaMaskをHardhatローカルネット（Chain ID: 31337）に接続してください。<br />
            右上の「Connect Wallet」ボタンから接続できます。
          </span>
        </div>
      )}

      {/* フォーム */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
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
          <label className="block">
            <span className="text-sm text-slate-400 mb-1.5 block">発行枚数</span>
            <input
              type="number"
              value={form.supply}
              onChange={e => setForm(f => ({ ...f, supply: e.target.value }))}
              min="1"
              className="w-full bg-chain-bg border border-chain-border rounded-lg px-3 py-2.5 text-white placeholder-slate-600 focus:border-eth-blue focus:outline-none transition-colors"
            />
          </label>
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

        <button
          onClick={deploy}
          disabled={!isConnected || isLoading || !form.name || !form.symbol}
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

        {error && (
          <p className="text-red-400 text-sm bg-red-400/5 border border-red-400/20 rounded-lg p-3">
            {error.message.split('\n')[0]}
          </p>
        )}
      </div>

      {/* デプロイ履歴 */}
      <AnimatePresence>
        {history.map((token) => (
          <motion.div
            key={token.txHash}
            initial={{ opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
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
                <div className="text-white font-medium">{Number(token.supply).toLocaleString()}</div>
              </div>
            </div>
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

      {/* ERC-20解説 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 ERC-20 とは？</p>
        <p><span className="text-eth-blue">ERC-20</span> はイーサリアム上のトークン標準規格です。</p>
        <p>すべての ERC-20 トークンは <code className="text-accent-cyan">transfer()</code>・<code className="text-accent-cyan">balanceOf()</code>・<code className="text-accent-cyan">approve()</code> などの共通インターフェースを持ちます。</p>
        <p>MetaMaskに接続した状態でデプロイすると、ガス代（ETH）が消費されスマートコントラクトがチェーンに刻まれます。</p>
      </div>
    </div>
  );
}
