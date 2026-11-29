# Memecoin trading: does persistent skill exist? (17 Nov 2026)

> Historical document, copied verbatim from the claude.ai project doc `claude/memecoin-wallet-persistence-findings.md` on 29 Nov 2026. Note (29 Nov): the "System Program pseudo-wallet" removed in Study 1 is the Mayhem agent's sol-vault (`BwWK17…`), see LEDGER. Study 2 did not remove it (D05).

## Bottom line (updated after the October check)
- In June–July 2026, a small group of non-insider wallets made money persistently.
- On complete 15 October 2026 data, skill still persists in relative terms: good traders lose far less than everyone else. But their edge before fees (about +2.7% of volume) is roughly the size of trading costs. After realistic fees they roughly break even.
- Wallet rings are common among the winners. Several "independent" winners turned out to be one operator's wallets.

## Study 1: June–July 2026
### Data
- Slinky21/Pumpfun_Memecoin_Corpus (Hugging Face), 5 Jun – 14 Jul 2026. After cleaning: 22.1M trades, 8.07M positions, 938k wallets.
- Removed: the System Program pseudo-wallet (20% of rows), tokens with missing prices, tokens whose 48h tracking overlapped the 3 Jul outage or the end of data, and flagged tokens. Repaired: 4% of rows with a broken token count (rebuilt as SOL ÷ price; price checked against market cap).
- **Major defects:**
  - Recorded sells (11.3M SOL) far exceed recorded buys (4.0M SOL), so many buys are missing, unevenly by wallet. Only wallets with clean records were used (29% of active wallets).
  - Coverage is partial. The corpus averages under 1M rows a day, against about 4.5M landed curve trades on 15 Oct.

### Method
- Profit = proceeds + unsold tokens at last price − cost. Costs: 1% per side + 0.001 SOL per transaction.
- Period 1: tokens launched 5–22 Jun. Period 2: 25 Jun – 12 Jul.
- Sample (580 wallets): clean records, 30+ positions per period, average buy ≥ 0.05 SOL, not a creator, ≤10% of positions in one creator's tokens, ≤20% of entries within 2s of launch.

### Results
- Rank correlation of period-1 and period-2 profit: 0.57 (noise ±0.08).
- 135 period-1 winners: 84% profitable in period 2, 8% return on volume. Period-1 losers: 31%.
- **Wallet rings:**
  - 58 of 114 persistent winners have a twin wallet buying the same tokens within 2s on most trades (19% of losers do).
  - Clustering linked wallets: 580 wallets → 488 independent units; 44 clusters tainted by creators, snipers or off-market token receipts.
  - Strictest group (390 solo, untainted units): persistence holds (rank corr 0.53). Period-1 winners were 85% profitable in period 2, but at only 4.1% of volume. Rings and tainted clusters earned 14%.
- **Funding trace** (first funding transfer, public RPC, 30 of 66 clean solo winners done): one low-activity personal wallet funded 5 of them, so they are probably one operator. Other shared funders look like exchanges.

### Winner profile (114 persistent winners vs 306 persistent losers)
| | Winners | Losers |
|---|---|---|
| Positions per wallet, 39 days | 241 | 882 |
| Median buy | 0.73 SOL | 0.15 SOL |
| Entries in first minute | 51% | 71% |
| Win rate | 50% | 24% |
| Median loss | −10.5% | −29% |
| Others' buy SOL 10s before → after their buy | 4.11 → 4.07 | 3.75 → 2.71 |

## Study 2: complete data, 15 October 2026
- Source: pumpdatafun/pump-fun-trades-sample, every landed trade for one day; buys and sells balance.
- Scope: 26,459 tokens launched before 20:00 UTC that stayed on the bonding curve (graduated tokens excluded because of pool pricing units). Costs: 1.25% per side + 0.001 SOL per transaction.
- **June–July wallets on 15 Oct:**
  - Persistent winners: 60 active, 33 profitable, net −1.8 SOL.
  - Persistent losers: 61 active, 8 profitable, net −185 SOL.
  - Clean solo winners: 31 active, 15 profitable, net +1.2 SOL.
- **Morning (00–10h) vs afternoon (10–20h) launches:** 690 wallets, rank corr 0.58. The 159 morning winners in the afternoon:

| Costs | Profitable | Return on volume |
|---|---|---|
| None | 65% | +2.7% |
| 0.5%/side + 0.0005 SOL/tx | 54% | +1.5% |
| 1%/side + 0.001 SOL/tx | 42% | +0.3% |
| 1.25%/side + 0.001 SOL/tx | 38% | −0.2% |

- **June–July profile measured in the morning, applied to the afternoon:**
  - Matching wallets: 21% profitable, median ROI −2.6%. Others: 17%, −6.7%.
  - Fast loss-cutting is the strongest single predictor: the top quarter by loss-cutting were 34% profitable at −1.2%.
  - "Avoid the first minute" did not replicate.

## Caveats
- October is a single day. Graduated tokens, where big runners sit, are excluded.
- Actual fee levels need confirming. The edge is about fee-sized, so the conclusion hinges on them.
- Exchange-funded side wallets remain undetectable.

## Next steps
1. Confirm current pump.fun fees and realistic priority-fee costs.
2. Get several weeks of recent complete data (the pumpdata.fun paid archive, or similar) to test over a longer period.
3. Backtest explicit rules (fast loss cut, size, entry on steady inflow) rather than wallets, including graduated tokens.
