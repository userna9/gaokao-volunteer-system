import argparse
import json
import sys
from pathlib import Path


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="高考全国数据审计、官方补充与证据库")
    parser.add_argument("command", choices=["audit", "import-reference", "fetch-official", "import-official", "import-round2", "discover", "status"])
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    output = root / "reports"
    database = root / "data_external" / "platform.db"
    output.mkdir(parents=True, exist_ok=True)
    if args.command == "audit":
        from .audit import run
        result = run(args.project, output)
        result = {"totals": result["totals"], "missing_provinces": result["missing_provinces"]}
    elif args.command == "import-reference":
        from .store import import_secnotes_raw
        result = import_secnotes_raw(args.project, database)
        (output / "reference_import.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    elif args.command == "fetch-official":
        from .official import fetch_sources
        result = fetch_sources(root / "config" / "official_sources.json", root / "data_external" / "official")
        result = {"downloaded": sum(x.get("status") == "downloaded" for x in result), "sources": len(result)}
    elif args.command == "import-official":
        from .official import import_official
        result = import_official(root / "data_external" / "official" / "manifest.json", database)
        (output / "official_import.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    elif args.command == "import-round2":
        from .round2 import import_batch
        result = import_batch(root, database)
    elif args.command == "discover":
        from .discovery import run
        result = run(root / "config" / "province_portals.json", root / "data_external" / "discovery")
    else:
        from .national import status
        result = status(output / "legacy_audit.json", database, output)
        result = {k: v for k, v in result.items() if k != "provinces"}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
