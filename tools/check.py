"""Check new project metadata without echoing private commit text."""
import io
import json
import os
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from importlib.util import spec_from_file_location, module_from_spec

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location("catalog", ROOT / "tools/queue.py")
catalog = module_from_spec(spec)
spec.loader.exec_module(catalog)
BAD = re.compile(r"(?im)^\s*(?:co[- ]?author(?:ed|ized)?[- ]by\s*:|generated (?:with|by)\s+.*(?:claude|codex|opencode))")


def test_stale_listing():
    """Seed each entry once even when GitHub never lists the new issues."""
    created = []

    def fake_api(path, payload=None):
        if payload is not None:
            created.append(payload["title"])
            return {"number": len(created), "state": "open", **payload}
        if "/issues?" in path:
            return []
        return {"full_name": "owner/blood-boot", "has_issues": True, "archived": False, "private": True}

    env = {"GITHUB_REPOSITORY": "owner/blood-boot", "BLOOD_BOOT_QUEUE_ENABLED": "true"}
    with patch.multiple(catalog, api=fake_api, PAUSE=0), patch.dict(os.environ, env), redirect_stdout(io.StringIO()):
        catalog.main("--apply")
    assert created == [f"[{k}] {t}" for k, t, _ in catalog.ROWS[:catalog.TARGET]]


def test():
    catalog.validate()
    test_stale_listing()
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
