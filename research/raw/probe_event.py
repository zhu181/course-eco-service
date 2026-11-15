"""Ad-hoc probe of one Polymarket event (development helper, not part of the pipeline)."""
import json
import sys
import time
import urllib.error
import urllib.request

UA = "course-eco-service-research/0.1"


def get(url: str, retries: int = 6):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as error:  # noqa: BLE001 - probe helper
            print(f"  retry {attempt + 1}: {type(error).__name__} {error}", file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    raise SystemExit("fetch failed: " + url)


if __name__ == "__main__":
    event_id = sys.argv[1]
    payload = get(f"https://gamma-api.polymarket.com/events?id={event_id}")
    event = payload[0] if isinstance(payload, list) else payload
    for key in ("id", "title", "closed", "endDate", "resolutionSource",
                "enableNegRisk", "negRiskMarketID", "volume"):
        print(f"{key} = {event.get(key)}")
    markets = event.get("markets", [])
    print("markets:", len(markets))
    for market in markets:
        print(" ", market.get("id"), "|", market.get("groupItemTitle"), "|",
              market.get("outcomePrices"), "|", market.get("outcome"), "|",
              "src:", (market.get("resolutionSource") or "")[:70])
