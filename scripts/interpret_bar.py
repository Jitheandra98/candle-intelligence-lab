"""Usage: python scripts/interpret_bar.py <dataset> "<YYYY-MM-DD HH:MM New York>" [more times...]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci.interpret import interpret, to_markdown  # noqa: E402

ds = sys.argv[1]
for t in sys.argv[2:]:
    print(to_markdown(interpret(ds, t)), "\n")
