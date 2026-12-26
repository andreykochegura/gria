import argparse
import sys
from collections.abc import Sequence

from gria import analyzer, parser, reporter, schema, validator
from gria.tools import error


def build_arg_parser() -> argparse.ArgumentParser:
    arg_parser = argparse.ArgumentParser(prog="gria", description="GRIA - Genetic Risk Interpreter and Analysator")
    arg_parser.add_argument("path", help="path to .xlsx file")
    return arg_parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    try:
        dataset = parser.parse(args.path)
        validator.validate(dataset)
        results = analyzer.analyze(dataset)
    except (FileNotFoundError, parser.ParseError, schema.SchemaError) as exc:
        error(str(exc))
        return 1
    reporter.report(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
