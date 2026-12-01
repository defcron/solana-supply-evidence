"""Compare indexed token supply with a finalized Solana RPC reading."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen


SOLANA_RPC = "https://api.mainnet-beta.solana.com"
MINT_PATTERN = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")


def get_json(request):
    with urlopen(request, timeout=12) as response:
        return json.load(response), datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_index(mint, geckoterminal):
    if geckoterminal:
        host = "https://api.geckoterminal.com/api/v2"
        path = f"networks/solana/tokens/{mint}"
        source = "GeckoTerminal public API"
        headers = {}
    else:
        key = os.environ.get("COINGECKO_API_KEY")
        if not key:
            raise ValueError("Set COINGECKO_API_KEY for a CoinGecko Pro API read")
        host = "https://pro-api.coingecko.com/api/v3"
        path = f"onchain/networks/solana/tokens/{mint}"
        source = "CoinGecko API"
        headers = {"x-cg-pro-api-key": key}
    response, observed_at = get_json(Request(f"{host}/{path}", headers=headers))
    return {"source": source, "retrieved_at": observed_at, "response": response}


def get_rpc(mint):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTokenSupply",
        "params": [mint, {"commitment": "finalized"}],
    }
    request = Request(
        SOLANA_RPC, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    response, observed_at = get_json(request)
    return {"retrieved_at": observed_at, "response": response}


def base_units(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9]+(?:\.0+)?", value) is None:
        raise ValueError("Supply must be a nonnegative base-unit integer")
    return int(value.split(".", maxsplit=1)[0])


def token_units(amount, decimals):
    if decimals == 0:
        return str(amount)
    sign = "-" if amount < 0 else ""
    digits = str(abs(amount)).zfill(decimals + 1)
    return sign + digits[:-decimals] + "." + digits[-decimals:]


def compare(mint, index, rpc):
    token = index["response"]["data"]["attributes"]
    if token["address"] != mint:
        raise ValueError("Index returned a different token mint")
    rpc_payload = rpc["response"]
    if "error" in rpc_payload:
        raise ValueError(f"Solana RPC returned error code {rpc_payload['error'].get('code')}")
    result = rpc_payload["result"]
    onchain = result["value"]
    decimals = onchain["decimals"]
    if type(decimals) is not int or not 0 <= decimals <= 255:
        raise ValueError("Solana RPC returned invalid decimals")
    if type(token["decimals"]) is not int or token["decimals"] != decimals:
        raise ValueError("Index and Solana RPC reported different decimals")
    indexed = base_units(token["total_supply"])
    finalized = base_units(onchain["amount"])
    delta = indexed - finalized
    return {
        "mint": mint,
        "symbol": token.get("symbol"),
        "decimals": decimals,
        "index_source": index["source"],
        "index_retrieved_at": index["retrieved_at"],
        "indexed_supply_tokens": token_units(indexed, decimals),
        "indexed_price_usd": token.get("price_usd"),
        "indexed_market_cap_usd": token.get("market_cap_usd"),
        "solana_commitment": "finalized",
        "solana_slot": result["context"]["slot"],
        "solana_retrieved_at": rpc["retrieved_at"],
        "solana_supply_tokens": token_units(finalized, decimals),
        "index_minus_solana_tokens": token_units(delta, decimals),
        "supply_comparison": "match" if delta == 0 else "different",
    }


def write_html(report, output):
    def value(field):
        item = report[field]
        return escape(str(item)) if item is not None else "Unavailable"

    output.write_text(f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Solana token supply comparison</title>
<style>
  body {{ color: #202b39; background: #f7f8fa; font: 1rem/1.55 system-ui, sans-serif; margin: 0; }}
  main {{ max-width: 54rem; margin: 0 auto; padding: 2rem clamp(1rem, 5vw, 3rem); }}
  h1, h2 {{ line-height: 1.2; }}
  h2 {{ margin-top: 2rem; }}
  code, .amount {{ overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }}
  table {{ border-collapse: collapse; width: 100%; background: white; }}
  th, td {{ border-bottom: 1px solid #ccd3dc; text-align: left; padding: .7rem; }}
  thead {{ background: #e9eef7; }}
  dt {{ font-weight: 650; }}
  dd {{ margin: 0 0 .55rem; }}
  a {{ color: #143f91; }}
  @media (max-width: 34rem) {{
    table {{ table-layout: fixed; }}
    th, td {{ padding: .4rem; overflow-wrap: anywhere; }}
  }}
</style>
<main>
  <h1>Solana token supply comparison</h1>
  <p>{value("symbol")} <code>{value("mint")}</code></p>
  <p>Report mode: {value("mode")}. Supply comparison: <strong>{value("supply_comparison")}</strong>.</p>
  <table>
    <thead><tr><th scope="col">Source</th><th scope="col">Supply in tokens</th><th scope="col">Retrieved at</th></tr></thead>
    <tbody>
      <tr><th scope="row">{value("index_source")}</th><td class="amount">{value("indexed_supply_tokens")}</td><td>{value("index_retrieved_at")}</td></tr>
      <tr><th scope="row">Finalized Solana RPC</th><td class="amount">{value("solana_supply_tokens")}</td><td>{value("solana_retrieved_at")}</td></tr>
      <tr><th scope="row">Index minus Solana</th><td class="amount">{value("index_minus_solana_tokens")}</td><td>—</td></tr>
    </tbody>
  </table>
  <h2>Source details</h2>
  <dl>
    <dt>Solana slot</dt><dd>{value("solana_slot")}</dd>
    <dt>Mint decimals</dt><dd>{value("decimals")}</dd>
    <dt>Indexed price in USD</dt><dd>{value("indexed_price_usd")}</dd>
    <dt>Reported market cap in USD</dt><dd>{value("indexed_market_cap_usd")}</dd>
  </dl>
  <p>The index and Solana RPC are read independently. A difference can reflect update timing or supply definitions. These readings do not establish circulating supply.</p>
  <p>Data sources: <a href="https://www.coingecko.com/">CoinGecko</a>,
  <a href="https://www.geckoterminal.com/">GeckoTerminal</a>, and
  <a href="https://solana.com/developers/docs/rpc/http/gettokensupply">Solana RPC</a>. See the table for the index used in this report.</p>
</main>
</html>
""", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mint", help="Case-sensitive Solana mint address")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--geckoterminal", action="store_true", help="Use the public GeckoTerminal API")
    mode.add_argument("--fixture", type=Path, help="Replay an explicitly labeled synthetic fixture")
    parser.add_argument("--html", type=Path, help="Also save a browser-viewable report")
    args = parser.parse_args()
    if not MINT_PATTERN.fullmatch(args.mint):
        parser.error("Expected a base58 Solana mint address")
    try:
        if args.fixture:
            data = json.loads(args.fixture.read_text(encoding="utf-8"))
            result = compare(args.mint, data["index"], data["rpc"])
            result["mode"] = "synthetic fixture"
        else:
            with ThreadPoolExecutor(max_workers=2) as pool:
                index = pool.submit(get_index, args.mint, args.geckoterminal)
                rpc = pool.submit(get_rpc, args.mint)
                result = compare(args.mint, index.result(), rpc.result())
            result["mode"] = "live"
        if args.html:
            write_html(result, args.html)
    except HTTPError as error:
        parser.exit(2, f"Data request failed with HTTP {error.code}\n")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.exit(2, f"Could not compare supply: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
