import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import { Web3Provider } from '@/providers/Web3Provider';
import NavBar from '@/components/NavBar';

const inter = Inter({ subsets: ['latin'] });

export const metadata: Metadata = {
  title: 'ChainLab — ETH & BTC 学習プラットフォーム',
  description: 'イーサリアムとビットコインのブロックチェーンを視覚的・インタラクティブに学ぶ',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja">
      <body className={`${inter.className} bg-chain-bg min-h-screen`}>
        <Web3Provider>
          <NavBar />
          <main className="min-h-[calc(100vh-4rem)]">{children}</main>
        </Web3Provider>
      </body>
    </html>
  );
}
