"""Check that links in the documentation lead to files and headings of this repository. Links to other sites are not opened."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(<?([^)\s>]+)")
# The skill is installed elsewhere, so it links to this repository by address.
OWN = re.compile(r"https://github\.com/karademirmustafa/blood-boot/(?:blob|tree)/main/?")


def prose(text):
    """Without code, where brackets are not links."""
    return re.sub(r"`[^`\n]*`", "", re.sub(r"^(`{3,}).*?^\1`*\s*?$", "", text, flags=re.M | re.S))


def anchors(text):
    """The names GitHub gives to headings."""
    seen, names = {}, set()
    for heading in re.findall(r"^#{1,6} +(.+?)\s*#*$", re.sub(r"^(`{3,}).*?^\1`*\s*?$", "", text, flags=re.M | re.S), re.M):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        name = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        count = seen[name] = seen.get(name, -1) + 1
        names.add(f"{name}-{count}" if count else name)
    return names


def broken(root, files):
    for file in files:
        for link in LINK.findall(prose((root / file).read_text(encoding="utf-8"))):
            own = OWN.match(link)
            if not own and re.match(r"[a-z][a-z0-9+.-]*:", link, re.I):
                continue
            path, _, anchor = (link[own.end():] if own else link).partition("#")
            base = root if own or path.startswith("/") else (root / file).parent
            target = (base / unquote(path).lstrip("/")).resolve() if path else root if own else root / file
            page = target / "README.md" if target.is_dir() else target
            if not target.exists() or target != root and root not in target.parents:
                yield f"{file}: {link} does not exist"
            elif anchor and page.suffix == ".md" and (not page.exists() or unquote(anchor) not in anchors(page.read_text(encoding="utf-8"))):
                yield f"{file}: {link} has no such heading"


def self_test():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary).resolve()
        (root / "docs").mkdir()
        (root / "docs/b.md").write_text("# One `two`, three!\n## Same\n## Same\n```sh\n# not a heading\n```\n")
        good = "[a](docs/b.md#one-two-three) [b](docs/b.md#same-1) [c](#top) [![d](docs)](docs) [e](https://example.com/x) `[f](gone)`\n"
        own = "https://github.com/karademirmustafa/blood-boot/blob/main/"
        (root / "a.md").write_text(f"# Top\n{good}```\n[g](gone)\n```\n[h]({own}docs/b.md#same)\n")
        assert list(broken(root, ["a.md", "docs/b.md"])) == []
        wrong = ["gone.md", "docs/b.md#not-a-heading", "#nowhere", "../outside.md", own + "gone.md", own + "docs/b.md#gone"]
        (root / "a.md").write_text("# Top\n" + "\n".join(f"[![x](docs)]({link})" for link in wrong))
        found = list(broken(root, ["a.md"]))
        assert [line.split()[1] for line in found] == wrong, found


if __name__ == "__main__":
    self_test()
    listed = subprocess.run(["git", "ls-files", "-z", "*.md"], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    problems = list(broken(ROOT, listed.split("\0")[:-1]))
    if problems:
        sys.exit("\n".join(problems))
    print("Documentation links passed")
