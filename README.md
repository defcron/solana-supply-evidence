# Solana token supply comparison

This report is for someone writing an analysis that cites a Solana token's supply. It compares the token-data index and Solana's finalized mint supply by exact mint address and integer base units. It keeps the index's price and market-cap fields beside their source instead of substituting a market cap calculated from supply.

## Run the report

Use Python 3.9 or newer. No packages, wallet or token transfers are required.

```sh
python3 check_supply.py 11111111111111111111111111111111 --fixture synthetic.json
python3 check_supply.py EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v --coingecko-mcp --html report.html
# Once COINGECKO_API_KEY is set in your environment, use:
python3 check_supply.py EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v
```

The synthetic example shows a one-base-unit difference at a supply higher than JavaScript's safe integer range. Its null timestamps and slot deliberately represent no live observations. The public GeckoTerminal mode and finalized Solana RPC produced a live comparison on December 1, 2026. The CoinGecko Pro mode requires a key.

The [published observations](https://defcron.github.io/solana-supply-evidence/) include HTML and JSON from the same run for USDC, JUP and Bonk. The three observations show a large difference, an exact match and a four-base-unit difference respectively. The reports preserve the original measurements so they can be cited after the source figures change.

`--html` also writes a self-contained report. Open it in any browser to read the numbers and their sources. It displays the reading captured by the command and does not fetch new values when you open it.

## How CoinGecko API is used

The default mode calls [Token Data by Token Address](https://docs.coingecko.com/reference/token-data-contract-address) on the `solana` network with a Pro key. The `--coingecko-mcp` mode calls the same API method through [CoinGecko's keyless MCP server](https://docs.coingecko.com/ai-integration/mcp-server) and uses its shared rate limit. Both read total supply, decimals, USD price and reported market cap. The optional `--geckoterminal` mode identifies GeckoTerminal as the source in its output.

## How Solana is used

The code requests finalized [getTokenSupply](https://solana.com/developers/docs/rpc/http/gettokensupply) data from the public mainnet endpoint. The response slot and retrieval times accompany the supply figures. The two reads have no common slot, so a difference can reflect update timing or supply definitions. It cannot determine circulating supply or explain why the sources differ.

The report was started on December 1, 2026 for the Long Tail analytics track. The live examples exercise the CoinGecko API through MCP. Contest submission is outstanding.

## Demo and screenshots

Watch the [65-second walkthrough](https://defcron.github.io/solana-supply-evidence/demo/) for a live comparison, a reproducible command and the offline precision fixture.

![Overview with three live mint comparisons and links to their evidence](docs/demo/overview.png)

![USDC report showing both source readings, retrieval times and the finalized slot](docs/demo/report.png)
