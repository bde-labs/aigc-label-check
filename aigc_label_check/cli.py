import sys
from pathlib import Path

from .linter import lint, strict_json

USAGE = "usage: python3 -B -m aigc_label_check.cli --labels <path> [--first-write]"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    path = None
    first_write = False
    help_requested = False
    try:
        index = 0
        while index < len(args):
            arg = args[index]
            if arg in ("-h", "--help"):
                help_requested = True
            elif arg == "--first-write":
                if first_write:
                    raise ValueError("duplicate --first-write")
                first_write = True
            elif arg == "--labels" or arg.startswith("--labels="):
                if path is not None:
                    raise ValueError("duplicate --labels")
                if arg == "--labels":
                    index += 1
                    if index >= len(args) or args[index].startswith("-"):
                        raise ValueError("missing --labels value")
                    path = args[index]
                else:
                    path = arg[len("--labels="):]
                if not path:
                    raise ValueError("empty --labels value")
            else:
                raise ValueError("unknown argument")
            index += 1
        if help_requested:
            print(USAGE)
            return 0
        if path is None:
            raise ValueError("missing --labels")
        data = Path(path).read_bytes().decode("utf-8")
        carriers = strict_json(data)
        if not isinstance(carriers, list):
            raise ValueError("labels must be a list")
        for carrier in carriers:
            if not isinstance(carrier, dict) or set(carrier) != {"container", "location", "value"} or not all(isinstance(v, str) for v in carrier.values()):
                raise ValueError("invalid carrier schema")
    except (OSError, UnicodeError, ValueError, RecursionError):
        print("Invalid labels input or arguments.", file=sys.stderr)
        return 2
    report, status = lint(carriers, first_write)
    print(report, end="")
    return status


if __name__ == "__main__":
    sys.exit(main())
