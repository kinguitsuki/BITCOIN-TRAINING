// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./LearningToken.sol";
// ↑ 同じディレクトリの LearningToken を読み込む。
//   このファクトリーが LearningToken を「製造」するため必要。

// ════════════════════════════════════════════════════════════
// TokenFactory — 「ERC-20 トークンを量産するコントラクト」
//
// 役割:
//   フロントエンドからパラメーターを受け取り、
//   新しい LearningToken コントラクトをオンチェーン上に作成する。
//   作成履歴はすべてこのコントラクト内に保存される。
//
// デプロイアドレス（Hardhat 1 回目）:
//   0x5FbDB2315678afecb367f032d93F642f64180aa3
//   ※ アドレスは deployer と nonce で決定論的に決まる
// ════════════════════════════════════════════════════════════
contract TokenFactory {

    // ──────────────────────────────────────────────────────────
    // データ構造
    // ──────────────────────────────────────────────────────────

    // 作成されたトークンの情報をひとまとめにする構造体
    struct TokenInfo {
        address tokenAddress; // デプロイされた ERC-20 コントラクトのアドレス
        string  name;         // トークン名
        string  symbol;       // シンボル
        uint256 totalSupply;  // 総発行量（内部単位。decimals 込み）
        address creator;      // 作成者のウォレットアドレス
        uint256 createdAt;    // 作成時のブロックタイムスタンプ（Unix 秒）
    }

    // これまでに作成された全トークンのリスト（配列）
    // public にすると tokens(index) で外部から読み取れる getter が自動生成される
    TokenInfo[] public tokens;

    // 作成者アドレス → そのアドレスが作ったトークンアドレス一覧
    // mapping(キー型 => 値型) はほぼ無限に書き込める連想配列
    mapping(address => address[]) public creatorTokens;

    // ──────────────────────────────────────────────────────────
    // イベント: トランザクションのレシートに記録されるログ
    // フロントエンドの useWaitForTransactionReceipt がこれを検知して「成功！」を表示する
    // indexed がついた引数はフィルタリング（例: creator で絞り込み）が可能になる
    // ──────────────────────────────────────────────────────────
    event TokenCreated(
        address indexed tokenAddress, // 新しく作られたコントラクトのアドレス
        string          name,
        string          symbol,
        uint256         totalSupply,
        address indexed creator       // 誰が作ったか
    );

    // ──────────────────────────────────────────────────────────
    // createToken — メイン機能: 新しい ERC-20 トークンを作成する
    //
    // 流れ:
    //   1. new LearningToken(...) でコントラクトをオンチェーンにデプロイ
    //   2. transferOwnership で所有権をユーザー（msg.sender）に渡す
    //   3. 作成情報を tokens 配列と creatorTokens マッピングに保存
    //   4. TokenCreated イベントを発火（ログに刻む）
    //   5. 新しいコントラクトのアドレスを返す
    // ──────────────────────────────────────────────────────────
    function createToken(
        string memory name,
        string memory symbol,
        uint256 initialSupply,
        uint8   decimals_
    ) external returns (address) {

        // ① コントラクト内から別のコントラクトをデプロイ
        //    デプロイ直後はこの TokenFactory がオーナーになる
        LearningToken token = new LearningToken(name, symbol, initialSupply, decimals_);

        // ② 所有権をトランザクション送信者（= ブラウザのユーザー）へ移転
        //    これにより、ユーザーだけが mint() を呼べるようになる
        token.transferOwnership(msg.sender);

        // 発行分は、コンストラクターの msg.sender = この Factory に入っている。
        // 作成者に渡さないと、Factory に残ったまま誰も動かせなくなる(修正前の不具合)。
        require(token.transfer(msg.sender, token.balanceOf(address(this))), "initial supply transfer failed");

        // ③ 作成履歴を永続保存（このデータはブロックチェーンに永久に残る）
        tokens.push(TokenInfo({
            tokenAddress: address(token),
            name:         name,
            symbol:       symbol,
            totalSupply:  initialSupply * 10 ** decimals_, // 内部単位に変換して保存
            creator:      msg.sender,
            createdAt:    block.timestamp                   // 現在のブロック時刻
        }));
        creatorTokens[msg.sender].push(address(token));

        // ④ イベント発火（= ブロックのログに刻む。変更不可）
        emit TokenCreated(address(token), name, symbol, initialSupply * 10 ** decimals_, msg.sender);

        // ⑤ 作成したコントラクトのアドレスを呼び出し元に返す
        return address(token);
    }

    // ──────────────────────────────────────────────────────────
    // 読み取り専用の補助関数（ガス代なし）
    // ──────────────────────────────────────────────────────────

    // 作成されたトークンの総数を返す
    function getTokenCount() external view returns (uint256) {
        return tokens.length;
    }

    // 全トークン情報を配列でまとめて返す
    // フロントエンドの「作成済みトークン一覧」UIがここを呼ぶ
    function getAllTokens() external view returns (TokenInfo[] memory) {
        return tokens;
    }
}
