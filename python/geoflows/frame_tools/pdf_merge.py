import subprocess
from pathlib import Path
import re

FRAME_RE = re.compile(r"^(frame\d{5})_bg\.pdf$")

def merge_hybrid_pdfs(frames_dir: str | Path, keep_parts: bool = True) -> int:
    frames_dir = Path(frames_dir)
    n = 0
    for bg in sorted(frames_dir.glob("frame?????_bg.pdf")):
        m = FRAME_RE.match(bg.name)
        if not m:
            continue
        base = m.group(1)
        txt = frames_dir / f"{base}_txt.pdf"
        out = frames_dir / f"{base}.pdf"
        if not txt.exists():
            continue

        subprocess.run(
            ["qpdf", "--overlay", str(txt), "--", str(bg), str(out)],
            check=True
        )
        if not keep_parts:
            bg.unlink(missing_ok=True)
            txt.unlink(missing_ok=True)
        n += 1
    return n
