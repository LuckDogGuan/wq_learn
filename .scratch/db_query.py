import sqlite3
con=sqlite3.connect(r'file:c:\Wq\WorldQuant Brain\data\wq_v2_ledger.db?mode=ro',uri=True)
print(con.execute("select sql from sqlite_master where name='legacy_datasets'").fetchone()[0])
cols=[r[1] for r in con.execute("pragma table_info(legacy_datasets)")]
print(cols)
for t in ['forum_sentiment','forward_beta_risk']:
    print('--',t)
    for row in con.execute("select * from legacy_datasets where dataset_id=?",(t,)):
        print(dict(zip(cols,row)))
con.close()
