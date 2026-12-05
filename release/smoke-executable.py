"""Verify a native executable using an isolated PATH and project directory."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]


def serve(binary, project, env, *args):
    return subprocess.Popen(
        [str(binary), *args, str(project), "--port", "0", "--no-open"],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    binary = parser.parse_args().executable.resolve()
    with TemporaryDirectory() as temporary:
        project = Path(temporary)
        env = {**os.environ, "PATH": str(project / "empty-path")}
        output = subprocess.check_output([str(binary), "--version"], env=env, text=True)
        assert re.fullmatch(r"execution-plan \d+\.\d+\.\d+\n", output), output
        server = serve(binary, project, env, "init")
        try:
            url = server.stdout.readline().strip().removeprefix("Open ").rstrip("/")
            assert url.startswith("http://127.0.0.1:"), url
            with urlopen(url, timeout=10) as response:
                assert b"Set up your plan" in response.read()
            subprocess.run(
                [str(binary), "init", str(project), "--outline",
                 str(ROOT / "examples/community-garden.json"), "--no-serve"],
                env=env, check=True, timeout=30,
            )
            assert (project / ".agents/skills/project-breakdown/SKILL.md").is_file()
            for path, marker in (
                ("/", b"dependency-graph.js"), ("/dependency-graph.css", b".masthead"),
                ("/dependency-graph.js", b"buildBoard"),
            ):
                asset = project / (path.lstrip("/") or "dependency-graph.html")
                original = asset.read_bytes()
                assert marker in original, asset
                edited = original + b"\n<!-- Local edit -->" if path == "/" else original + b"\n/* Local edit */"
                asset.write_bytes(edited)
                with urlopen(url + path, timeout=10) as response:
                    assert response.read() == edited, path
            with urlopen(url + "/api/plan", timeout=10) as response:
                saved = json.load(response)
            assert saved["format"] == "repository" and len(saved["tasks"]) == 5
        finally:
            server.terminate()
            _, errors = server.communicate(timeout=10)
            if server.returncode not in (-15, 0):
                print(errors)
    print("Verified CLI version, skill installation, setup transition, board assets, and persisted plan.")


if __name__ == "__main__":
    main()
