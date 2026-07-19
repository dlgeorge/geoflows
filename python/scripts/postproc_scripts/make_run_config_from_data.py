from pathlib import Path
import argparse

from geoflows.provenance_tools.config import write_run_config_json


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create provenance/run_config.json from archived .data files."
    )
    parser.add_argument(
        "run_dir",
        nargs="?",
        default=".",
        help="Directory containing the .data files; default is the current directory.",
    )
    parser.add_argument(
        "--include-raw",
        action="store_true",
        help="Include the complete normalized contents of each .data file.",
    )
    args = parser.parse_args()

    run_dir = Path(args.run_dir).resolve()

    out_path = write_run_config_json(
        run_dir,
        include_raw=args.include_raw,
    )

    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
