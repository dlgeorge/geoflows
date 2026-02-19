from pathlib import Path
import argparse
from geoflows.provenance_tools.manifest import build_run_manifest_from_old_log, write_run_manifest_json

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log_path", help="Path to simulation_log_*.txt")
    ap.add_argument("--run-dir", default=None, help="Optional run directory; if set, write into run_dir/provenance/")
    args = ap.parse_args()

    log_path = Path(args.log_path)
    manifest = build_run_manifest_from_old_log(log_path)

    if args.run_dir:
        out_path = Path(args.run_dir) / "provenance" / "run_manifest.json"
    else:
        out_path = log_path.parent / "provenance" / "run_manifest.json"

    write_run_manifest_json(manifest, out_path)
    print(f"Wrote {out_path}")

if __name__ == "__main__":
    main()
