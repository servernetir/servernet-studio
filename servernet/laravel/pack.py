"""Build the private signed-off runtime after composer install. No host configuration or customer files."""
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

root = Path(__file__).resolve().parent
assert (root / "vendor/laravel/framework/src/Illuminate/Foundation/Application.php").is_file()
files = [root / f for f in ("site.php", "routes.php", "composer.json", "composer.lock", "artisan")]
files.extend(p for p in (root / "vendor").rglob("*") if p.is_file())
target = root / "runtime.zip"
with ZipFile(target, "w") as archive:
    for source in sorted(files):
        path = source.relative_to(root)
        assert not source.is_symlink() and source.resolve() == source
        assert ".git" not in path.parts and not source.name.startswith(".env")
        entry = ZipInfo(path.as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
        entry.external_attr = 0o100600 << 16
        archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=6)
print(hashlib.sha256(target.read_bytes()).hexdigest(), target.stat().st_size)
