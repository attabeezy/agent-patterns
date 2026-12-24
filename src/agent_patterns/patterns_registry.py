"""Make the hyphenated pattern folders importable.

Pattern folders follow the spec layout (``patterns/p1-tool-errors/``), which is not a valid
Python package name. ``register()`` installs each folder under an alias such as
``p1_tool_errors`` so its modules can use relative imports and be imported as
``p1_tool_errors.pattern``.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from agent_patterns.runner import REPO_ROOT

PATTERNS_DIR = REPO_ROOT / "patterns"
PATTERNS = {
    "p1": "p1-tool-errors",
    "p5": "p5-human-approval",
    "p2": "p2-structured-output",
    "p2v2": "p2v2-structured-output",
}


def alias(folder: str) -> str:
    return folder.replace("-", "_")


def register(patterns_dir: Path = PATTERNS_DIR) -> list[str]:
    names = []
    for folder in PATTERNS.values():
        path = patterns_dir / folder
        name = alias(folder)
        if name in sys.modules or not (path / "__init__.py").exists():
            continue
        spec = importlib.util.spec_from_file_location(
            name, path / "__init__.py", submodule_search_locations=[str(path)]
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        names.append(name)
    return names


def load(key: str, module: str) -> ModuleType:
    """load("p1", "eval") -> the p1_tool_errors.eval module."""
    register()
    return importlib.import_module(f"{alias(PATTERNS[key])}.{module}")
