"""Paired comparisons. Only run trusted commands on isolated, disposable runners."""
import argparse, json, os, platform, statistics, subprocess, sys, time
from pathlib import Path

POLICY = json.loads((Path(__file__).resolve().parents[1]/"benchmarks/policy.json").read_text())
def sample(root, suite):
    root = Path(root).resolve()
    adapter = root/"benchmarks/run.py"
    if adapter.is_file():
        raw = subprocess.check_output([sys.executable,str(adapter),suite],cwd=root,timeout=180)
        values = json.loads(raw)
        if any(k not in POLICY or type(v) not in (float,int) or not 0 < v < 1e15 for k,v in values.items()):
            raise ValueError("Invalid measurements")
        return values
    if not (root/"tools/queue.py").exists():
        return {}
    start = time.perf_counter()
    subprocess.run([sys.executable,"tools/queue.py"],cwd=root,check=True,stdout=subprocess.DEVNULL,timeout=10)
    return {"cli_ms":(time.perf_counter()-start)*1000}

def compare(a,b):
    if not a or not b or min(len(a),len(b)) < 3 or min(a+b)<=0:
        return None
    x,y=statistics.median(a),statistics.median(b)
    noise=max(statistics.median(abs(t-m)/m for t in s) for s,m in [(a,x),(b,y)])
    return x,y,(y/x-1)*100,noise*100

def paired(base, head, suite,n):
    batches=[[],[]]
    for i in range(n+1):
        for pos in ([0,1] if i%2 else [1,0]):
            data=sample((base,head)[pos],suite)
            if i: batches[pos].append(data)
    return batches

def analyze(batches):
    rows={}
    for key,limit in POLICY.items():
        data=compare(*[[v[key] for v in batch if key in v] for batch in batches])
        if data is None: continue
        x,y,d,noise=data
        loss=-d if key=="rps" else d
        verdict="noisy" if 3*noise>=limit else ("repeat" if loss>=limit else "ok")
        rows[key]=[x,y,d,verdict]
    return rows

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base",required=True)
    p.add_argument("--suite",choices=["smoke","nightly","weekly"],default="smoke")
    p.add_argument("--out",default="results")
    args=p.parse_args()
    dest=Path(args.out);dest.mkdir(exist_ok=True)
    n=5 if args.suite=="smoke" else 9
    batches=paired(args.base,".",args.suite,n)
    rows=analyze(batches)
    repeats=[]
    if any(v[-1]=="repeat" for v in rows.values()):
        repeats=paired(args.base,".",args.suite,n)
        second=analyze(repeats)
        for key,v in rows.items():
            if v[-1]=="repeat":
                v[-1]="investigate" if second.get(key,[None])[-1]=="repeat" else "inconclusive"
    product=Path("benchmarks/run.py").exists()
    same=product==(Path(args.base)/"benchmarks/run.py").exists()
    if not same: rows={}
    report=["## Paired measurements", "", "Product adapter" if product else "Bootstrap only. Python queue startup, not Blood performance.",
            "","| Metric | Base | Head | Change | Signal |","|---|---:|---:|---:|---|"]
    for k,(x,y,d,status) in rows.items():
        report.append(f"| {k} | {x:.3f} | {y:.3f} | {d:+.2f}% | {status} |")
    if not rows:report.append("No comparable baseline.")
    report+=["",f"Pairs per round: {n}. Advisory results. See raw measurements for repeated rounds.",
             "Unavailable metrics: "+", ".join(k for k in POLICY if k not in rows)]
    if args.suite=="weekly":
        records=Path("benchmarks/trials.json")
        if records.exists():
            trials=json.loads(records.read_text())
            for group in ("blood-boot","moskito","raw-blood","spring-boot"):
                items=[t for t in trials if t["framework"]==group]
                if not items:continue
                assert all(type(t['success'])==bool and type(t['tokens'])==int and t['tokens']>=0 for t in items)
                successes=sum(t['success'] for t in items)
                cost=sum(t['tokens'] for t in items)/successes if successes else None
                report.append(f"\n{group} — {successes}/{len(items)} accepted. Tokens per success: {cost}.")
        else:report.append("\nAgent trials pending. No authorized trial dataset.")
    output="\n".join(report)+"\n"
    (dest/"summary.md").write_text(output)
    (dest/"data.json").write_text(json.dumps(dict(product=product,suite=args.suite,sha=os.getenv("GITHUB_SHA"),base=os.getenv("BASE"),arch=platform.machine(),rounds=[batches,repeats],metrics=rows),indent=2))
    print(output)
if __name__=="__main__":main()
