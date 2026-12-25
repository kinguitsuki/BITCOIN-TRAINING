🌐 **English** | [日本語](../01_QUICKSTART.md)

# ⚡ Quick Start — Up and Running in 5 Minutes

> **Purpose of this document**  
> To get you, as fast as possible, from a computer with nothing installed to operating a blockchain in your browser.

---

## ✅ First, check what you need

| What you need | How to check | If you don't have it |
|---|---|---|
| Node.js 22 or later (Hardhat requirement) | Type `node -v` in a terminal | See the next section |
| Python 3.10–3.14 | Type `python --version` in a terminal | See the next section |
| MetaMask (browser extension) | Check whether it is installed in Chrome | Install it from the link below |

---

## STEP 1 — Install Node.js

**Only do this if it is not installed yet**

1. Go to https://nodejs.org
2. Click the button labeled "LTS (Recommended)" to download
3. Double-click the downloaded file to install (clicking "Next" all the way is fine)
4. Reopen the command prompt and run `node -v` → success if it shows something like `v20.x.x`

---

## STEP 2 — Install Python

**Only do this if it is not installed yet**

1. Go to https://www.python.org/downloads/
2. Click "Download Python 3.x.x"
3. Launch the installer → install **after checking "Add Python to PATH"**
4. Reopen the command prompt and run `python --version` → success if it shows `Python 3.x.x`

---

## STEP 3 — Install MetaMask

**Only do this if it is not installed yet**

1. In the Chrome browser, go to https://metamask.io
2. Click "Download" → "Install MetaMask for Chrome"
3. Install the extension and create a new wallet (set a password)
4. Be sure to write down the seed phrase (12 words) (this is for learning, so do not put any real assets in it)

---

## STEP 4 — Install the Python libraries

Run the following in the command prompt:

```bash
cd C:\project\practice\BITCOIN-TRAINING\backend
pip install -r requirements.txt
```

✔ You are done when you see: `Successfully installed fastapi uvicorn web3...`

---

## STEP 5 — Launch!

```bash
cd C:\project\practice\BITCOIN-TRAINING
python launcher.py
```

**This alone automatically starts the following:**

```
   ⛓  ChainLab Launcher
   ─────────────────────
[START] Start Hardhat local node          ← Ethereum test environment
[START] Deploy contracts                  ← Register the ERC-20 contract on the chain
[START] Start FastAPI backend             ← Real-time communication server
[START] Start Next.js frontend            ← The website
✅  Opening http://localhost:3000 in your browser
```

---

## STEP 6 — Connect MetaMask to the local chain

Once the site opens in your browser, connect MetaMask to the Hardhat local network.

1. Click the MetaMask icon
2. Click the network name at the top (e.g. "Ethereum Mainnet")
3. Select "Add a custom network"
4. Enter the following:

   | Field | Value |
   |---|---|
   | Network name | Hardhat Local |
   | New RPC URL | http://127.0.0.1:8545 |
   | Chain ID | 31337 |
   | Currency symbol | ETH |

5. Click "Save"

---

## STEP 7 — Import a test account

Add an account holding test ETH (not real) to MetaMask.

1. Click the account icon at the top right of MetaMask
2. "Add account or hardware wallet"
3. Select "Import private key"
4. Paste the following private key:

   ```
   0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80
   ```

5. Click "Import" → an account holding 10,000 ETH is added

---

## ✅ Done! What you can do

| Page | What you can do |
|---|---|
| Home | Watch a new block being added automatically every 5 seconds, in real time |
| Ethereum → Block visualization | Click a block to inspect its hash, parentHash, and number of transactions |
| Ethereum → ERC-20 issuance | After connecting MetaMask, fill in the form to create your own coin |
| Bitcoin → UTXO model | Send BTC between three wallets and see how UTXOs increase and decrease |
| Bitcoin → Mining | Experience real PoW with SHA-256 (difficulty is adjustable) |
| Bitcoin → Block structure | Dissect Bitcoin's 80-byte header |

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `python` is not found | Try `python3`. If that does not work either, reinstall Python |
| `node` is not found | Reinstall Node.js. Check "Add to PATH" in the installer |
| The browser shows a blank page | Wait 1–2 minutes and reload (the first build takes time) |
| MetaMask cannot connect to Hardhat | Check that Hardhat is running. Restart `launcher.py` |
| ERC-20 deployment fails | Check that MetaMask is set to "Hardhat Local (31337)" |
| You want to redeploy the contracts | Restart `launcher.py`. The Hardhat chain lives in memory and disappears on restart, so the contracts are deployed every time (`eth_getCode` is used to check whether they are already on the chain) |
| A service does not start | Each service has its own log in `.launcher-logs/` |

---

## Stopping

```
Ctrl + C
```

Pressing `Ctrl + C` in the command prompt stops all services safely.
