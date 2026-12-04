"""Build the native Execution Plan executable in the supplied output directory."""

import argparse
import os
from pathlib import Path
import platform
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
ASSETS = (
    "dependency-graph.html", "dependency-graph.css", "dependency-graph.js",
    "setup.html", "LICENSE", "THIRD-PARTY-NOTICES",
    "skills/project-breakdown/SKILL.md",
)
PLATFORMS = {("Darwin", "arm64"), ("Darwin", "x86_64"), ("Linux", "x86_64")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    host = (platform.system(), platform.machine())
    if host not in PLATFORMS:
        parser.error(f"Unsupported release host: {' '.join(host)}")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    build = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
        "--name", "execution-plan", "--distpath", str(output),
        "--workpath", str(output / "work"), "--specpath", str(output / "work"),
    ]
    for asset in ASSETS:
        build.extend(["--add-data", f"{ROOT / asset}:{Path(asset).parent}"])
    identity = os.environ.get("EXECUTION_PLAN_CODESIGN_IDENTITY")
    if identity and host[0] == "Darwin":
        build.extend(["--codesign-identity", identity])
    subprocess.run([*build, str(ROOT / "execution_plan_cli.py")], check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
