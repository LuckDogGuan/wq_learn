import os,re,json
targets=['forum_sentiment','forward_beta_risk']
roots=[r'c:\Wq\WorldQuant Brain\data', r'c:\Wq\WorldQuant Brain\staging', r'c:\Wq\WorldQuant Brain\config', r'c:\Wq\WorldQuant Brain\docs', r'c:\Wq\WorldQuant Brain\doc']
for root in roots:
    for dp,dn,fn in os.walk(root):
        for f in fn:
            p=os.path.join(dp,f)
            if not f.lower().endswith(('.json','.jsonl','.csv','.md','.txt')): continue
            try:
                if os.path.getsize(p)>80_000_000: continue
                txt=open(p,encoding='utf-8',errors='ignore').read()
            except Exception: continue
            if 'category' not in txt.lower(): continue
            for t in targets:
                # find lines containing t and category
                for line in txt.splitlines():
                    if t in line and 'categor' in line.lower():
                        print(p,'|',line[:500])
                        break
