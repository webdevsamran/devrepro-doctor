"""Everything the package imports on start has to be a declared dependency.

`devrepro/cli/app.py` imported click, which only typer asked for. When typer
stopped bringing it, a fresh install crashed on its first command while CI stayed
green, because the development extras install click through Flask.
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import tomllib
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent


def _declared() -> set[str]:
    data = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    names = (re.match(r"[\w.-]+", d) for d in data["project"]["dependencies"])
    return {m.group(0).lower().replace("-", "_") for m in names if m}


def _module_level_imports(source: str) -> set[str]:
    """Top-level packages imported unconditionally, when the module is loaded."""
    found: set[str] = set()
    for node in ast.parse(source).body:
        if isinstance(node, ast.Import):
            found |= {alias.name.partition(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.partition(".")[0])
    return found


def _modules_loaded_on_start() -> list[Path]:
    """Files of this package that `devrepro` itself loads, before any subcommand runs.

    Asked of a real interpreter rather than listed by hand. `devrepro/server/` is
    not among them: it needs the `serve` extra and is imported only on demand.
    """
    code = (
        "import sys, devrepro.cli.app;"
        "print(*(m.__file__ for n, m in sorted(sys.modules.items())"
        " if n.split('.')[0] == 'devrepro' and m.__file__), sep='\\n')"
    )
    out = subprocess.run(  # noqa: S603 - fixed argv, no shell, the code is the literal above
        [sys.executable, "-c", code], cwd=_ROOT, capture_output=True, text=True, check=True
    )
    return [Path(line) for line in out.stdout.splitlines() if line.strip()]


def test_everything_imported_on_start_is_a_declared_dependency() -> None:
    allowed = _declared() | set(sys.stdlib_module_names) | {"devrepro"}
    loaded = _modules_loaded_on_start()
    assert any(path.name == "app.py" for path in loaded), "the start-up modules were not found"
    undeclared = sorted(
        f"{path.name}: {name}"
        for path in loaded
        for name in _module_level_imports(path.read_text(encoding="utf-8"))
        if name.lower() not in allowed
    )
    assert not undeclared, (
        f"imported but not in [project.dependencies], so a fresh install crashes: {undeclared}"
    )
