"""Validate the exact set of staged packages before signing a Pages release."""

import gzip
import hashlib
from pathlib import Path
import re
import sys


SUPPORTED = {
    "darkcore-main": {"all", "aarch64_generic"},
    "darkcore-singbox": {"aarch64_generic"},
    "darkcore-updater": {"all"},
    "dcvpnupd": {"aarch64_generic"},
    "luci-app-darkcore": {"all"},
}
BOARDS = {"friendlyarm,nanopi-r2s", "friendlyelec,nanopi-r3s"}
REQUIRED_FIELDS = {
    "Package", "Architecture", "X-Darkcore-Target", "Version", "Filename", "Size", "SHA256sum"
}
INDEX_LIMIT = 256 * 1024


def validate(index: Path, target: str) -> None:
    with index.open("rb") as stream:
        raw = stream.read(INDEX_LIMIT + 1)
    if not raw or len(raw) > INDEX_LIMIT:
        raise ValueError(f"{target}: missing or oversized Packages")
    with gzip.open(index.with_suffix(".gz"), "rb") as stream:
        if stream.read(INDEX_LIMIT + 1) != raw:
            raise ValueError(f"{target}: indexes disagree")

    versions = set()
    filenames = set()
    for block in raw.decode().strip().split("\n\n"):
        fields = {}
        for line in block.splitlines():
            field, _, value = line.partition(": ")
            if field in REQUIRED_FIELDS:
                if field in fields:
                    raise ValueError(f"{target}: duplicate {field}")
                fields[field] = value
        if fields.keys() != REQUIRED_FIELDS or fields["X-Darkcore-Target"] != target:
            raise ValueError(f"{target}: incomplete package record or wrong target")
        package, arch, version = (fields[field] for field in ("Package", "Architecture", "Version"))
        if arch not in SUPPORTED.get(package, ()) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*(?:-r[0-9]+)?", version):
            raise ValueError(f"{target}: unsupported stable package {package} {version} {arch}")
        name = f"{package}_{version}_{arch}.ipk"
        if fields["Filename"] != name or (package, version) in versions:
            raise ValueError(f"{target}: invalid or repeated filename {name}")
        ipk = index.parent / name
        limit = 1024 * 1024 if package == "luci-app-darkcore" else 32 * 1024 * 1024
        if ipk.is_symlink() or not ipk.is_file() or ipk.stat().st_size > limit:
            raise ValueError(f"{target}: missing or oversized {name}")
        if str(ipk.stat().st_size) != fields["Size"]:
            raise ValueError(f"{target}: size differs for {name}")
        with ipk.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != fields["SHA256sum"]:
                raise ValueError(f"{target}: checksum differs for {name}")
        filenames.add(name)
        versions.add((package, version))

    if {package for package, _ in versions} != SUPPORTED.keys():
        raise ValueError(f"{target}: expected all five packages")
    if len({version for package, version in versions if package == "luci-app-darkcore"}) < 2:
        raise ValueError(f"{target}: include the exact previous LuCI package for rollback")
    if {path.name for path in index.parent.iterdir()} != filenames | {"Packages", "Packages.gz"}:
        raise ValueError(f"{target}: unexpected files in the release")
    print(f"{target}: {len(filenames)} verified archives")


def main(root: Path) -> None:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("invalid input directory")
    boards = sorted(root.iterdir())
    if not boards:
        raise ValueError("no release targets")
    for board in boards:
        if board.is_symlink() or not board.is_dir() or board.name not in BOARDS:
            raise ValueError(f"unknown board {board.name}")
        revisions = sorted(board.iterdir())
        if not revisions:
            raise ValueError(f"missing revision for {board.name}")
        for revision in revisions:
            if revision.is_symlink() or not revision.is_dir() or not re.fullmatch(r"r[0-9]+-[0-9a-f]+", revision.name):
                raise ValueError(f"invalid firmware revision {revision.name}")
            index = revision / "Packages"
            if index.is_symlink() or index.with_suffix(".gz").is_symlink():
                raise ValueError("the index must be a regular file")
            validate(index, f"{board.name}/{revision.name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
