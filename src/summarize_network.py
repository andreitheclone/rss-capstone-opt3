#!/usr/bin/env python3
"""Summarize gateway JSONL logs from the plain and HMAC Mininet runs."""
import json, statistics, sys
from pathlib import Path
def read(path):
    rows=[json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    rows=[r for r in rows if r.get("decision")=="accepted"]
    if not rows: raise SystemExit(f"No accepted rows in {path}")
    devices={}
    for r in rows: devices[r.get("device","unknown")]=devices.get(r.get("device","unknown"),0)+1
    return {"accepted_messages":len(rows),"accepted_by_device":devices,"median_bytes":statistics.median(r["wire_bytes"] for r in rows),"median_gateway_us":statistics.median(r["verification_ns"] for r in rows)/1000,"median_one_way_latency_ms":statistics.median(r["latency_ms"] for r in rows)}
if len(sys.argv)!=3: raise SystemExit("usage: python3 src/summarize_network.py PLAIN.jsonl AUTH.jsonl")
result={"plain":read(sys.argv[1]),"hmac":read(sys.argv[2]),"scope":"same-VM Mininet one-way timestamp; gateway timing includes JSON/schema, HMAC (authenticated run), and replay-state handling"}
print(json.dumps(result,indent=2))
