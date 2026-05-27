'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ConnectButton } from '@rainbow-me/rainbowkit';
import { Link2 } from 'lucide-react';

const links = [
  { href: '/',          label: 'ホーム'    },
  { href: '/ethereum',  label: '⟠ Ethereum' },
  { href: '/bitcoin',   label: '₿ Bitcoin'  },
];

export default function NavBar() {
  const pathname = usePathname();

  return (
    <nav className="sticky top-0 z-50 border-b border-chain-border bg-chain-card/80 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
        {/* Logo */}
        <div className="flex items-center gap-2 select-none">
          <Link2 className="w-5 h-5 text-accent-cyan" />
          <span className="font-bold text-white tracking-tight">ChainLab</span>
          <span className="text-xs text-slate-500 hidden sm:block">学習プラットフォーム</span>
        </div>

        {/* Nav links */}
        <div className="flex items-center gap-1">
          {links.map(({ href, label }) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? 'bg-eth-blue/15 text-eth-blue'
                    : 'text-slate-400 hover:text-white hover:bg-white/5'
                }`}
              >
                {label}
              </Link>
            );
          })}
        </div>

        {/* Wallet connect */}
        <ConnectButton
          showBalance={false}
          chainStatus="icon"
          accountStatus="address"
        />
      </div>
    </nav>
  );
}
