"""Report maximum points from Inspera exam Markdown and check the declared total."""
import argparse
from decimal import Decimal, localcontext
from itertools import groupby
import json
from pathlib import Path
import sys

from markdown_exam import read_exam
from qti_items import decimal_field, maximum_points


def question_points(sections):
    rows = []
    for number, section in enumerate(sections, 1):
        for item in section.items:
            try:
                points = maximum_points(item.kind, item.attrs)
            except ValueError as exc:
                raise ValueError(f"{item.id}: {exc}") from exc
            rows.append({
                "section_number": number, "section": section.title, "id": item.id,
                "title": item.title, "type": item.kind, "points": points,
            })
    return rows


def sum_points(rows):
    """Allow enough decimal places and carry digits to add the maxima exactly."""
    values = [row["points"] for row in rows]
    if not values:
        return Decimal(0)
    highest = max(value.adjusted() for value in values)
    lowest = min(value.as_tuple().exponent for value in values)
    with localcontext() as ctx:
        ctx.prec = max(ctx.prec, highest - lowest + 1 + len(str(len(values))))
        return sum(values, Decimal(0))


def check_total(rows, meta):
    sections = []
    for (number, title), group in groupby(rows, lambda row: (row["section_number"], row["section"])):
        sections.append({"section_number": number, "section": title, "points": sum_points(group)})
    computed = sum_points(sections)
    declared = None
    status = "undeclared"
    if "total-points" in meta:
        declared = decimal_field(meta, "total-points")
        if declared < 0:
            raise ValueError("total-points must be nonnegative")
        status = "match" if declared == computed else "mismatch"
    return {"sections": sections, "computed_total": computed, "declared_total": declared,
            "status": status}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("questions", "check"),
                        help="list item maxima or compare their sum to total-points")
    parser.add_argument("markdown", type=Path)
    args = parser.parse_args()
    try:
        meta, sections = read_exam(args.markdown)
        rows = question_points(sections)
        if args.command == "questions":
            result, code = rows, 0
        else:
            result = check_total(rows, meta)
            code = 0 if result["status"] == "match" else 1
        print(json.dumps(result, ensure_ascii=False, indent=2, default=lambda value: format(value, "f")))
        return code
    except (ValueError, OSError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
