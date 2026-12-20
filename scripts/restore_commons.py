"""Restore pinned Commons sources into a fresh clone. No downloads by default."""
import argparse
import json
from urllib.parse import urlsplit

from collect_commons import ROOT, MAX_BYTES, request
from dt083.common import confined, sha256
from dt083.source_import import manifest_rows

INDEX = ROOT / "docs/bao-cao/nguon"
DEST = {"v1": "partial-acquisition-20261130", "v2": "quality-v2-acquisition-01"}


def catalogs(version):
    rows = manifest_rows(INDEX / f"{version}.jsonl")
    if len(rows) != {"v1": 150, "v2": 220}[version]:
        raise ValueError("Incomplete manifest")
    result = {"manifest.jsonl": rows}
    if version == "v1":
        seen = set()
        for part, count in (("pilot", 25), ("full", 125)):
            groups = json.loads((INDEX / f"{part}.json").read_text(encoding="utf-8"))
            selected = [dict(r, source_group_id=groups[r["source_id"]])
                        for r in rows if r["source_id"] in groups]
            if len(selected) != count or seen.intersection(groups.values()):
                raise ValueError("Unexpected group split")
            seen.update(groups.values())
            result[f"{part}_manifest.jsonl"] = selected
    return result


def restore(version):
    sources = catalogs(version)
    directory = confined(ROOT / "runs", DEST[version])
    directory.mkdir(parents=True, exist_ok=True)
    if any((directory / name).exists() for name in sources):
        raise FileExistsError("Existing manifest. Use a fresh clone.")
    for i, row in enumerate(sources["manifest.jsonl"], 1):
        url = urlsplit(row["download_url"])
        if (url.scheme, url.netloc) != ("https", "upload.wikimedia.org"):
            raise ValueError("Unexpected download origin")
        if row["size_bytes"] > MAX_BYTES or not row["path"].startswith("files/"):
            raise ValueError("Unexpected source size or path")
        path = confined(directory / "files", row["path"][6:])
        data = path.read_bytes() if path.exists() else request(url.geturl(), MAX_BYTES)
        if len(data) != row["size_bytes"] or sha256(data) != row["sha256"]:
            raise ValueError(f"Changed source {row['source_id']}")
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        print(version, i, row["source_id"], "OK", flush=True)
    for name, rows in sources.items():
        with (directory / name).open("x", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                print(json.dumps(row, ensure_ascii=False), file=stream)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", choices=DEST)
    args = parser.parse_args()
    if args.fetch:
        restore(args.fetch)
    else:
        for version in DEST:
            for name, rows in catalogs(version).items():
                print(version, name, len(rows), "metadata records")
