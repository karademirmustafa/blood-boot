"""Reconcile a private repository's issue queue. Offline by default."""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

TARGET = 27
PAUSE = 3  # GitHub limits rapid content creation.
ROWS = json.loads(Path(__file__).with_name("backlog.json").read_text(encoding="utf-8"))


def validate():
    keys = [row[0] for row in ROWS]
    if len(keys) < TARGET or len(keys) != len(set(keys)):
        raise ValueError("Insufficient or duplicate task keys")
    for key, title, check in ROWS:
        if not re.fullmatch(r"BB-\d{3}", key) or not title.strip() or not check.strip():
            raise ValueError("Invalid task")


def plan(items):
    issues = [item for item in items if "pull_request" not in item]
    count = sum(item["state"] == "open" for item in issues)
    used = set()
    titles = set()
    for item in issues:
        title = item["title"].strip()
        titles.add(title.casefold())
        match = re.match(r"^\[(BB-\d+)\]", title)
        if match:
            used.add(match[1])
        used.update(re.findall(r"<!-- queue:(BB-\d+) -->", item.get("body") or ""))
    free = [row for row in ROWS if row[0] not in used and row[1].casefold() not in titles]
    return count, free[:max(0, TARGET-count)], len(free)


def api(path, payload=None):
    args = ["gh", "api", "--hostname", "github.com", path]
    if payload is not None:
        args += ["--method", "POST", "--input", "-"]
    result = subprocess.run(args, input=json.dumps(payload) if payload else None,
                            text=True, capture_output=True)
    if result.returncode:
        raise SystemExit(f"GitHub request failed: {result.stderr.strip()}\nCheck the open issues before retrying.")
    return json.loads(result.stdout)


def fetch(base):
    items = []
    page = 1
    while True:
        batch = api(f"{base}/issues?state=all&sort=created&direction=asc&per_page=100&page={page}")
        items.extend(batch)
        if len(batch) < 100:
            return items
        page += 1


def main(mode):
    validate()
    if mode == "--offline":
        print(f"Offline catalog OK: {TARGET} initial, {len(ROWS)-TARGET} reserve")
        return
    if mode not in ("--preview", "--apply"):
        raise SystemExit("Use --offline, --preview or --apply")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/blood-boot", repo, re.I):
        raise SystemExit("Expected owner/blood-boot")
    base = "repos/" + repo
    info = api(base)
    if info["full_name"].casefold() != repo.casefold() or not info["has_issues"] or info["archived"]:
        raise SystemExit("Repository mismatch or issues unavailable")
    if mode == "--apply" and (os.getenv("BLOOD_BOOT_QUEUE_ENABLED") != "true" or
                              (not info["private"] and os.getenv("ALLOW_PUBLIC_QUEUE") != "true")):
        raise SystemExit("Queue not authorized for this repository visibility")
    # Listings can lag behind writes.
    known = {}
    for _ in range(TARGET + 1):
        known.update((item["number"], item) for item in fetch(base))
        count, pending, remaining = plan(known.values())
        print(f"Open {count}/{TARGET} | eligible {remaining} | proposed {len(pending)}")
        if mode == "--preview":
            for key, title, _ in pending:
                print(key, title)
            return
        if not pending:
            if remaining < 8:
                print("::warning::Replenish the reviewed engineering backlog.")
            if count < TARGET:
                raise SystemExit("Queue needs more approved work")
            if count > TARGET:
                print("::warning::Additional reports preserved. Seeding paused.")
            return
        key, title, check = pending[0]
        body = (f"<!-- queue:{key} -->\n## Outcome\n\n{check}\n\n"
                "## Acceptance\n\n- [ ] Reproduce and record evidence for the outcome above.\n"
                "- [ ] Check dependencies and document test or experiment results.\n"
                "- [ ] Link the reviewed change or decision and any measured impact.\n\n"
                "Keep this task scoped to the named outcome. Follow docs/OPERATIONS.md.")
        created = api(base + "/issues", {"title": f"[{key}] {title}", "body": body})
        known[created["number"]] = created
        print("Created", key, created["number"], flush=True)
        time.sleep(PAUSE)
    raise SystemExit("Concurrent changes detected. Reconcile again later.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "--offline")
