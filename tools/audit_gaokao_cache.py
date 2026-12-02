"""Inventory existing third-party response caches offline, without inferring data."""
import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def run(project, output):
    raw = project / "data/gaokao_cn/_raw"
    queries = []
    for directory in sorted(raw.glob("*/scores_*")):
        files = sorted(directory.glob("page_*.json"))
        scope = Counter()
        fields = Counter()
        populated = Counter()
        page_numbers = []
        totals = set()
        rows = 0
        files_evidence = []
        content_seen = set()
        duplicates = 0
        for path in files:
            body = path.read_bytes()
            digest = hashlib.sha256(body).hexdigest()
            obj = json.loads(body.decode("utf-8"))
            data = obj.get("data")
            if not isinstance(data, dict) or not isinstance(data.get("item"), list):
                files_evidence.append({"path": str(path), "sha256": digest, "status": "invalid_list_response"})
                continue
            items = data["item"]
            number = int(path.stem.split("_")[-1])
            page_numbers.append(number)
            total = data.get("numFound")
            if total is not None:
                totals.add(str(total))
            files_evidence.append({"path": str(path), "sha256": digest, "rows": len(items), "page": number, "reported_total": total})
            rows += len(items)
            for item in items:
                key = json.dumps(item, sort_keys=True, ensure_ascii=False)
                duplicates += key in content_seen
                content_seen.add(key)
                scope[tuple(str(item.get(k) or "未知") for k in ("local_province_name", "year", "local_type_name", "local_batch_name", "zslx_name"))] += 1
                for field, value in item.items():
                    fields[field] += 1
                    populated[field] += value not in (None, "", "-", "--")
        metadata_path = project / "data/gaokao_cn" / directory.parent.name / "meta.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
        raw_years = sorted({int(s[1]) for s in scope if s[1].isdigit()})
        max_page = max(page_numbers, default=0)
        queries.append({"directory": str(directory), "cached_rows": rows, "unique_exact_rows": len(content_seen),
                        "exact_duplicates": duplicates, "pages": len(files), "max_page": max_page,
                        "missing_page_numbers": sorted(set(range(1, max_page + 1)) - set(page_numbers)),
                        "reported_totals": sorted(totals), "reaches_200_pages": max_page >= 200,
                        "csv_declared_years": metadata.get("years", []),
                        "raw_years_not_declared_in_csv": sorted(set(raw_years) - set(metadata.get("years", []))),
                        "scopes": [{"province": s[0], "year": s[1], "category": s[2], "batch": s[3], "admission_type": s[4], "rows": n} for s, n in sorted(scope.items())],
                        "fields": {name: {"present": fields[name], "populated": populated[name]} for name in sorted(fields)},
                        "files": files_evidence})
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "project": str(project),
              "mode": "offline existing cache inventory; no new website records downloaded",
              "usage_status": "third_party_unauthorized_redistribution_not_for_commercial_release",
              "query_count": len(queries), "cached_response_files": sum(q["pages"] for q in queries),
              "cached_score_rows": sum(q["cached_rows"] for q in queries), "queries": queries}
    output.mkdir(parents=True, exist_ok=True)
    (output / "gaokao_cn_cache_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "queries"}, ensure_ascii=False, indent=2))
    for query in queries:
        print(json.dumps({k: query[k] for k in ("directory", "cached_rows", "pages", "reported_totals", "reaches_200_pages", "raw_years_not_declared_in_csv")}, ensure_ascii=False))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("reports"))
    arguments = parser.parse_args()
    run(arguments.project.resolve(), arguments.output.resolve())
