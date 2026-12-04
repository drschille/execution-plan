"""Create release archives and their SHA-256 manifest."""

import argparse
import gzip
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tarfile


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATHS = (
    ".github/workflows/execution-plan-binaries.yml", ".gitignore", "LICENSE",
    "README.md", "THIRD-PARTY-NOTICES", "dependency-graph.css",
    "dependency-graph.html", "dependency-graph.js", "dependency_plan.py",
    "examples", "execution_plan_cli.py", "initialize.py", "release",
    "repository_plan.py", "serve.py", "setup.html", "skills",
    "test_dependency_plan.py", "test_execution_plan_cli.py", "test_initialize.py",
    "test_repository_plan.py", "test_serve_dependency_graph.py",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("linux_executable", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    version = subprocess.check_output(
        [sys.executable, str(ROOT / "execution_plan_cli.py"), "--version"], text=True
    ).strip().removeprefix("execution-plan ")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        parser.error("The CLI version is invalid.")
    with args.linux_executable.open("rb") as binary:
        header = binary.read(20)
    if header[:6] != b"\x7fELF\x02\x01" or header[18:20] != b"\x3e\x00":
        parser.error("Expected a Linux x86-64 executable.")
    args.output.mkdir(parents=True, exist_ok=True)
    prefix = f"execution-plan-{version}"
    source = args.output / f"{prefix}-source.tar.gz"
    files = subprocess.check_output(
        ["git", "archive", "--format=tar", f"--prefix={prefix}/", "HEAD", "--", *SOURCE_PATHS], cwd=ROOT,
    )
    source.write_bytes(gzip.compress(files, mtime=0))
    linux = args.output / f"{prefix}-linux-x86_64.tar.gz"
    with tarfile.open(linux, "w:gz") as archive:
        archive.add(args.linux_executable, arcname=f"{prefix}/execution-plan")
        for name in ("LICENSE", "THIRD-PARTY-NOTICES"):
            archive.add(ROOT / name, arcname=f"{prefix}/{name}")
    manifest = args.output / "SHA256SUMS"
    manifest.write_text("".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in (linux, source)
    ), encoding="utf-8")
    print(manifest)


if __name__ == "__main__":
    main()
