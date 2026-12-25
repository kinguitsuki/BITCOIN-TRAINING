// geth の開発チェーン(docker/ethereum)に TokenFactory をデプロイし、発行分の行き先を確かめる。
// 使い方: node scripts/verify_factory_on_geth.js   (blockchain/ で `npx hardhat compile` 済みであること)
const { ethers } = require("../blockchain/node_modules/ethers");
const fs = require("fs");
const path = require("path");

const art = (n) => JSON.parse(fs.readFileSync(path.join(__dirname, `../blockchain/artifacts/contracts/${n}.sol/${n}.json`)));

(async () => {
  const provider = new ethers.JsonRpcProvider(process.env.RPC_URL || "http://127.0.0.1:8545");
  const signer = await provider.getSigner(0);          // geth --dev が用意する資金入りアカウント(アンロック済み)
  const F = art("TokenFactory");
  const factory = await new ethers.ContractFactory(F.abi, F.bytecode, signer).deploy({ gasLimit: 16_000_000 });
  await factory.waitForDeployment();
  await (await factory.createToken("Fac Coin", "FAC", 500, 18, { gasLimit: 12_000_000 })).wait();
  const [info] = await factory.getAllTokens();
  const T = art("LearningToken");
  const token = new ethers.Contract(info.tokenAddress, T.abi, provider);
  const creator = await signer.getAddress();
  const fmt = (v) => ethers.formatUnits(v, 18);
  console.log("作成者の残高   :", fmt(await token.balanceOf(creator)));
  console.log("Factory の残高 :", fmt(await token.balanceOf(await factory.getAddress())));
  console.log("所有者は作成者 :", (await token.owner()) === creator);
})().catch((e) => { console.error(e); process.exit(1); });
