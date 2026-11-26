"""User transform scripts: one .py file per script in a server-side folder, picked by name.

A script file defines:

    OUTPUTS = ["humidity"]                 # columns it returns (or: def outputs(params) -> list[str])
    REQUIRES = ["temp"]                    # optional: columns it reads from ctx.cells
    class Params(BaseModel): ...           # optional: its parameters (validated, part of the schema)
    def transform(ctx: LayerContext): ...  # -> see layers/script.py for what it may return

Recipes only name the script; the folders are a runtime setting (config.TRANSFORMS), so a recipe
from the frontend cannot run code that is not already on the server.
"""

from __future__ import annotations

import importlib.util
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from pydantic import BaseModel

from ..config import TRANSFORMS

SCRIPT_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
_cache: dict[tuple[Path, float], Script] = {}


class ScriptError(ValueError):
    """A script that cannot be found or does not follow the script contract."""


@dataclass(frozen=True)
class Script:
    name: str
    path: Path
    module: ModuleType
    transform: Callable[..., Any]
    params_model: type[BaseModel] | None
    requires: tuple[str, ...]

    def parse_params(self, params: dict[str, Any]) -> Any:
        """Params validated by the script's Params model (a plain dict when it has none)."""
        if self.params_model is None:
            return dict(params)
        return self.params_model.model_validate(params)

    def outputs(self, params: dict[str, Any]) -> list[str]:
        fn = getattr(self.module, "outputs", None)
        if callable(fn):
            out = fn(self.parse_params(params))
        else:
            out = getattr(self.module, "OUTPUTS", None)
        if not out or not all(isinstance(c, str) for c in out):
            raise ScriptError(f"{self.name}: define OUTPUTS = [column, ...] or outputs(params)")
        return list(out)


def find_script(name: str, dirs: Iterable[Path]) -> Path:
    if not SCRIPT_NAME.match(name):
        raise ScriptError(f"bad script name {name!r} (lower-case letters, digits, _)")
    dirs = list(dirs)
    for d in dirs:
        path = Path(d) / f"{name}.py"
        if path.is_file():
            return path.resolve()
    raise ScriptError(f"no script {name!r} in {[str(d) for d in dirs]}")


def load_script(name: str, dirs: Sequence[Path] = (TRANSFORMS,)) -> Script:
    """Import <dir>/<name>.py (first folder that has it). Re-imported when the file changes."""
    path = find_script(name, dirs)
    key = (path, path.stat().st_mtime)
    if key in _cache:
        return _cache[key]
    spec = importlib.util.spec_from_file_location(f"analog_transforms.{name}", path)
    if spec is None or spec.loader is None:
        raise ScriptError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    transform = getattr(module, "transform", None)
    if not callable(transform):
        raise ScriptError(f"{path.name}: define transform(ctx)")
    params_model = getattr(module, "Params", None)
    if params_model is not None and not (isinstance(params_model, type) and issubclass(params_model, BaseModel)):
        raise ScriptError(f"{path.name}: Params must be a pydantic BaseModel")
    requires = tuple(getattr(module, "REQUIRES", ()))
    script = Script(name, path, module, transform, params_model, requires)
    _cache[key] = script
    return script


def list_scripts(dirs: Sequence[Path] = (TRANSFORMS,)) -> list[str]:
    """Names of the scripts a recipe can use (what the frontend panel offers)."""
    return sorted({p.stem for d in dirs if Path(d).is_dir() for p in Path(d).glob("*.py")
                   if SCRIPT_NAME.match(p.stem)})
