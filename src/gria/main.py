import sys
from gria import parser, validator, analyzer, reporter


class UsageError(Exception):
    pass


def main() -> int:
    if len(sys.argv) != 2:
        raise UsageError("Wrong args number, use: gria <.xlsx path>")

    dataset = parser.parse(sys.argv[1])
    validator.validate(dataset)
    results = analyzer.analyze(dataset)
    reporter.report(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
