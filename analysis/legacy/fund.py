import requests, json, time, duckdb, sys
RPC='https://api.mainnet-beta.solana.com'
S=requests.Session()
def rpc(m,p):
    for k in range(6):
        r=S.post(RPC,json={"jsonrpc":"2.0","id":1,"method":m,"params":p},timeout=30)
        if r.status_code==429: time.sleep(2+3*k); continue
        j=r.json()
        if 'error' in j:
            if j['error'].get('code') in (-32005,429): time.sleep(2+3*k); continue
            return None
        return j['result']
    return None
def first_funding(w, max_pages=25):
    before=None; oldest=None; pages=0
    while pages<max_pages:
        p={"limit":1000}; 
        if before: p["before"]=before
        res=rpc("getSignaturesForAddress",[w,p]); pages+=1
        if not res: break
        oldest=res[-1]; before=oldest['signature']
        if len(res)<1000: break
        time.sleep(0.3)
    else:
        return {'w':w,'status':'too_many_txs','pages':pages}
    if not oldest: return {'w':w,'status':'no_sigs'}
    tx=rpc("getTransaction",[oldest['signature'],{"encoding":"jsonParsed","maxSupportedTransactionVersion":0}])
    if not tx: return {'w':w,'status':'tx_fail'}
    funder=None; amt=0
    for ix in tx['transaction']['message']['instructions']+[i for g in (tx['meta'].get('innerInstructions') or []) for i in g['instructions']]:
        pi=ix.get('parsed')
        if isinstance(pi,dict) and pi.get('type') in ('transfer','transferChecked','createAccount') and ix.get('program')=='system':
            info=pi['info']
            if info.get('destination',info.get('newAccount'))==w:
                funder=info.get('source'); amt=info.get('lamports',0)/1e9
    return {'w':w,'status':'ok','funder':funder,'sol':amt,'first_tx_time':oldest.get('blockTime'),'pages':pages,'signer':tx['transaction']['message']['accountKeys'][0]['pubkey']}
if __name__=='__main__':
    ws=[l.strip() for l in open(sys.argv[1])]
    out=open(sys.argv[2],'a')
    for w in ws:
        t=time.time(); r=first_funding(w); r['secs']=round(time.time()-t,1)
        out.write(json.dumps(r)+'\n'); out.flush(); print(r,flush=True)
