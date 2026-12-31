"""Build a submission archive from the public project files, never the environment."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
PATTERNS = [
    ".gitignore", "README.md", "requirements.txt", "agents.py", "bus.py", "main.py",
    "with_model.py", "make_zip.py", "servers/*.py", "tests/*.py", "wso2/*.xml",
    "docs/*.pdf", "evidence/ei.txt", "evidence/mi.txt", "evidence/llm.json",
    "evidence/no-capacity.json", "evidence/tests.txt", "evidence/repositories.json",
]


def build():
    out = ROOT / "SOA-final.zip"
    paths = sorted({p for pattern in PATTERNS for p in ROOT.glob(pattern)
                    if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT)})
    if len(paths) < 15:
        raise SystemExit("Missing project files. Check the extracted folder.")
    with ZipFile(out, "w", compression=ZIP_DEFLATED) as z:
        for path in paths:
            z.write(path, "study-room/" + path.relative_to(ROOT).as_posix())
    with ZipFile(out) as z:
        if z.testzip() is not None:
            raise SystemExit("Archive check failed")
    print(f"{len(paths)} files -> {out}")


if __name__ == "__main__":
    build()
