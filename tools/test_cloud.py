import json
from pathlib import Path
from measure import analyze, compare
from select_task import pick
from tempfile import TemporaryDirectory
import subprocess, sys
root=Path(__file__).resolve().parents[1]
rows=json.loads((root/"tools/backlog.json").read_text())
issues=[dict(number=i,title=f"[{k}] {t}",assignees=[],labels=[]) for i,(k,t,_) in enumerate(rows,1)]
assert pick(rows,issues,[])[0]==1
assert pick(rows,issues,[dict(title="Refs #1",body="")])[0]==2
issues[0]["assignees"]=[1]
assert pick(rows,issues,[])[0]==2
assert compare([0]*5,[1]*5) is None
a=[[dict(rps=x,cli_ms=x)]*5 for x in [100,70]]
assert analyze(a)["rps"][-1]=="repeat" and analyze(a)["cli_ms"][-1]=="ok"
with TemporaryDirectory() as tmp:
    subprocess.run([sys.executable,str(root/"tools/measure.py"),"--base",str(root),"--out",tmp,"--suite","weekly"],cwd=root,check=True,stdout=subprocess.PIPE)
    assert (Path(tmp)/"summary.md").exists()
print("Cloud selection and benchmark checks passed")
