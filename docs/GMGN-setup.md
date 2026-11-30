# GMGN read-only setup (Don, about 10 minutes, Mac)

> **Status 30 Nov 2026: on hold.** Don reports GMGN requires a $100 account balance before issuing API access. That is a financial commitment outside the mandate, so it is not pursued. The adapter, validator and tests are kept, so collection can start without new code if access later becomes free.

The adapter only reads data. It refuses every trading and token-creation route, and it refuses to start if a GMGN private key is present in its environment. No wallet, seed phrase or funds are involved.

## 1. Create the API credential

1. Open https://gmgn.ai/ai and sign in.
2. In Terminal, create a request-signing key pair. This is *not* a wallet; it only identifies your API client.
   ```
   openssl genpkey -algorithm ed25519 -out ~/gmgn_signing.pem
   openssl pkey -in ~/gmgn_signing.pem -pubout
   ```
3. Paste the **public** key (the block starting `-----BEGIN PUBLIC KEY-----`) into the GMGN AI page and create the API key.
4. Read-only access needs only the API key. To make trading impossible, delete the private key: `rm ~/gmgn_signing.pem`.
5. Do not paste the API key into chat, files or the repository.

## 2. Get the code (once) and validate the endpoints

```
cd ~ && git clone https://github.com/Match3sMalon3/memecoin-research.git   # or: cd ~/memecoin-research && git pull
cd ~/memecoin-research
export GMGN_API_KEY='paste-here'          # lives only in this Terminal window
/usr/bin/python3 -m social.gmgn_validate --out ~/pump/social_gmgn_validation
```

This takes about 2 minutes and makes about 40 calls. Send back `~/pump/social_gmgn_validation/gmgn_validation.json`. It contains the measured status, latency, rate-limit headers, schema, missing fields and observation lag for each route. **It does not contain the key.**

## 3. Start prospective collection (alongside the recorder)

```
cd ~/memecoin-research
export GMGN_API_KEY='paste-here'
caffeinate -is /usr/bin/python3 -m social.gmgn_readonly --out ~/pump/social_gmgn
```

Each minute it records call-outs (trader theses), Trenches discovery and trending at 1 m and 5 m, all timestamped by our own clock. The output is append-only JSONL under `~/pump/social_gmgn/YYYY-MM-DD/`. Stop it with Ctrl-C.

## 4. Load into the research terminal

```
/usr/bin/python3 -m terminal ingest --ws ~/pump/research.sqlite --source gmgn --path ~/pump/social_gmgn --salt <any-private-word>
/usr/bin/python3 -m terminal theses --ws ~/pump/research.sqlite --until 2026-12-02T00:00:00Z
```

Note: the terminal's analysis commands need `numpy`, `pandas` and `scikit-learn` on the Mac (`/usr/bin/python3 -m pip install --user numpy pandas scikit-learn`). The collector and validator use the standard library only.
