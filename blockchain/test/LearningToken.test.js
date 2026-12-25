// ERC-20 コントラクトと TokenFactory のテスト。実行: npm test (= hardhat test)
const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("LearningToken", () => {
  let owner, alice, token;
  beforeEach(async () => {
    [owner, alice] = await ethers.getSigners();
    const T = await ethers.getContractFactory("LearningToken");
    token = await T.deploy("My Coin", "MYC", 1000, 18);
  });

  it("発行枚数は decimals を掛けた内部単位で、デプロイした人に入る", async () => {
    expect(await token.totalSupply()).to.equal(1000n * 10n ** 18n);
    expect(await token.balanceOf(owner.address)).to.equal(1000n * 10n ** 18n);
  });

  it("decimals を自由に決められる", async () => {
    const T = await ethers.getContractFactory("LearningToken");
    const t6 = await T.deploy("USD-like", "USDL", 5, 6);
    expect(await t6.decimals()).to.equal(6);
    expect(await t6.totalSupply()).to.equal(5_000_000n);
  });

  it("transfer で残高が動く。残高以上は送れない", async () => {
    await token.transfer(alice.address, 100n);
    expect(await token.balanceOf(alice.address)).to.equal(100n);
    await expect(token.connect(alice).transfer(owner.address, 101n)).to.be.reverted;
  });

  it("mint はオーナーだけ", async () => {
    await expect(token.connect(alice).mint(alice.address, 1n)).to.be.reverted;
    await token.mint(alice.address, 7n);
    expect(await token.balanceOf(alice.address)).to.equal(7n);
  });

  it("burn すると総供給量が減る", async () => {
    const before = await token.totalSupply();
    await token.burn(10n ** 18n);
    expect(await token.totalSupply()).to.equal(before - 10n ** 18n);
  });
});

describe("TokenFactory", () => {
  it("作成者がトークンの所有者になり、発行分の残高も作成者に入る", async () => {
    const [, creator] = await ethers.getSigners();
    const F = await ethers.getContractFactory("TokenFactory");
    const factory = await F.deploy();
    await factory.connect(creator).createToken("Fac Coin", "FAC", 500, 18);

    const [info] = await factory.getAllTokens();
    const token = await ethers.getContractAt("LearningToken", info.tokenAddress);
    expect(await token.owner()).to.equal(creator.address);
    expect(await token.balanceOf(creator.address)).to.equal(500n * 10n ** 18n);   // 作成者が受け取る
    expect(await token.balanceOf(await factory.getAddress())).to.equal(0n);        // Factory に残らない
    expect(await factory.getTokenCount()).to.equal(1n);
  });
});
