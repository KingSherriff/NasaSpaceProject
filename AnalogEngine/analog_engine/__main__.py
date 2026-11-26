"""Command line (run from AnalogEngine/):

    python -m analog_engine                      # every step: download planets base score frontend
    python -m analog_engine base score frontend  # only these steps (always run in pipeline order)
    python -m analog_engine --recipe recipes/x.yaml base   # another recipe (default recipes/default.yaml)
    python -m analog_engine check [--files]      # check the recipe without computing (--files: data on disk too)
    python -m analog_engine layers               # every layer of the recipe: target, type, columns, source
    python -m analog_engine schema [file]        # recipe JSON Schema for the frontend (public/data/recipe.schema.json)
    python -m analog_engine validate [file]      # check frontend_cells.json against the contract
"""

import argparse
import json
import sys
from pathlib import Path

from .config import DEFAULT_RECIPE, FRONT, RAW
from .pipeline import STEPS, run

COMMANDS = ("validate", "check", "layers", "sources", "schema")


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m analog_engine", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    _ = p.add_argument("steps", nargs="*", help=f"steps {list(STEPS)}, or one of {list(COMMANDS)}")
    _ = p.add_argument("--recipe", type=Path, default=DEFAULT_RECIPE, help="recipe file (.yaml / .json)")
    _ = p.add_argument("--files", action="store_true", help="check: also check the files under data/raw")
    args = p.parse_args()
    cmd, rest = (args.steps[0], args.steps[1:]) if args.steps else (None, [])

    if cmd == "validate":
        from .frontend import OUT, validate_file

        return 0 if validate_file(Path(rest[0]) if rest else OUT) else 1
    if cmd == "check":
        return check(args.recipe, args.files)
    if cmd in ("layers", "sources"):
        return layers(args.recipe)
    if cmd == "schema":
        from .recipe import schema

        out = Path(rest[0]) if rest else FRONT / "recipe.schema.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(schema(), indent=2) + "\n")
        print(f"Wrote {out}")
        return 0
    run(args.steps or STEPS, recipe=args.recipe)
    return 0


def check(recipe: Path, files: bool) -> int:
    from .recipe import check_recipe, read_recipe_data

    issues = check_recipe(read_recipe_data(recipe), raw=RAW if files else None)
    for i in issues:
        print(i)
    errors = sum(i.level == "error" for i in issues)
    print(f"{recipe.name}: {errors} error(s), {len(issues) - errors} warning(s)")
    return 1 if errors else 0


def layers(recipe_path: Path) -> int:
    import pandas as pd

    from .recipe import layer_io, load_recipe

    recipe = load_recipe(recipe_path)
    rows = []
    for tname, target in recipe.targets.items():
        for l in target.layers:
            src = recipe.source_of(l)
            rows.append({"target": tname, "layer": l.name, "transform": l.transform.type,
                         "columns": ", ".join(layer_io(l).outputs),
                         "source": src[0] if src else "", "cite": l.cite})
    with pd.option_context("display.max_colwidth", 60, "display.width", 200):
        print(pd.DataFrame(rows).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
