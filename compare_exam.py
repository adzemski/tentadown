"""Compatibility launcher for the original comparison command."""
import sys

from src.tentadown.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["compare", *sys.argv[1:]]))
