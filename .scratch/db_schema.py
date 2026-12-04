import sqlite3
for db in [r'c:\Wq\WorldQuant Brain\data\wq_v2_ledger.db', r'c:\Wq\WorldQuant Brain\data\sa_own_ledger.db']:
    print('==',db)
    con=sqlite3.connect('file:'+db+'?mode=ro',uri=True)
    for (name,sql) in con.execute("select name,sql from sqlite_master where type='table'"):
        print(name, '|', (sql or '')[:200].replace('\n',' '))
    con.close()
