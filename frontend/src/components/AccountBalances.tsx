'use client';

import { useEffect, useState } from 'react';
import { useAccount, useBalance } from 'wagmi';
import { motion } from 'framer-motion';
import { Users, Wallet } from 'lucide-react';

interface HardhatAccount {
  address: string;
  balance: number;
}

export default function AccountBalances() {
  const { address, isConnected } = useAccount();
  const { data: balance } = useBalance({ address });
  const [hardhatAccounts, setHardhatAccounts] = useState<HardhatAccount[]>([]);

  useEffect(() => {
    fetch('http://localhost:8000/api/accounts')
      .then(r => r.json())
      .then(d => setHardhatAccounts(d.accounts ?? []))
      .catch(() => {
        // バックエンド未起動時はモックデータ表示
        setHardhatAccounts([
          { address: '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266', balance: 10000 },
          { address: '0x70997970C51812dc3A010C7d01b50e0d17dc79C8', balance: 10000 },
          { address: '0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC', balance: 10000 },
          { address: '0x90F79bf6EB2c4f870365E785982E1f101E93b906', balance: 10000 },
          { address: '0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65', balance: 10000 },
        ]);
      });
  }, []);

  function shortAddr(addr: string) {
    return addr.slice(0, 6) + '…' + addr.slice(-4);
  }

  return (
    <div className="space-y-5">
      {/* ヘッダー */}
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

      {/* 接続中ウォレット */}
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
              <div className="hash text-white">{address}</div>
            </div>
            <div>
              <div className="text-slate-400 text-xs mb-0.5">残高</div>
              <div className="text-white font-bold text-lg">
                {balance ? `${parseFloat(balance.formatted).toFixed(4)} ${balance.symbol}` : '…'}
              </div>
            </div>
          </div>
        </motion.div>
      ) : (
        <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400">
          MetaMaskに接続すると残高が表示されます
        </div>
      )}

      {/* Hardhat テストアカウント */}
      <div>
        <h3 className="text-sm font-medium text-slate-300 mb-3">Hardhat テストアカウント（各 10,000 ETH）</h3>
        <div className="space-y-2">
          {hardhatAccounts.map((acc, i) => (
            <motion.div
              key={acc.address}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.05 }}
              className="flex items-center justify-between rounded-xl border border-chain-border bg-chain-card px-4 py-3"
            >
              <div className="flex items-center gap-3">
                <div className="w-7 h-7 rounded-full bg-eth-blue/10 flex items-center justify-center text-xs text-eth-blue font-mono">
                  #{i}
                </div>
                <span className="hash text-slate-300 text-sm">{shortAddr(acc.address)}</span>
              </div>
              <span className="text-white font-medium text-sm font-mono">
                {acc.balance.toLocaleString()} ETH
              </span>
            </motion.div>
          ))}
        </div>
      </div>

      {/* 解説 */}
      <div className="rounded-xl border border-chain-border bg-chain-card p-4 text-sm text-slate-400 space-y-1">
        <p className="text-white font-medium mb-2">💡 Hardhat のテストアカウントとは？</p>
        <p><span className="text-eth-blue">Hardhat</span> はローカル Ethereum ノードを起動し、デフォルトで 20 個のアカウントを生成します。</p>
        <p>各アカウントには <span className="text-accent-cyan">10,000 ETH</span>（偽物）が事前に入っており、ガス代を気にせずトランザクションをテストできます。</p>
        <p>秘密鍵も公開されているため、MetaMask にインポートして直接使えます。</p>
      </div>
    </div>
  );
}
