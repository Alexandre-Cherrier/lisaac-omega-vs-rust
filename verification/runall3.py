"""Benchmarks of the pure-Lisaac rewrite against the original (hidden C) versions and Rust.
usage: runall3.py <scratchpad> <runs>   -> prints medians, writes <scratchpad>/work/results_pure.json"""
import subprocess, time, statistics, re, sys, json, os
S = sys.argv[1]; N = int(sys.argv[2])
R = f"{S}/work/rsbench/target/release"; B = f"{S}/work/b"; D = f"{S}/work/data"; LL = f"{S}/work/llama"
PU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lisaac_pur")
CSV, JS = f"{D}/test.csv", f"{D}/test.json"
T = [
 ("sort", "Lisaac pur psort (8 workers)", [f"{PU}/psort/psort"], None, r"([\d.]+) ms"),
 ("sort", "Lisaac + C lsort (8 workers)", [f"{B}/lsort-lisaac/lsort"], None, r"([\d.]+) ms"),
 ("sort", "Rust radix (8 threads)", [f"{R}/rsort", "radix"], None, r"([\d.]+) ms"),
 ("sort", "C++ radix (8 threads)", [f"{S}/work/ref/sort_ref", "radix"], None, r"([\d.]+) ms"),
 ("csv", "Lisaac pur pcsv (8 workers)", [f"{PU}/pcsv/pcsv", CSV, "3"], None, None),
 ("csv", "Lisaac + C lcsv (8 workers)", [f"{B}/lcsv-lisaac/lcsv", CSV, "3"], None, None),
 ("csv", "Rust octet par octet (8 threads)", [f"{R}/rcsv", CSV, "3", "8", "plain"], None, None),
 ("csv", "Rust memchr (8 threads)", [f"{R}/rcsv", CSV, "3", "8"], None, None),
 ("csv", "Lisaac pur pcsv (1 worker)", [f"{PU}/pcsv/pcsv", CSV, "3", "1"], None, None),
 ("csv", "Rust octet par octet (1 thread)", [f"{R}/rcsv", CSV, "3", "1", "plain"], None, None),
 ("json", "Lisaac pur pjson", [f"{PU}/pjson/pjson", JS], None, None),
 ("json", "Lisaac + C ljson (AVX2)", [f"{B}/ljson-lisaac/ljson", JS], None, None),
 ("json", "Rust sans intrinseques", [f"{R}/rjson", JS, "scalar"], None, None),
 ("json", "Rust AVX2", [f"{R}/rjson", JS], None, None),
 ("ray", "Lisaac pur pray (8 workers)", [f"{PU}/pray/pray"], f"{PU}/pray", None),
 ("ray", "Lisaac + C lray (8 workers, fast-math)", [f"{B}/lray-lisaac/lray"], f"{B}/lray-lisaac", None),
 ("ray", "Lisaac + C lray (8 workers, sans fast-math)", [f"{B}/nofm/lray"], f"{B}/nofm", None),
 ("ray", "Rust rray (8 threads)", [f"{R}/rray", "8"], f"{S}/work/rsbench", None),
 ("ray", "Lisaac pur pray (1 worker)", [f"{PU}/pray/pray", "1"], f"{PU}/pray", None),
 ("ray", "Rust rray (1 thread)", [f"{R}/rray", "1"], f"{S}/work/rsbench", None),
 ("llama", "Lisaac pur pllama", [f"{PU}/pllama/pllama", "stories15M.bin", "tokenizer.bin", "200"], LL, r"in ([\d.]+) ms"),
 ("llama", "Lisaac + C lllama (AVX2, fast-math)", [f"{B}/lllama-lisaac/lllama", "stories15M.bin", "tokenizer.bin", "200"], LL, r"in ([\d.]+) ms"),
 ("llama", "Rust rllama", [f"{R}/rllama", "stories15M.bin", "tokenizer.bin", "200"], LL, r"in ([\d.]+) ms"),
 ("llama", "C llama2.c", [f"{LL}/run_c", "stories15M.bin", "-z", "tokenizer.bin", "-t", "0", "-n", "201"], LL, None),
]
res = {t[1]: [] for t in T}
for i in range(N + 1):
    for g, l, cmd, cwd, rx in T:
        t = time.perf_counter(); r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace"); w = (time.perf_counter() - t) * 1000
        if r.returncode: print("FAIL", l, r.stderr[:200]); continue
        v = float(re.search(rx, r.stdout).group(1)) if rx else w
        if i: res[l].append(v)
prev = None
for g, l, cmd, cwd, rx in T:
    if g != prev: print(f"--- {g}"); prev = g
    v = res[l]; print(f"{l:46s} median {statistics.median(v):8.1f} ms  min {min(v):8.1f}  max {max(v):8.1f}")
json.dump({"tests": [{"group": g, "label": l, "internal": bool(rx), "samples": res[l]} for g, l, cmd, cwd, rx in T]},
          open(f"{S}/work/results_pure.json", "w"), indent=1)
