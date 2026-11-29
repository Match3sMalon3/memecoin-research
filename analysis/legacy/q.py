import duckdb,sys
c=duckdb.connect('w.db'); c.execute("PRAGMA threads=2; PRAGMA memory_limit='5GB'; PRAGMA temp_directory='/home/claude/kol/tmp'")
for s in sys.argv[1:]:
    print('>>',s[:120]); print(c.sql(s))
