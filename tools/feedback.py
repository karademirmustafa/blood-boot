"""Only on trusted main. Keep one active signal per metric."""
import json,os,subprocess
from pathlib import Path
def gh(*args):
    return subprocess.check_output(["gh",*args],text=True).strip()
def main():
    if os.getenv("GITHUB_REF")!="refs/heads/main":raise SystemExit("Expected main")
    data=json.loads(Path("results/data.json").read_text())
    if not data.get("product"):return
    url=os.environ["GITHUB_SERVER_URL"]+"/"+os.environ["GITHUB_REPOSITORY"]+"/actions/runs/"+os.environ["GITHUB_RUN_ID"]
    for k,(base,candidate,delta,state) in data["metrics"].items():
        title=f"[benchmark] Investigate {k}"
        issues=json.loads(gh("issue","list","--state","open","--limit","500","--json","number,title"))
        existing=next((i["number"] for i in issues if i["title"]==title),None)
        if state=="investigate":
            message=f"Repeated advisory signal on {data['sha']}. {k}: {base:.3f} → {candidate:.3f} ({delta:+.2f}%). Review matched samples before concluding a regression. {url}"
            if existing:gh("issue","comment",str(existing),"--body",message)
            else:gh("issue","create","--title",title,"--body",message)
        elif existing and state=="ok":
            gh("issue","comment",str(existing),"--body",f"Within threshold in this run. Verify against the original healthy baseline before closure. {url}")
if __name__=="__main__":main()
