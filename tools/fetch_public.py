import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from data_platform.public_fetch import PublicFetcher, decode_text

parser = argparse.ArgumentParser()
parser.add_argument("url")
parser.add_argument("--label", required=True)
parser.add_argument("--form")
parser.add_argument("--out", default="data_external/round2/raw")
args = parser.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
entry, body = PublicFetcher(args.out).fetch(args.url, args.label, json.loads(args.form) if args.form else None)
print(json.dumps(entry, ensure_ascii=False))
if body.lstrip().startswith((b"{", b"[")):
    obj = json.loads(body)
    print(json.dumps(obj, ensure_ascii=False)[:6500])
