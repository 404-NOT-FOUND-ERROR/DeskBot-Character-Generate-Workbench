"""Verify the frozen public sample and optionally recreate its offline distribution."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import sys
import tempfile
import zipfile

BASE = Path(__file__).resolve().parents[1]
JOB = BASE / "jobs/rain-09"
SUMS = "SHA256SUMS.txt"
OUT = BASE / "release/S17-Rain-17-Full.zip"


def inputs():
    manifest = (JOB / SUMS).read_bytes()
    seen = set()
    for line in manifest.decode("utf8").splitlines():
        expected, name = line.split("  ", 1)
        key = PurePosixPath(name)
        path = JOB / name
        if (name in seen or name == SUMS or ":" in name or "\\" in name or key.is_absolute()
                or key.as_posix() != name or ".." in key.parts or not path.resolve().is_relative_to(JOB.resolve())):
            raise ValueError(name)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Sample changed: {name}")
        seen.add(name)
        yield name, data
    if len(seen) != 235:
        raise ValueError(f"Incomplete sample: {len(seen)} of 235 files")
    yield SUMS, manifest


def build():
    sys.path[:0] = [str(BASE), str(BASE / "drawing/07")]
    from check_bundle import full
    OUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
        new = Path(tmp) / OUT.name
        with zipfile.ZipFile(new, "x") as archive:
            for name, content in inputs():
                info = zipfile.ZipInfo(name, date_time=(2026, 12, 22, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=5)
        report = full(new)
        os.replace(new, OUT)
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O. Verification needs assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Rebuild ZIP and test unpacked pages with Node.js")
    if parser.parse_args().build:
        build()
    else:
        print(f"Verified {sum(1 for _ in inputs()) - 1} files in jobs/rain-09.")
