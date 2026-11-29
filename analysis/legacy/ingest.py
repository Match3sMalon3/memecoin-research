import fsspec, pyarrow.parquet as pq, pyarrow as pa, pyarrow.compute as pc, time, os, sys
fs=fsspec.filesystem('https', block_size=32*2**20)
B='https://huggingface.co/datasets/Slinky21/Pumpfun_Memecoin_Corpus/resolve/main/'
COLS=['mint','event_time','seconds_since_launch','is_buy','sol_amount','token_amount','price_sol','market_cap_sol','user_wallet','source']
shards=[int(x) for x in sys.argv[1:]] or range(18)
for i in shards:
    out=f'data/t{i:02d}.parquet'
    if os.path.exists(out): continue
    t=time.time()
    tb=pq.read_table(fs.open(B+f'trades/trades-{i:05d}.parquet'),columns=COLS)
    tb=tb.filter(pc.not_equal(tb['user_wallet'],'BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s'))
    pq.write_table(tb,out+'.tmp',compression='zstd'); os.rename(out+'.tmp',out)
    print(i,tb.num_rows,f'{time.time()-t:.0f}s',flush=True)
