"""ENG-6: a verified promotion leaves nothing behind that breaks the next build or promotion."""

from __future__ import annotations

import importlib
from pathlib import Path
import subprocess
from collections.abc import Sequence

import pytest

from pyrolyze_tools import generate_grouped_qt_library as qt_command
from pyrolyze_tools.generate_grouped_native_library import write_grouped_library
from pyrolyze_tools.generate_semantic_library import DiscoveredWidgetClass
from pyrolyze_tools.generated_library_publication import (
    GenerationPublication,
    require_admitted_generation,
    validate_generation,
)


def _generate(path: Path, name: str) -> str:
    widget = DiscoveredWidgetClass("builtins", name, f"C{name}", ())
    write_grouped_library("builtins", (widget,), families={widget.public_name: "controls"},
                          maximum_kinds=1, output_dir=path)
    return validate_generation(path)


def _fake_worker(names: list[str]) -> object:
    """Stand in for the generator subprocess: write the next generation to staging."""

    def run(command: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        staging = Path(command[list(command).index("--staging-dir") + 1])
        _generate(staging, names.pop(0))
        return subprocess.CompletedProcess(list(command), 0)

    return run


def test_publish_removes_the_verified_backup(tmp_path: Path) -> None:
    active = tmp_path / "_generated"
    _generate(active, "Button")
    new = _generate(tmp_path / "candidate", "Label")
    publication = GenerationPublication(active)
    publication.publish(tmp_path / "candidate")
    assert require_admitted_generation(active) == new
    assert sorted(path.name for path in tmp_path.iterdir()) == ["_generated"]
    _generate(tmp_path / "second", "Check")
    publication.publish(tmp_path / "second")
    assert sorted(path.name for path in tmp_path.iterdir()) == ["_generated"]


def test_publish_into_an_empty_location(tmp_path: Path) -> None:
    active = tmp_path / "_generated"
    new = _generate(tmp_path / "candidate", "Label")
    GenerationPublication(active).publish(tmp_path / "candidate")
    assert require_admitted_generation(active) == new
    assert sorted(path.name for path in tmp_path.iterdir()) == ["_generated"]


def test_promote_command_can_run_twice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    active = tmp_path / "_generated"
    _generate(active, "Button")
    monkeypatch.setattr(subprocess, "run", _fake_worker(["Label", "Check"]))
    for _ in range(2):
        qt_command.main(["--maximum-kinds", "4", "--staging-dir", str(tmp_path / "stage"),
                         "--promote-to", str(active)])
        assert sorted(path.name for path in tmp_path.iterdir()) == ["_generated"]
        require_admitted_generation(active)


def test_recover_command_restores_an_interrupted_promotion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    active = tmp_path / "_generated"
    candidate = tmp_path / "candidate"
    old = _generate(active, "Button")
    _generate(candidate, "Label")
    publication = GenerationPublication(active)
    rename = Path.rename

    def interrupt(self: Path, target: Path) -> Path:
        if self == candidate:
            raise KeyboardInterrupt("interrupted before candidate install")
        return rename(self, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "rename", interrupt)
        with pytest.raises(KeyboardInterrupt):
            publication.promote(candidate)
    assert publication.marker.exists()
    assert qt_command.main(["--recover", "--promote-to", str(active)]) == 0
    assert require_admitted_generation(active) == old
    assert not publication.marker.exists()
    assert not publication.backup.exists()


def test_command_requires_generation_arguments_unless_recovering(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        qt_command.main(["--promote-to", str(tmp_path / "_generated")])
    with pytest.raises(SystemExit):
        qt_command.main(["--recover"])


def _fixture_package(root: Path) -> tuple[Path, str]:
    package = root / "src" / "fixture"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    return package, _generate(package / "_generated", "Button")


def test_build_backend_does_not_treat_dot_directories_as_generated_packages(tmp_path: Path) -> None:
    backend = importlib.import_module("pyrolyze_build_backend")
    package, identity = _fixture_package(tmp_path)
    _generate(package / ".cache" / "copy", "Label")
    assert backend.validate_generated_sources(tmp_path) == {"fixture/_generated": identity}


@pytest.mark.parametrize("suffix", ("backup", "rejected"))
def test_build_backend_names_a_leftover_publication_copy(tmp_path: Path, suffix: str) -> None:
    backend = importlib.import_module("pyrolyze_build_backend")
    package, _ = _fixture_package(tmp_path)
    _generate(package / f"._generated.{suffix}", "Label")
    with pytest.raises(RuntimeError, match=f"leftover: src.fixture.\\._generated\\.{suffix}"):
        backend.validate_generated_sources(tmp_path)
