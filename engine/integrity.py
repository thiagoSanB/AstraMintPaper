import hashlib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = BASE_DIR / "SHA256SUMS"
TRACKED_PATTERNS = ("main.py", "setup.sh", "engine/*.py", "plugins/*.py", "ui/*.py")

def _compute_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def get_tracked_files():
    files = []
    for pattern in TRACKED_PATTERNS:
        for p in sorted(BASE_DIR.glob(pattern)):
            if p.is_file() and p.name != "integrity.py":
                files.append(p)
    return files

def generate_manifest():
    lines = []
    for p in get_tracked_files():
        rel = p.relative_to(BASE_DIR).as_posix()
        lines.append(f"{_compute_sha256(p)}  {rel}")
    MANIFEST_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

def verify_integrity() -> list[str]:
    if not MANIFEST_PATH.is_file():
        return []
    tampered = []
    for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or "  " not in line:
            continue
        expected_hash, rel_path = line.split("  ", 1)
        target = BASE_DIR / rel_path
        if not target.is_file() or _compute_sha256(target) != expected_hash:
            tampered.append(rel_path)
    return tampered

if __name__ == "__main__":
    generate_manifest()
    print("Manifesto SHA256SUMS atualizado!")
