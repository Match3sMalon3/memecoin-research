# instrumented copy of pump_recorder: logs every notification (incl. failed tx) with timing
import asyncio, base64, gzip, json, sys, time, websockets
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recorder'))
from pump_recorder_v2 import decode_trade, TRADE_EVENT, PUMP_PROGRAM
DUR=float(sys.argv[1]); out=gzip.open('notif.jsonl.gz','wt'); log=open('rec.log','a',buffering=1)
async def main():
    t0=time.time(); seq=0
    while time.time()-t0<DUR:
        try:
            async with websockets.connect("wss://api.mainnet-beta.solana.com",max_size=2**25,ping_interval=20,ping_timeout=30) as ws:
                await ws.send(json.dumps({"jsonrpc":"2.0","id":1,"method":"logsSubscribe","params":[{"mentions":[PUMP_PROGRAM]},{"commitment":"confirmed"}]}))
                await ws.recv(); log.write(f"{time.time():.3f} connected\n")
                while time.time()-t0<DUR:
                    raw=await asyncio.wait_for(ws.recv(),timeout=30)
                    tr=time.time(); p0=time.perf_counter()
                    res=json.loads(raw)["params"]["result"]; v=res["value"]
                    ev=[];ev_any=0
                    for l in v.get("logs",[]):
                        if l.startswith("Program data: "):
                            try:b=base64.b64decode(l[14:])
                            except Exception: continue
                            if b[:8]==TRADE_EVENT:
                                ev_any+=1; t=decode_trade(b)
                                if t: ev.append(t)
                    pu=(time.perf_counter()-p0)*1e6; seq+=1
                    out.write(json.dumps([seq,int(tr*1000),round(pu,1),res["context"]["slot"],v["signature"],1 if v.get("err") else 0,ev_any,ev,len(raw)])+"\n")
        except Exception as e:
            log.write(f"{time.time():.3f} drop {type(e).__name__} {e}\n"); await asyncio.sleep(1)
    out.close()
asyncio.run(main())
