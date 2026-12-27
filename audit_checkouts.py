"""Explicit integration audit of two selected shared-data checkouts."""
import argparse
from pathlib import Path

try:
    from .validate_data import DataValidationError, load_and_validate
except ImportError:
    from validate_data import DataValidationError, load_and_validate


def compare_checkouts(left, right):
    left_data = load_and_validate(Path(left))
    right_data = load_and_validate(Path(right))
    return sorted(key for key in left_data if left_data[key] != right_data[key])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left", required=True, type=Path)
    parser.add_argument("--right", required=True, type=Path)
    args = parser.parse_args()
    try:
        differences = compare_checkouts(args.left, args.right)
    except DataValidationError as error:
        parser.exit(1, f"ERROR: {error}\n")
    if differences:
        parser.exit(1, f"Shared runtime data differs: {', '.join(differences)}\n")
    print("Both selected shared-data checkouts are valid and have identical runtime data.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
