"""Low-frequency public portal discovery, recording failures without circumvention."""
import hashlib
import html
import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path


def run(config: Path, output: Path):
    portals = json.loads(config.read_text(encoding="utf-8"))
    output.mkdir(parents=True, exist_ok=True)
    pages = output / "portal_pages"
    pages.mkdir(exist_ok=True)

    def check(item):
        province, url = item
        entry = {"province": province, "url": url, "checked_at": datetime.now(timezone.utc).isoformat(),
                 "coverage_status": "discovery_only_not_data_coverage"}
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "GaokaoDataAudit/1.0; public-source discovery"})
            with urllib.request.urlopen(request, timeout=12) as response:
                body = response.read(2_000_001)
                entry["resolved_url"] = response.url
                declared = response.headers.get_content_charset()
            if len(body) > 2_000_000:
                raise ValueError("homepage exceeds size limit")
            guessed = re.search(br'charset\s*=\s*["\']?([\w-]+)', body[:3000], re.I)
            encoding = declared or (guessed.group(1).decode("ascii") if guessed else "utf-8")
            text = body.decode(encoding, "replace")
            candidates = []
            for href, label in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', text, re.S | re.I):
                label = html.unescape(re.sub(r"<[^>]+>", "", label)).strip()
                if re.search(r"一分一段|分数段|逐分段|成绩分布|投档|招生计划|录取控制|普通高考", label):
                    link = urllib.parse.urljoin(entry["resolved_url"], html.unescape(href))
                    if urllib.parse.urlsplit(link).scheme in ("http", "https"):
                        candidates.append({"label": label[:180], "url": link, "status": "discovered_not_downloaded"})
            local = pages / f"{province}.html"
            local.write_bytes(body)
            entry.update(status="reachable", local_path=str(local.resolve()), sha256=hashlib.sha256(body).hexdigest(), candidates=candidates[:40])
        except Exception as exc:
            entry.update(status="unavailable", error=type(exc).__name__ + ": " + str(exc)[:200], candidates=[])
        return entry

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(check, portals.items()))
    (output / "province_source_checks.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"provinces": len(results), "reachable_portals": sum(x["status"] == "reachable" for x in results),
            "candidate_links": sum(len(x["candidates"]) for x in results), "note": "门户可访问不等于数据已获取；错误原样保留，不绕过登录或访问限制。"}
