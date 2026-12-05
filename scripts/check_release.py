"""Release checks run by Gearu against an isolated candidate checkout.

Builds the distributions, validates their metadata, runs the test suite against
the built wheel with published dependencies only, and smoke-tests fresh wheel and
sdist installations outside the checkout.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import zipfile

BUILD_PYTHON = "3.12"
PYTHONS = ('3.12', '3.13', '3.14')
TEST_REQUIREMENTS = ['pytest>=8,<10']
SMOKE = r"""
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof
source = (
    "from pyrolyze.api import UIElement, call_native, pyrolyze\n"
    "@pyrolyze\n"
    "def label(text):\n"
    "    call_native(UIElement)(kind='label', props={'text': text})\n"
)
namespace = load_transformed_namespace(source, module_name="release_smoke", filename="release_smoke.py")
ctx = RenderContext()
ctx.mount(lambda: namespace["label"]._pyrolyze_meta._func(ctx, dirtyof(), "hi"))
(element,) = ctx.committed_ui()
assert element.kind == "label" and element.props["text"] == "hi"
"""


ROOT = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
DIST = ROOT / "build" / "release" / PROJECT["version"]


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", QT_QPA_PLATFORM="offscreen")
    env.pop("PYTHONPATH", None)
    env.pop("VIRTUAL_ENV", None)
    print("Running:", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def uv_run(python: str, requirements: list[str]) -> list[str]:
    """A fresh environment with published dependencies only (never sibling sources)."""
    command = ["uv", "run", "--isolated", "--no-project", "--no-sources", "--python", python]
    for links in filter(None, os.environ.get("RELEASE_CHECK_FIND_LINKS", "").split(os.pathsep)):
        command += ["--find-links", links]  # local pre-release validation only
    for requirement in requirements:
        command += ["--with", requirement]
    return command + ["python"]


def artifact(pattern: str) -> str:
    matches = sorted(DIST.glob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"expected one {pattern} in {DIST}, found {matches}")
    return str(matches[0])


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    run(uv_run(BUILD_PYTHON, ["build==1.6.1"]) + ["-m", "build", "--outdir", str(DIST)])
    wheel, sdist = artifact("*.whl"), artifact("*.tar.gz")
    with zipfile.ZipFile(wheel) as archive:
        if "pyrolyze/py.typed" not in archive.namelist():
            raise SystemExit(f"{wheel} does not ship the pyrolyze/py.typed marker")
    run(uv_run(BUILD_PYTHON, ["twine==7.0.0"]) + ["-m", "twine", "check", "--strict", wheel, sdist])
    for python in PYTHONS:
        run(uv_run(python, [wheel, *TEST_REQUIREMENTS]) + ["-m", "pytest", "-q", "-p", "no:cacheprovider"])
    with tempfile.TemporaryDirectory() as outside:
        for distribution in (wheel, sdist):
            run(uv_run(BUILD_PYTHON, [distribution]) + ["-I", "-c", SMOKE], cwd=Path(outside))
    print(f"{PROJECT['name']} {PROJECT['version']}: release checks passed")


if __name__ == "__main__":
    main()
