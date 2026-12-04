import json,os,re
targets={'forum_sentiment','forward_beta_risk'}
roots=[r'c:\Wq\WorldQuant Brain\data\exports', r'c:\Wq\WorldQuant Brain\data', r'c:\Wq\WorldQuant Brain\staging', r'c:\Wq\WorldQuant Brain\config']
files=[]
seen=set()
for root in roots:
    for dp,dn,fn in os.walk(root):
        for f in fn:
            if f.lower().endswith(('.json','.jsonl','.csv')):
                p=os.path.join(dp,f)
                if p in seen: continue
                seen.add(p)
                try:
                    if os.path.getsize(p)<80_000_000: files.append(p)
                except OSError: pass
print('scan files',len(files))
for p in files:
    try:
        txt=open(p,encoding='utf-8',errors='ignore').read()
    except Exception: continue
    for t in targets:
        if t in txt:
            print('\n==',t,'in',p)
            for m in list(re.finditer(re.escape(t),txt))[:2]:
                s=max(0,m.start()-350); e=min(len(txt),m.end()+350)
                print('  ...',txt[s:e].replace('\n',' | ')[:800])
