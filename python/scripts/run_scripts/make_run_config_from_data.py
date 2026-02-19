from pathlib import Path
import argparse
from geoflows.provenance_tools.config import write_run_config_json

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", help="Directory containing *.data files (e.g., _output_..._COMPLETE)")
    ap.add_argument("--include-raw", action="store_true")
    args = ap.parse_args()

    run_dir = Path(args.run_dir)
    out = write_run_config_json(run_dir, include_raw=args.include_raw)
    print(f"Wrote {out}")

if __name__ == "__main__":
    main()
