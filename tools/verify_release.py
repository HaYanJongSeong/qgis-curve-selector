"""Verify a downloaded CurveSelector ZIP against release/<version>.json."""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

VERSION_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def main():
    version = sys.argv[1] if len(sys.argv) > 1 else "1.0.0"
    if not VERSION_RE.match(version):
        print("INVALID VERSION", version)
        return 2
    root = Path(__file__).resolve().parent.parent
    rec = json.loads((root / "release" / f"{version}.json").read_text(encoding="utf-8"))
    archive = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "dist" / rec["asset"]["name"]
    raw = archive.read_bytes()
    ok = True
    if len(raw) != rec["asset"]["bytes"] or hashlib.sha256(raw).hexdigest() != rec["asset"]["sha256"]:
        print("ASSET MISMATCH", archive)
        ok = False
    with zipfile.ZipFile(archive) as z:
        if sorted(z.namelist()) != sorted(e["path"] for e in rec["entries"]):
            print("ENTRY LIST MISMATCH")
            ok = False
        for e in rec["entries"]:
            b = z.read(e["path"])
            if len(b) != e["bytes"] or hashlib.sha256(b).hexdigest() != e["sha256"]:
                print("ENTRY MISMATCH", e["path"])
                ok = False
        if z.testzip() is not None:
            print("CRC ERROR")
            ok = False
    print("RESULT", "OK" if ok else "FAILED", archive)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
