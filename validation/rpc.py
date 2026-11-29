import json, urllib.request, time
URL="https://api.mainnet-beta.solana.com"
def rpc(m,p,retry=5):
    for i in range(retry):
        try:
            r=urllib.request.urlopen(urllib.request.Request(URL,json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),{"Content-Type":"application/json"}),timeout=60)
            j=json.load(r)
            if "error" in j:
                if j["error"].get("code") in (429,-32005): time.sleep(2*(i+1)); continue
                raise RuntimeError(j["error"])
            return j["result"]
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(2*(i+1)); continue
            raise
    raise RuntimeError("retries")
