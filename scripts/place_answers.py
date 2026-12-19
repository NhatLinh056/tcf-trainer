"""Move the right answer of new multiple-choice items to a slot fixed by the item id.

Authors write the right option first (``answer: 0``). The app shows options in file
order, so this script rotates each such item's options until the right one sits at
``sha256(id) % 4``. Items already placed are left alone, so it is safe to re-run.

    uv run --with ruamel.yaml python -I scripts/place_answers.py content/listening/x.yaml
"""

import hashlib
import sys
from pathlib import Path

from ruamel.yaml import YAML


def slot(item_id: str) -> int:
    return int(hashlib.sha256(item_id.encode()).hexdigest(), 16) % 4


def place(item: dict) -> bool:
    if item.get("answer") != 0 or "options" not in item:
        return False
    target = slot(item["id"])
    if target == 0:
        return False
    options = list(item["options"])
    right, others = options[0], options[1:]
    item["options"][:] = others[:target] + [right] + others[target:]
    item["answer"] = target
    return True


def main(paths: list[str]) -> None:
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 4096
    yaml.indent(mapping=2, sequence=4, offset=2)
    for name in paths:
        path = Path(name)
        data = yaml.load(path.read_text(encoding="utf-8"))
        moved = 0
        for item in data["items"]:
            moved += place(item)
            for sub in ("questions", "quick_check"):
                for question in item.get(sub) or []:
                    moved += place(question)
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            yaml.dump(data, fh)
        print(f"{name}: {moved} answer(s) placed")


if __name__ == "__main__":
    main(sys.argv[1:])
