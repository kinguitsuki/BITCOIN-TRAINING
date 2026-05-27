'use client';
// ↑ Next.js App Router のディレクティブ。
//   「このファイルはブラウザ側で動く」という宣言。
//   useState / useEffect / ウォレット接続などはすべてクライアント専用。

import '@rainbow-me/rainbowkit/styles.css';
// ↑ RainbowKit のデフォルト CSS（ボタン・モーダルのスタイル）。layout.tsx より前に読まれるよう ここでインポート。

import { getDefaultConfig, RainbowKitProvider, darkTheme } from '@rainbow-me/rainbowkit';
// ↑ RainbowKit = MetaMask などのウォレット接続 UI を自動生成するライブラリ
//   ConnectButton を置くだけでウォレット選択モーダルが出る

import { WagmiProvider } from 'wagmi';
// ↑ wagmi = Ethereum ウォレット操作の React フック集
//   useAccount / useWriteContract / useBalance などはここから来る

import { hardhat, sepolia } from 'wagmi/chains';
// ↑ 接続可能なネットワークの定義
//   hardhat  = ローカル開発環境（Chain ID: 31337）
//   sepolia  = Ethereum 公式テストネット（Chain ID: 11155111）

import { QueryClientProvider, QueryClient } from '@tanstack/react-query';
// ↑ TanStack Query = 非同期データのキャッシュ・再取得を管理するライブラリ
//   wagmi の内部が使っているため必須。useReadContract などの結果をキャッシュする。

import type { ReactNode } from 'react';
// ↑ React 名前空間全体ではなく型だけをインポート（React 17+ では JSX に React インポート不要）

// ── wagmi の設定オブジェクト ──────────────────────────────────────────────────
// getDefaultConfig で Wagmi + WalletConnect の設定を一括生成する。
// この config を WagmiProvider に渡すことで、子コンポーネント全体で
// useAccount / useWriteContract などのフックが使えるようになる。
const config = getDefaultConfig({
  appName:   'ChainLab — Blockchain Training',

  // WalletConnect のプロジェクト ID（本番では https://cloud.walletconnect.com で取得）
  // 'chainlab-demo' は開発用のダミー値。モバイルウォレット連携には本物の ID が必要。
  projectId: 'chainlab-demo',

  // このアプリが対応するネットワーク。MetaMask のネットワーク切り替え候補に表示される。
  chains: [hardhat, sepolia],

  // ssr: true → Next.js のサーバーサイドレンダリング中にエラーが出ないよう配慮
  ssr: true,
});

// TanStack Query のクライアント（1 アプリに 1 つ）
const queryClient = new QueryClient();

// ── Web3Provider コンポーネント ───────────────────────────────────────────────
// アプリ全体を 3 層の Provider でラップする。
//
// 層の構造:
//   WagmiProvider        ← ウォレット・コントラクト操作の基盤
//     QueryClientProvider  ← 非同期データのキャッシュ管理
//       RainbowKitProvider ← ConnectButton の UI と状態管理
//         {children}       ← アプリの中身（ページ・コンポーネント）
//
// 各 Provider が React Context を通じて「子孫全体に機能を注入」するため、
// ここで一度ラップするだけで子コンポーネントのどこでもフックが使える。
export function Web3Provider({ children }: { children: ReactNode }) {
  return (
    <WagmiProvider config={config}>
      <QueryClientProvider client={queryClient}>
        <RainbowKitProvider
          theme={darkTheme({
            accentColor:            '#627EEA',  // Ethereum ブルー（ボタン色など）
            accentColorForeground:  'white',    // ボタン上のテキスト色
            borderRadius:           'medium',   // ボタン角丸のサイズ
          })}
        >
          {children}
        </RainbowKitProvider>
      </QueryClientProvider>
    </WagmiProvider>
  );
}
