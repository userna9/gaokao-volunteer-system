"""Collect only publicly listed province/year scopes from WHU's official query UI."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from data_platform.public_fetch import PublicFetcher
from data_platform.audit import PROVINCES

sys.stdout.reconfigure(encoding="utf-8")
fetcher = PublicFetcher(ROOT / "data_external/round2/dynamic")
endpoint = "https://zsdata.whu.edu.cn/wzgl/wxmini/api/front/lqxx/"
result = []
for kind, years in [("zsjh", {2024, 2025, 2026}), ("lnfs", {2023, 2024, 2025})]:
    types_entry, body = fetcher.fetch(endpoint + "getType", "whu_types_" + kind, json_body={"type": kind})
    if types_entry["status"] != "downloaded":
        raise RuntimeError("Public query configuration unavailable; no guessed scopes requested")
    obj = json.loads(body)
    if obj.get("success") is not True or obj.get("code") != 200:
        raise ValueError("WHU public type query rejected")
    scopes = set()
    for key in obj["typeMap"]:
        parts = key.split("_")
        if len(parts) >= 3 and parts[0] in PROVINCES and int(parts[1]) in years:
            scopes.add((parts[0], int(parts[1])))
    for province, year in sorted(scopes, key=lambda x: (-x[1], PROVINCES.index(x[0]))):
        request = {"type": kind, "sf": province, "nf": str(year), "zslb": "全部", "klmc": "全部", "xqmc": ""}
        entry, body = fetcher.fetch(endpoint + "getList", f"whu_{kind}_{PROVINCES.index(province):02}_{year}", json_body=request)
        row = {"kind": kind, "province": province, "year": year, **entry}
        if entry["status"] == "downloaded":
            data = json.loads(body)
            if data.get("success") is not True or data.get("code") != 200 or not isinstance(data.get("list"), list):
                row.update(status="source_rejected", error="public query did not return expected list")
            else:
                records = data["list"]
                if any(r.get("sf") != province or int(r.get("nf", 0)) != year for r in records):
                    row.update(status="scope_mismatch", error="response province/year differs from request")
                else:
                    row["raw_rows"] = len(records)
                    row["ordinary_rows"] = sum(r.get("zslb") in ("普通类", "中外合作办学") and r.get("cclx") == "本科" for r in records)
        result.append(row)
        (ROOT / "data_external/round2/whu_scopes.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"kind": kind, "province": province, "year": year, "status": row["status"], "rows": row.get("raw_rows")}, ensure_ascii=False), flush=True)
        if entry["status"] == "unavailable" and any(t in entry.get("error", "") for t in ("403", "401", "412")):
            raise RuntimeError("Public endpoint access changed; stopped without bypass")
print(json.dumps({"scopes": len(result), "rows": sum(r.get("raw_rows", 0) for r in result), "ordinary_rows": sum(r.get("ordinary_rows", 0) for r in result)}, ensure_ascii=False))
