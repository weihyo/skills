"""Check or update a project's pinned contribute skill from this trusted clone."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/weihyo/skills"
# Historical pins must be verified under their original name, including on rollback.
SOURCES = ("skills/contribute", "skills/contribution-flow")


def paths(source):
    return Path(".agents") / source, Path(".agents") / f"{Path(source).name}.lock.json"


def digest(files):
    result = hashlib.sha256()
    for name, content in sorted(files.items()):
        result.update(name.encode("utf-8") + b"\0" + content + b"\0")
    return result.hexdigest()


def check_commit(commit):
    if not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("expected a full commit SHA")


def snapshot(commit):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)

    check_commit(commit)
    if git("cat-file", "-t", commit) != b"commit\n":
        raise ValueError("not a commit: " + commit)
    tree = git("ls-tree", "--name-only", commit, "--", *SOURCES)
    sources = tree.decode().splitlines()
    if len(sources) != 1 or sources[0] not in SOURCES:
        raise ValueError("expected exactly one skill directory in " + commit)
    source = sources[0]
    files = {}
    for entry in git("ls-tree", "-rz", f"{commit}:{source}").split(b"\0"):
        if not entry:
            continue
        meta, name = entry.decode("utf-8").split("\t", 1)
        mode, kind, oid = meta.split()
        if (mode, kind) != ("100644", "blob") or any(
            part.lower() in ("", ".", "..", ".git") for part in name.split("/")
        ):
            raise ValueError("unsupported upstream entry: " + name)
        files[name] = git("cat-file", "blob", oid)
    if not files.get("SKILL.md"):
        raise ValueError("missing SKILL.md")
    lock = {
        "repository": REPOSITORY,
        "path": source,
        "commit": commit,
        "sha256": digest(files),
    }
    return source, files, (json.dumps(lock, indent=2) + "\n").encode()


def local_files(directory):
    files = {}
    for item in directory.iterdir():
        if item.is_symlink():
            raise ValueError(f"unexpected symlink: {item}")
        if item.is_dir():
            for name, data in local_files(item).items():
                files[f"{item.name}/{name}"] = data
        elif item.is_file() and not item.stat().st_mode & 0o111:
            files[item.name] = item.read_bytes()
        else:
            raise ValueError(f"unexpected file type or mode: {item}")
    return files


def verify(project, offline, *, allow_install=False):
    targets = [path for source in SOURCES for path in paths(source)]
    for path in (Path(".agents"), Path(".agents/skills"), *targets):
        if (project / path).is_symlink():
            raise ValueError(f"refusing symlink: {path}")
    found = [
        source
        for source in SOURCES
        if any((project / p).exists() for p in paths(source))
    ]
    if not found and allow_install:
        if (project / ".git").exists() and subprocess.check_output(
            ["git", "ls-files", "--", *targets], cwd=project
        ):
            raise ValueError("tracked copy or lock missing; not a first install")
        return None, {}, None
    if len(found) != 1:
        raise ValueError("expected exactly one installed skill and lock")
    source = found[0]
    copy, lock_path = paths(source)
    if not (project / lock_path).is_file() or not (project / copy).is_dir():
        raise ValueError(f"expected both {copy} and {lock_path}")
    raw = (project / lock_path).read_bytes()
    lock = json.loads(raw)
    if (
        not isinstance(lock, dict)
        or lock.get("repository") != REPOSITORY
        or lock.get("path") != source
    ):
        raise ValueError("unexpected lock source")
    commit = lock.get("commit")
    check_commit(commit)
    print(f"locked: {commit}")
    files = local_files(project / copy)
    if digest(files) != lock.get("sha256"):
        raise ValueError("local copy differs from lock")
    if offline:
        print("copy matches lock; upstream not checked")
    else:
        if (source, files, raw) != snapshot(commit):
            raise ValueError("copy or lock differs from upstream commit")
        print("copy and lock match upstream commit")
    return source, files, raw


def materialize(root, source, files, lock):
    root.mkdir()
    if source is None:
        return
    copy, lock_path = paths(source)
    (root / lock_path).parent.mkdir()
    (root / lock_path).write_bytes(lock)
    for name, data in files.items():
        target = root / copy / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)


def update(project, old, new):
    # Apply the copy and lock in one patch, even across a rename. Leave the index alone.
    with TemporaryDirectory() as tmp:
        materialize(Path(tmp) / "old", *old)
        materialize(Path(tmp) / "new", *new)
        diff = subprocess.run(
            [
                "git",
                "diff",
                "--no-index",
                "--no-renames",
                "--binary",
                "--no-ext-diff",
                "--no-textconv",
                "--src-prefix=a/",
                "--dst-prefix=b/",
                "old",
                "new",
            ],
            cwd=tmp,
            stdout=subprocess.PIPE,
            check=False,
        )
        if diff.returncode != 1 or not diff.stdout:
            raise ValueError("failed to generate update patch")
        subprocess.run(
            ["git", "apply", "-p2", "--whitespace=nowarn", "-"],
            cwd=project,
            input=diff.stdout,
            check=True,
        )
    if verify(project, False) != new:
        raise ValueError("unexpected result; inspect the project diff")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="target project root")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="compare only to lock")
    mode.add_argument("--to", metavar="SHA", help="apply a reviewed commit")
    args = parser.parse_args()
    project = args.project.resolve(strict=True)
    old = verify(project, args.offline, allow_install=args.to is not None)
    if args.to is None:
        return
    new = snapshot(args.to)
    if old != new:
        update(project, old, new)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"vendor: {error}") from error
