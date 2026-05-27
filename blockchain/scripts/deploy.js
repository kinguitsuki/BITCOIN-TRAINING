/**
 * deploy.js — コントラクトをローカル Hardhat ネットワークにデプロイするスクリプト
 *
 * 実行方法:
 *   npm run deploy:local   （= hardhat run scripts/deploy.js --network localhost）
 *
 * やること:
 *   1. TokenFactory をデプロイ
 *   2. サンプルの LearningToken をデプロイ
 *   3. 両コントラクトのアドレス + ABI を frontend/src/contracts/deployments.json に保存
 *      → Next.js がこのファイルを読んでコントラクトと通信する
 */

const hre  = require("hardhat");
const fs   = require("fs");
const path = require("path");

async function main() {
  // ── ① デプロイアカウントの確認 ────────────────────────────────────────────
  // Hardhat はデフォルトで 20 アカウント（#0〜#19）を用意する。
  // getSigners() の先頭がデプロイ用の #0 アカウント。
  const [deployer] = await hre.ethers.getSigners();
  const balance    = await hre.ethers.provider.getBalance(deployer.address);

  console.log("─────────────────────────────────────");
  console.log("Deployer :", deployer.address);
  console.log("Balance  :", hre.ethers.formatEther(balance), "ETH");
  console.log("─────────────────────────────────────");

  // ── ② TokenFactory のデプロイ ─────────────────────────────────────────────
  // getContractFactory → コントラクトのコンパイル済みバイトコードを取得
  // .deploy()          → トランザクション送信（チェーンに書き込む）
  // .waitForDeployment → マイニング（確定）を待つ
  const TokenFactory   = await hre.ethers.getContractFactory("TokenFactory");
  const factory        = await TokenFactory.deploy();
  await factory.waitForDeployment();
  const factoryAddress = await factory.getAddress();

  console.log("TokenFactory deployed :", factoryAddress);
  // 1 回目のデプロイは必ず 0x5FbDB2315678afecb367f032d93F642f64180aa3 になる
  // （deployer アドレス + nonce=0 のハッシュで決定論的に決まるため）

  // ── ③ サンプルトークンのデプロイ ───────────────────────────────────────────
  // このサンプルは「コントラクトが実際に動く」ことを確認するためのもの。
  // フロントエンドでの ERC-20 発行は TokenFactory.createToken() 経由で行う。
  const LearningToken  = await hre.ethers.getContractFactory("LearningToken");
  const sample         = await LearningToken.deploy(
    "Bitcoin Training Token", // トークン名
    "BTT",                    // シンボル
    1_000_000,                // 発行枚数（100万枚）
    18                        // decimals（ETH 標準）
  );
  await sample.waitForDeployment();
  const sampleAddress = await sample.getAddress();

  console.log("SampleToken deployed  :", sampleAddress);

  // ── ④ デプロイ情報を JSON に保存 → フロントエンドが読む ────────────────────
  // ABI（Application Binary Interface）= コントラクトの関数定義リスト。
  // フロントエンドはこれがないとコントラクトを呼べない。
  const deploymentData = {
    network:  hre.network.name,
    chainId:  Number(hre.network.config.chainId),
    deployer: deployer.address,
    contracts: {
      TokenFactory: {
        address: factoryAddress,
        abi: JSON.parse(factory.interface.formatJson()) // Solidity → JSON 変換
      },
      LearningToken: {
        address: sampleAddress,
        abi: JSON.parse(sample.interface.formatJson())
      }
    }
  };

  // 保存先: frontend/src/contracts/deployments.json
  const outputDir = path.join(__dirname, "../../frontend/src/contracts");
  fs.mkdirSync(outputDir, { recursive: true });
  fs.writeFileSync(
    path.join(outputDir, "deployments.json"),
    JSON.stringify(deploymentData, null, 2)
  );

  console.log("\n✅ Deployment info saved to frontend/src/contracts/deployments.json");
  console.log("   Next step: cd ../frontend && npm run dev");
}

// エラー時はプロセスを異常終了させてターミナルに赤字で表示する
main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
