// SPDX-License-Identifier: MIT
// ↑ ソースコードのライセンス宣言。MIT = 誰でも自由に使ってOK

pragma solidity ^0.8.24;
// ↑ Solidity のバージョン指定。0.8.24 以上で動く。
//   Solidity は Ethereum の公式スマートコントラクト言語。

// ── OpenZeppelin（信頼できるライブラリ集）から必要な部品をインポート ──────────
import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
// ↑ ERC-20 の全機能（transfer/balanceOf/approve など）を含む基底クラス

import "@openzeppelin/contracts/access/Ownable.sol";
// ↑ 「オーナー（所有者）だけが呼べる関数」を実現する onlyOwner modifier を提供

import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
// ↑ burn()（トークンを焼却して総供給量を減らす）機能の追加

// ════════════════════════════════════════════════════════════
// LearningToken — ユーザーが自由に名前・シンボル・発行枚数を指定できる ERC-20
//
// 継承ツリー:
//   LearningToken
//   ├── ERC20          → transfer / balanceOf / approve / allowance ...
//   ├── ERC20Burnable  → burn / burnFrom
//   └── Ownable        → owner / transferOwnership / onlyOwner
// ════════════════════════════════════════════════════════════
contract LearningToken is ERC20, ERC20Burnable, Ownable {

    // ERC20 標準の decimals() は 18 固定で返すが、ここでは可変にしたいため独自変数で保持する
    // 例: decimals=18 なら 1 トークン = 1_000_000_000_000_000_000 (10^18) の内部単位
    uint8 private _customDecimals;

    // ブロックチェーンのログ（レシート）に残るイベント。
    // フロントエンドはこれを購読して「ミント完了」を即座に検知できる。
    event TokensMinted(address indexed to, uint256 amount);

    // ──────────────────────────────────────────────────────────
    // コンストラクター: デプロイ時に 1 回だけ実行される初期化処理
    // ──────────────────────────────────────────────────────────
    constructor(
        string memory name_,         // トークンの正式名称 例: "My Awesome Coin"
        string memory symbol_,       // ティッカーシンボル 例: "MAC"
        uint256 initialSupply_,      // 発行枚数（小数点なしの整数で受け取る）
        uint8 decimals_              // 小数桁数（通常 18 ＝ ETH 標準）
    )
        ERC20(name_, symbol_)        // 親クラス ERC20 のコンストラクターを呼ぶ
        Ownable(msg.sender)          // デプロイしたアドレスを自動的にオーナーに設定
    {
        _customDecimals = decimals_;

        // initialSupply_ * 10^decimals_ 分のトークンを deployer に一括発行
        // 例: initialSupply_=1_000_000, decimals_=18 →
        //     実際に mint される内部値 = 1_000_000 * 10^18
        _mint(msg.sender, initialSupply_ * 10 ** decimals_);
    }

    // ──────────────────────────────────────────────────────────
    // decimals() オーバーライド
    // ERC20 の標準実装は "18" を固定で返すが、このトークンは可変なので上書きする
    // ──────────────────────────────────────────────────────────
    function decimals() public view override returns (uint8) {
        return _customDecimals;
    }

    // ──────────────────────────────────────────────────────────
    // mint — オーナーだけが追加でトークンを発行できる関数
    // onlyOwner modifier: オーナー以外が呼ぶと自動的に revert（失敗）する
    // ──────────────────────────────────────────────────────────
    function mint(address to, uint256 amount) external onlyOwner {
        _mint(to, amount);               // OpenZeppelin の内部ミント処理を呼ぶ
        emit TokensMinted(to, amount);   // フロントエンドへのイベント通知
    }

    // burn / burnFrom は ERC20Burnable から継承しているため、ここに書かなくても使える
    // 例: token.burn(1000) → 自分の 1000 トークンを焼却して総供給量を減らす
}
