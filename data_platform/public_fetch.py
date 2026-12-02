"""Cache public retrieval responses with exact request scope and original bytes."""
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


class PublicFetcher:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.root / "requests.json"
        self.entries = json.loads(self.manifest_path.read_text(encoding="utf-8")) if self.manifest_path.exists() else []

    def fetch(self, url, label, form=None, json_body=None):
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https"):
            raise ValueError("only public HTTP(S) retrieval supported")
        escaped = urllib.parse.urlunsplit((parts.scheme, parts.netloc, urllib.parse.quote(parts.path, safe="/%"), parts.query, ""))
        identity = hashlib.sha256(json.dumps([escaped, form, json_body], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        existing = next((e for e in reversed(self.entries) if e["request_id"] == identity and e.get("status") in ("downloaded", "verification_required")), None)
        if existing and Path(existing["local_path"]).exists():
            body = Path(existing["local_path"]).read_bytes()
            if hashlib.sha256(body).hexdigest() == existing["sha256"]:
                if b"codeValue" in body and b"createimage.jsp" in body:
                    existing["status"] = "verification_required"
                    existing["error"] = "Attachment returned CAPTCHA page, not the requested data file."
                    self.manifest_path.write_text(json.dumps(self.entries, ensure_ascii=False, indent=2), encoding="utf-8")
                return existing, body
        entry = {"request_id": identity, "url": escaped, "method": "POST" if form is not None or json_body is not None else "GET", "form": form, "json_body": json_body,
                 "checked_at": datetime.now(timezone.utc).isoformat()}
        try:
            headers = {"User-Agent": "GaokaoDataAudit/1.0; public university admissions data verification"}
            data = urllib.parse.urlencode(form).encode() if form is not None else None
            if json_body is not None:
                data = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json;charset=utf-8"
            request = urllib.request.Request(escaped, data=data, headers=headers)
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read(30_000_001)
                entry["resolved_url"] = response.url
                entry["content_type"] = response.headers.get_content_type()
                entry["encoding"] = response.headers.get_content_charset()
            if len(body) > 30_000_000:
                raise ValueError("response exceeds 30MB limit")
            suffix = ".pdf" if body.startswith(b"%PDF") else ".xls" if body.startswith(bytes.fromhex("d0cf11e0")) else ".xlsx" if body.startswith(b"PK") else ".json" if body.lstrip().startswith((b"{", b"[")) else ".html"
            filename = re.sub(r"[^A-Za-z0-9_.-]", "_", label) + "_" + identity[:12] + suffix
            target = (self.root / filename).resolve()
            target.write_bytes(body)
            entry.update(status="downloaded", local_path=str(target), bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
            if b"codeValue" in body and b"createimage.jsp" in body:
                entry.update(status="verification_required", error="Attachment returned CAPTCHA page, not the requested data file.")
        except Exception as exc:
            entry.update(status="unavailable", error=type(exc).__name__ + ": " + str(exc)[:250])
            body = b""
        self.entries.append(entry)
        self.manifest_path.write_text(json.dumps(self.entries, ensure_ascii=False, indent=2), encoding="utf-8")
        time.sleep(0.35)
        return entry, body


def decode_text(body, entry=None):
    encoding = (entry or {}).get("encoding")
    if not encoding:
        match = re.search(br'charset\s*=\s*["\']?([\w-]+)', body[:4000], re.I)
        encoding = match.group(1).decode("ascii") if match else "utf-8"
    return body.decode(encoding, "strict")
