// ── Next.js App Router のルートレイアウト ────────────────────────────────────
// このファイルは「全ページ共通の外枠」を定義する。
// すべてのページ（/ /ethereum /bitcoin）はここでラップされた状態で描画される。
// 'use client' は不要: サーバーコンポーネントとして動作し、メタデータのエクスポートができる。

import type { Metadata } from 'next';
// ↑ type only インポート: 型情報だけ使う。バンドルサイズに影響しない。

import { Inter } from 'next/font/google';
// ↑ next/font: Google Fonts をビルド時にダウンロードしてセルフホスティングする。
//   外部CDNへのリクエストが不要になりパフォーマンスが向上する。

import './globals.css';
// ↑ Tailwind CSS のベーススタイル + カスタムカラー変数（--color-eth-blue など）を読み込む。
//   このインポートで全ページに共通スタイルが適用される。

import { Web3Provider } from '@/providers/Web3Provider';
// ↑ WagmiProvider + QueryClientProvider + RainbowKitProvider の 3 層ラッパー。
//   ここでラップすることで全子コンポーネントで useAccount / useBalance などが使える。

import NavBar from '@/components/NavBar';
// ↑ 全ページ共通のナビゲーションバー（sticky top-0）

// ── Inter フォントの設定 ─────────────────────────────────────────────────────
// subsets: ['latin'] で日本語グリフを含まない軽量版を取得する。
// 日本語テキストはブラウザのフォールバックフォントで表示される。
const inter = Inter({ subsets: ['latin'] });

// ── SEO・ブラウザタブ用メタデータ ────────────────────────────────────────────
// Next.js の Metadata API: <head> に <title> と <meta description> を自動挿入する。
// サーバーコンポーネントでのみエクスポート可能（'use client' があると使えない）。
export const metadata: Metadata = {
  title:       'ChainLab — ETH & BTC 学習プラットフォーム',
  description: 'イーサリアムとビットコインのブロックチェーンを視覚的・インタラクティブに学ぶ',
};

// ── RootLayout ───────────────────────────────────────────────────────────────
// App Router の必須コンポーネント。children に各ページのコンテンツが入る。
//
// レンダリング構造:
//   <html>
//     <body>
//       <Web3Provider>    ← ウォレット接続機能を全体に注入
//         <NavBar />      ← 常に表示されるナビゲーションバー
//         <main>          ← ページごとのコンテンツが差し替わる
//           {children}
//         </main>
//       </Web3Provider>
//     </body>
//   </html>
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    // lang="ja": スクリーンリーダーや検索エンジンへの言語ヒント
    <html lang="ja">
      {/* inter.className: Inter フォントの CSS クラスを適用する
          bg-chain-bg: globals.css で定義した暗い背景色（#0d1117 相当）
          min-h-screen: 最低でも画面の高さ全体を埋める（短いページでも余白が出ない）*/}
      <body className={`${inter.className} bg-chain-bg min-h-screen`}>

        {/* Web3Provider が全子孫コンポーネントにウォレット機能を提供する */}
        <Web3Provider>
          <NavBar />
          {/* calc(100vh - 4rem): NavBar（h-16 = 4rem）の高さを引いた残り全体 */}
          <main className="min-h-[calc(100vh-4rem)]">{children}</main>
        </Web3Provider>

      </body>
    </html>
  );
}
