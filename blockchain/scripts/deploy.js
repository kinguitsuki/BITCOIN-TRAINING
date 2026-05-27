const hre = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
  const [deployer] = await hre.ethers.getSigners();
  const balance = await hre.ethers.provider.getBalance(deployer.address);

  console.log("Deployer :", deployer.address);
  console.log("Balance  :", hre.ethers.formatEther(balance), "ETH");

  // Deploy TokenFactory
  const TokenFactory = await hre.ethers.getContractFactory("TokenFactory");
  const factory = await TokenFactory.deploy();
  await factory.waitForDeployment();
  const factoryAddress = await factory.getAddress();
  console.log("TokenFactory :", factoryAddress);

  // Deploy sample token
  const LearningToken = await hre.ethers.getContractFactory("LearningToken");
  const sample = await LearningToken.deploy("Bitcoin Training Token", "BTT", 1_000_000, 18);
  await sample.waitForDeployment();
  const sampleAddress = await sample.getAddress();
  console.log("SampleToken  :", sampleAddress);

  // Save deployment info for frontend
  const deploymentData = {
    network: hre.network.name,
    chainId: Number(hre.network.config.chainId),
    deployer: deployer.address,
    contracts: {
      TokenFactory: {
        address: factoryAddress,
        abi: JSON.parse(factory.interface.formatJson())
      },
      LearningToken: {
        address: sampleAddress,
        abi: JSON.parse(sample.interface.formatJson())
      }
    }
  };

  const outputDir = path.join(__dirname, "../../frontend/src/contracts");
  fs.mkdirSync(outputDir, { recursive: true });
  fs.writeFileSync(
    path.join(outputDir, "deployments.json"),
    JSON.stringify(deploymentData, null, 2)
  );

  console.log("\nDeployment saved to frontend/src/contracts/deployments.json");
  console.log("Next: cd frontend && npm run dev");
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
