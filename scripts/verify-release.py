"""Compare every npm member with the reviewed Git tree, without running tag code."""
import json
import subprocess
import sys
import tarfile
from pathlib import Path


def members(archive):
    result = {}
    for item in archive:
        if item.isdir():
            continue
        if not item.isfile() or item.name in result or item.mode & 0o7000:
            raise ValueError(f"unexpected archive member: {item.name}")
        result[item.name] = (bool(item.mode & 0o111), archive.extractfile(item).read())
    return result


def verify(rev, version, folder):
    with subprocess.Popen(["git", "archive", rev], stdout=subprocess.PIPE) as git:
        with tarfile.open(fileobj=git.stdout, mode="r|") as archive:
            tree = members(archive)
    if git.returncode:
        raise ValueError("git archive failed")

    core = "@agfpd/iapeer-memory-core"
    for root, name in [("core", core), ("package", "@agfpd/iapeer-memory")]:
        meta = json.loads(tree[root + "/package.json"][1])
        if meta["version"] != version or meta["name"] != name:
            raise ValueError(f"wrong source identity for {name}@{version}")
        if root == "package" and meta["dependencies"][core] != version:
            raise ValueError("wrong core pin")
        expected = {"package/LICENSE": tree["LICENSE"]}
        for path, data in tree.items():
            base, _, rel = path.partition("/")
            if root == "package" and base == "docs":
                expected["package/" + path] = data
            if base == root and (rel in ("package.json", "README.md", "tsconfig.json")
                                 or rel.startswith(("src/", "bin/", "vendor/"))):
                expected["package/" + rel] = data
        asset = name[1:].replace("/", "-") + "-" + version + ".tgz"
        with tarfile.open(Path(folder) / asset, "r:gz") as archive:
            actual = members(archive)
        for path in sorted(expected.keys() | actual.keys()):
            if actual.get(path) != expected.get(path):
                raise ValueError(f"{asset}: source mismatch: {path}")
        print(f"{asset}: {len(actual)} files match {rev}")


if __name__ == "__main__":
    verify(*sys.argv[1:])
