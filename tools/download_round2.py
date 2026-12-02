"""Download only attachments linked from inspected official undergraduate plan pages."""
import html
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from data_platform.public_fetch import PublicFetcher

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PROBES = ROOT / "data_external/round2/probes"
fetcher = PublicFetcher(ROOT / "data_external/round2/raw")
pages = [
    ("jmsu", "https://zs.jmsu.edu.cn/info/1014/3292.htm", "zs.jmsu.edu.cn_info_1014_3292.htm"),
    ("hnucm", "https://zyxy.hnucm.edu.cn/info/1013/5339.htm", "zyxy.hnucm.edu.cn_info_1013_5339.htm"),
    ("syuct", "https://zhaosheng.syuct.edu.cn/info/1047/2022.htm", "zhaosheng.syuct.edu.cn_info_1047_2022.htm"),
    ("xjut", "https://zs.xjut.edu.cn/info/1201/1221.htm", "zs.xjut.edu.cn_info_1201_1221.htm"),
    ("zstu_ky", "https://zs.ky.zstu.edu.cn/info/1014/1738.htm", "zs.ky.zstu.edu.cn_info_1014_1738.htm"),
    ("hqu", "https://zsc.hqu.edu.cn/info/1024/9112.htm", "zsc.hqu.edu.cn_info_1024_9112.htm"),
]
result = []
blocked_hosts = {urllib.parse.urlsplit(e["url"]).netloc for e in fetcher.entries
                 if e.get("status") == "verification_required"}
output = ROOT / "data_external/round2/attachments.json"
for school, page_url, filename in pages:
    text = (PROBES / filename).read_text(encoding="utf-8-sig")
    attachments = {}
    for href, label in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', text, re.S | re.I):
        label = html.unescape(re.sub(r"<[^>]+>", "", label)).strip()
        if school == "hqu":
            match = re.search(r"\b(\d{2})\s*\+\s*(.+?)\.pdf", label)
            if not match:
                continue
            label = match.group(1) + "_" + match.group(2)
        elif not re.search(r"2026.*计划.*\.xlsx?", label):
            continue
        url = urllib.parse.urljoin(page_url, html.unescape(href))
        attachments[url] = label
    for index, (url, label) in enumerate(attachments.items(), 1):
        host = urllib.parse.urlsplit(url).netloc
        if host in blocked_hosts:
            result.append({"school": school, "page_url": page_url, "label": label,
                           "url": url, "status": "skipped_verification_required_host"})
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            continue
        entry, body = fetcher.fetch(url, f"{school}_2026_{index:02}")
        result.append({"school": school, "page_url": page_url, "label": label, **entry})
        if entry["status"] == "verification_required":
            blocked_hosts.add(host)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"school": school, "label": label, "status": entry["status"], "bytes": len(body)}, ensure_ascii=False), flush=True)
output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("SAVED", len(result), "attachments", flush=True)
