"""Check new project metadata without echoing private commit text."""
import json
import re
import sys
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location("catalog", ROOT / "tools/queue.py")
catalog = module_from_spec(spec)
spec.loader.exec_module(catalog)
BAD = re.compile(r"(?im)^\s*(?:co[- ]?author(?:ed|ized)?[- ]by\s*:|generated (?:with|by)\s+.*(?:claude|codex|opencode))")


def test():
    catalog.validate()
    rows = catalog.ROWS
    records = [{"state": "open", "title": f"[{k}] {t}"} for k, t, _ in rows[:27]]
    assert len(catalog.plan([])[1]) == 27
    assert not catalog.plan(records)[1]
    records[0]["state"] = "closed"
    assert catalog.plan(records)[1] == [rows[27]]
    assert catalog.plan(records + [{"pull_request": {}}])[0] == 26
    assert not catalog.plan(records + [{"state": "open", "title": "New report"}]*2)[1]
    assert BAD.search("feat: new\n\nCo-Authored-By: example")
    assert BAD.search("co-authorized-by: example")
    assert not BAD.search("fix: update CLI")
    settings = json.loads((ROOT/".claude/settings.json").read_text())
    assert settings["attribution"] == {"commit": "", "pr": ""}
    print("Queue and attribution checks passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        test()
    elif sys.argv[1:] == ["--message"]:
        if BAD.search(sys.stdin.read()):
            raise SystemExit("Remove automated signatures and co-author trailers.")
    else:
        raise SystemExit("Choose --self-test or --message")
