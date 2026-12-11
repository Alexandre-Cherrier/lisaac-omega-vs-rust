import subprocess, time, statistics, re, sys, os
S=sys.argv[1]; N=int(sys.argv[2])
R=f"{S}/work/rsbench/target/release"; B=f"{S}/work/b"; D=f"{S}/work/data"; LL=f"{S}/work/llama"
# (group, label, cmd, cwd, regex for internal time in ms or None -> wall clock)
T=[
 ("sort","Lisaac lsort (radix, 8 threads)",[f"{B}/lsort-lisaac/lsort"],None,r"([\d.]+) ms"),
 ("sort","Rust radix (same algo, 8 threads)",[f"{R}/rsort","radix"],None,r"([\d.]+) ms"),
 ("sort","C++ radix (same algo, 8 threads)",[f"{S}/work/ref/sort_ref","radix"],None,r"([\d.]+) ms"),
 ("sort","Rust sort_unstable (1 thread)",[f"{R}/rsort","std"],None,r"([\d.]+) ms"),
 ("sort","NumPy np.sort (1 thread)",[f"{S}/tools/venv/bin/python","-I",f"{S}/work/ref/py_npsort.py"],None,r"([\d.]+) ms"),
 ("csv","Lisaac lcsv (8 workers)",[f"{B}/lcsv-lisaac/lcsv",f"{D}/test.csv","3"],None,None),
 ("csv","Rust rcsv (same algo, 8 threads)",[f"{R}/rcsv",f"{D}/test.csv","3","8"],None,None),
 ("csv","Lisaac lcsv (pinned to 1 core)",["taskset","-c","2",f"{B}/lcsv-lisaac/lcsv",f"{D}/test.csv","3"],None,None),
 ("csv","Rust rcsv (same algo, 1 thread)",[f"{R}/rcsv",f"{D}/test.csv","3","1"],None,None),
 ("json","Lisaac ljson (validator)",[f"{B}/ljson-lisaac/ljson",f"{D}/test.json"],None,None),
 ("json","Rust rjson (same validator)",[f"{R}/rjson",f"{D}/test.json"],None,None),
 ("json","Rust serde_json (full DOM)",[f"{R}/rjson",f"{D}/test.json","serde"],None,None),
 ("ray","Lisaac lray (8 workers, fast-math)",[f"{B}/lray-lisaac/lray"],f"{B}/lray-lisaac",None),
 ("ray","Rust rray (8 threads, no fast-math)",[f"{R}/rray","8"],f"{S}/work/rsbench",None),
 ("ray","Lisaac lray (pinned to 1 core)",["taskset","-c","2",f"{B}/lray-lisaac/lray"],f"{B}/lray-lisaac",None),
 ("ray","Rust rray (1 thread)",[f"{R}/rray","1"],f"{S}/work/rsbench",None),
 ("ray","Lisaac lray sans fast-math (8 workers)",[f"{B}/nofm/lray"],f"{B}/nofm",None),
 ("ray","Lisaac lray sans fast-math (1 coeur)",["taskset","-c","2",f"{B}/nofm/lray"],f"{B}/nofm",None),
 ("llama","Lisaac lllama (AVX2 intrinsics)",[f"{B}/lllama-lisaac/lllama","stories15M.bin","tokenizer.bin","200"],LL,r"in ([\d.]+) ms"),
 ("llama","Rust rllama (safe Rust, no intrinsics)",[f"{R}/rllama","stories15M.bin","tokenizer.bin","200"],LL,r"in ([\d.]+) ms"),
]
SLOW=[("csv","Python csv.reader",["python3","-I",f"{S}/work/ref/py_csv.py",f"{D}/test.csv"],None,None),
      ("json","Python json.load",["python3","-I",f"{S}/work/ref/py_json.py",f"{D}/test.json"],None,None)]
if os.path.exists(f"{LL}/run_c"):
    T.append(("llama","C llama2.c run.c (1 thread)",[f"{LL}/run_c","stories15M.bin","-z","tokenizer.bin","-t","0","-n","201"],LL,None))
res={t[1]:[] for t in T+SLOW}
for i in range(N+1):
    for g,l,cmd,cwd,rx in T:
        t=time.perf_counter(); r=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True,errors="replace"); w=(time.perf_counter()-t)*1000
        if r.returncode: print("FAIL",l,r.stderr[:200]); continue
        v=float(re.search(rx,r.stdout).group(1)) if rx else w
        if i: res[l].append(v)
for i in range(4):
    for g,l,cmd,cwd,rx in SLOW:
        t=time.perf_counter(); r=subprocess.run(cmd,cwd=cwd,capture_output=True); w=(time.perf_counter()-t)*1000
        if i: res[l].append(w)
T+=SLOW
import json
json.dump({"tests":[{"group":g,"label":l,"internal":bool(rx),"samples":res[l]} for g,l,cmd,cwd,rx in T]},open(f"{S}/work/results.json","w"),indent=1)
prev=None
for g,l,cmd,cwd,rx in T:
    if g!=prev: print(f"--- {g}"); prev=g
    v=res[l]; print(f"{l:42s} median {statistics.median(v):8.1f} ms  min {min(v):8.1f}  max {max(v):8.1f}  ({'interne' if rx else 'processus entier'})")
