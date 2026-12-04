
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.diagnostics.preflight_linter import PreflightLinter

def main():
    parser = argparse.ArgumentParser(description="Pre-flight Content Integrity & Schema Linter")
    parser.add_argument("--scenario", type=str, default="oakwood_baseline.json", help="Scenario filename to lint")
    args = parser.parse_args()

    linter = PreflightLinter()
    report = linter.lint_scenario(args.scenario)

    print(f"=== PRE-FLIGHT CONTENT LINTER REPORT: {args.scenario} ===")
    print(f"Status   : {'CLEAN' if report['is_clean'] else 'FAILED'}")
    print(f"Stats    : {report['stats']}")
    if report['errors']:
        print("\nERRORS:")
        for e in report['errors']:
            print(f"  [X] {e}")
    if report['warnings']:
        print("\nWARNINGS:")
        for w in report['warnings']:
            print(f"  [!] {w}")

    if not report['is_clean']:
        sys.exit(1)

if __name__ == "__main__":
    main()
