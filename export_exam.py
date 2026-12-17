"""Export a Markdown exam from a source checkout."""
import sys

from src.tentadown.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["export", *sys.argv[1:]]))
