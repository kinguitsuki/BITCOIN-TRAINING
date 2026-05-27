'use client';
// ↑ usePathname（現在のURLを取得するフック）はクライアント専用

import Link from 'next/link';
// ↑ Next.js の <Link> = クライアントサイドナビゲーション。
//   通常の <a href="..."> と違い、ページ全体をリロードしない（高速遷移）。

import { usePathname } from 'next/navigation';
// ↑ 現在表示中のURLパス（例: "/ethereum"）を返す。
//   アクティブなリンクをハイライトするために使う。

import { ConnectButton } from '@rainbow-me/rainbowkit';
// ↑ RainbowKit が提供するウォレット接続ボタン。
//   このコンポーネント 1 つで MetaMask 接続・ネットワーク表示・アドレス表示が完結する。

import { Link2 } from 'lucide-react';

// ── ナビゲーションリンクの定義 ───────────────────────────────────────────────
// 配列で定義することで、リンクを追加するときにここだけ変更すれば済む。
const links = [
  { href: '/',         label: 'ホーム'     },
  { href: '/ethereum', label: '⟠ Ethereum' }, // ⟠ = Ethereum の公式シンボル
  { href: '/bitcoin',  label: '₿ Bitcoin'  }, // ₿ = Bitcoin の公式シンボル
];

// ════════════════════════════════════════════════════════════
// NavBar — 全ページ共通のナビゲーションバー
//
// 特徴:
//   - sticky top-0: 上部に固定（スクロールしても常に見える）
//   - z-50: 他の要素より前面に表示（ドロップダウンなどに隠れない）
//   - backdrop-blur-md: 背景をすりガラス状にぼかす
//   - usePathname でアクティブなリンクを青くハイライト
//   - ConnectButton でウォレット接続・アドレス・ネットワークを表示
// ════════════════════════════════════════════════════════════
export default function NavBar() {

  // 現在のURLパスを取得（例: "/" / "/ethereum" / "/bitcoin"）
  const pathname = usePathname();

  return (
    // sticky: スクロールしても上部に固定される
    // backdrop-blur-md: 背景をぼかしてすりガラス効果（半透明のカード色と組み合わせる）
    <nav className="sticky top-0 z-50 border-b border-chain-border bg-chain-card/80 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">

        {/* ─── ロゴ ───────────────────────────────────────────────────────
            select-none: テキストを選択不可にする（ダブルクリック時の選択を防止）  */}
        <div className="flex items-center gap-2 select-none">
          <Link2 className="w-5 h-5 text-accent-cyan" />
          <span className="font-bold text-white tracking-tight">ChainLab</span>
          {/* hidden sm:block: スマホでは非表示、sm(640px)以上で表示 */}
          <span className="text-xs text-slate-500 hidden sm:block">学習プラットフォーム</span>
        </div>

        {/* ─── ナビゲーションリンク ──────────────────────────────────────
            pathname === href のとき「active」スタイル（青背景 + 青テキスト）を適用する。
            それ以外はグレーテキスト + ホバー時に白に変わる。                   */}
        <div className="flex items-center gap-1">
          {links.map(({ href, label }) => {
            // このリンクが現在表示中のページかどうか
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? 'bg-eth-blue/15 text-eth-blue'              // アクティブ: 青くハイライト
                    : 'text-slate-400 hover:text-white hover:bg-white/5' // 非アクティブ: ホバーで明るく
                }`}
              >
                {label}
              </Link>
            );
          })}
        </div>

        {/* ─── ウォレット接続ボタン ──────────────────────────────────────
            RainbowKit の ConnectButton は接続状態に応じて自動で表示が変わる:
            未接続 → 「Connect Wallet」ボタン
            接続済み → アドレスの短縮表示 + ネットワークアイコン
            showBalance={false}  → ETH 残高は表示しない（スペース節約）
            chainStatus="icon"   → ネットワークはアイコンのみ表示
            accountStatus="address" → アカウントはアドレスのみ表示 */}
        <ConnectButton
          showBalance={false}
          chainStatus="icon"
          accountStatus="address"
        />
      </div>
    </nav>
  );
}
