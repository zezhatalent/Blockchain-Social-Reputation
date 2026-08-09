// Hardhat deploy script for SocialReputation.sol
//
//   npx hardhat node
//   npx hardhat run scripts/deploy.js --network localhost
//
// The first signer deploys; the second signer is designated as the oracle
// (the account the analysis service uses to call updateReputation).

const hre = require("hardhat");

async function main() {
  const [deployer, oracle] = await hre.ethers.getSigners();

  console.log("Deploying SocialReputation ...");
  console.log("  deployer:", deployer.address);
  console.log("  oracle:  ", oracle.address);

  const SocialReputation = await hre.ethers.getContractFactory("SocialReputation");
  const contract = await SocialReputation.deploy(oracle.address);
  await contract.waitForDeployment();

  const address = await contract.getAddress();
  console.log("SocialReputation deployed to:", address);

  // Anchor one sample record so the verifier has data immediately.
  const score = 8734; // 87.34% in basis points
  const evidenceHash = hre.ethers.keccak256(hre.ethers.toUtf8Bytes("sample-evidence-v1"));
  const tx = await contract
    .connect(oracle)
    .updateReputation(deployer.address, score, evidenceHash, "eigentrust-v1");
  const receipt = await tx.wait();

  console.log("Sample reputation anchored. tx hash:", receipt.hash);
  console.log("Record count for deployer:", (await contract.getRecordCount(deployer.address)).toString());

  console.log("\nVerify with ethers:");
  console.log(`  const c = await ethers.getContractAt("SocialReputation", "${address}");`);
  console.log(`  await c.getLatestReputation("${deployer.address}");`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
