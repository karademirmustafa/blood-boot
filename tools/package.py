"""Build a reproducible draft source kit from approved tracked files."""
import json,hashlib,re,subprocess,zipfile
from pathlib import Path
v=Path("version.txt").read_text().strip()
if not re.fullmatch(r"\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?",v) or json.loads(Path(".release-please-manifest.json").read_text())["."]!=v:
    raise SystemExit("Version mismatch")
if subprocess.check_output(["git","status","--porcelain","--untracked-files=no"]):
    raise SystemExit("Use a clean commit")
out=Path("dist")
out.mkdir(exist_ok=True)
name="blood-boot-"+v+"-source"
archive=out/(name+".zip")
with zipfile.ZipFile(archive,"w") as z:
    for path in sorted(subprocess.check_output(["git","ls-files","-z"]).decode().split("\0")):
        if not path or path.startswith((".","results/","dist/")) or any(p.startswith(".") for p in Path(path).parts):continue
        f=Path(path)
        if f.is_symlink() or not f.is_file() or f.suffix in (".key",".pem",".p12"):raise SystemExit("Unexpected file")
        z.writestr(zipfile.ZipInfo(name+"/"+path),f.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
(out/"SHA256SUMS").write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+"  "+archive.name+"\n")
print(archive)
