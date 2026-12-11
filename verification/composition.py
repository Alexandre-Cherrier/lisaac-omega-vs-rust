import glob, json, sys, re
S=sys.argv[1]
def classify(text):
    """per line: 'c' (mostly inside backticks), 'li' (Lisaac code), 'skip' (blank / comment)"""
    out=[]; inside=False; in_cmt=False
    for line in text.split('\n'):
        cin=cout=0
        st=inside
        for ch in line:
            if ch=='`': st=not st; continue
            if ch.isspace(): continue
            if st: cin+=1
            else: cout+=1
        s=line.strip()
        if not inside and not s.startswith('`'):
            if in_cmt or s.startswith('/*'):
                in_cmt = not s.endswith('*/') ; out.append('skip'); inside=st; continue
        if not s or (cout and not cin and s.startswith('//')) or (s=='`'): kind='skip' if not s else ('skip' if s.startswith('//') else 'c')
        else: kind='c' if cin>=cout else 'li'
        if s=='`' : kind='c'
        out.append(kind); inside=st
    return out
res=[]
for d in sorted(glob.glob(f'{S}/repo/l*-lisaac')):
    name=d.rsplit('/',1)[1].replace('-lisaac','')
    c=li=0; odd=[]
    for f in sorted(glob.glob(d+'/*.li')):
        t=open(f,encoding='utf-8').read()
        if t.count('`')%2: odd.append(f)
        k=classify(t); c+=k.count('c'); li+=k.count('li')
    res.append({"repo":name,"c":c,"lisaac":li,"odd":odd})
for r in sorted(res,key=lambda r:-r['c']/(r['c']+r['lisaac'])):
    print(f"{r['repo']:12s} C={r['c']:4d} Lisaac={r['lisaac']:4d}  {100*r['c']/(r['c']+r['lisaac']):5.1f}% C  {r['odd']}")
json.dump(res,open(f'{S}/work/composition.json','w'))
