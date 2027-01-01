"""Select tasks from the checked-in catalog only, never from arbitrary issue text."""
import json, os, re, subprocess
from pathlib import Path

def pick(tasks, issues, prs):
    busy=set()
    for pr in prs:
        busy.update(int(x) for x in re.findall(r"#(\d+)",pr["title"]+" "+(pr["body"] or "")))
    for key,title,accept in tasks:
        for issue in issues:
            if issue["title"]!=f"[{key}] {title}" or issue["number"] in busy:continue
            if issue["assignees"] or any(l["name"] in ("status:blocked","status:in-progress","status:review") for l in issue["labels"]):continue
            return issue["number"],title,accept

def query(kind,fields):
    return json.loads(subprocess.check_output(["gh",kind,"list","--limit","500","--state","open","--json",fields]))

if __name__=="__main__":
    prs=query("pr","title,body,headRefName")
    if sum(p["headRefName"].startswith("claude/issue-") for p in prs)>=3:
        raise SystemExit("Three drafts await review. Resolve open work before starting more.")
    task=pick(json.loads(Path("tools/backlog.json").read_text()),query("issue","number,title,labels,assignees"),prs)
    if not task:raise SystemExit("No eligible task. Check the queue.")
    n,title,accept=task
    Path(os.environ["RUNNER_TEMP"],"task.txt").write_text(
        "Read AGENTS.md and docs/OPERATIONS.md. This is a single bounded cloud run. "
        "Only edit product sources, experiments, examples, tests or docs. No git changes, publishing, external calls, secrets, new tools or workflows. "
        "Work on one small part of the following task and include a test or reproducible verification. Never fabricate outcomes. "
        "Leave unsupported changes pending. Task: "+title+". "+accept)
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:print(f"number={int(n)}",file=f)
