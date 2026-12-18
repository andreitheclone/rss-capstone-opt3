#!/usr/bin/env python3
"""Deterministic verifier fixtures. Writes expected decisions to evidence/rejections.jsonl."""
import json, sqlite3, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from protocol import sign
from iot_gateway import decide
OUT=Path(__file__).resolve().parents[1]/"evidence"
KEYS={"sensor-A":b"A"*32,"sensor-B":b"B"*32}; NOW=1_800_000_000_000
db=sqlite3.connect(":memory:"); db.execute("CREATE TABLE replay(device TEXT PRIMARY KEY,seq INTEGER NOT NULL)")
def msg(device,seq,temp=22,at=NOW,key=None): return sign(key or KEYS[device],{"device":device,"seq":seq,"sent_at":at,"temp_c":temp})
vectors=[]
def check(name,payload,expected):
    got,reason=decide(json.dumps(payload,separators=(",",":"),sort_keys=True).encode(),KEYS,db,NOW)
    passed=(got==expected)
    vectors.append({"test":name,"expected":expected,"decision":got,"reason":reason,"passed":passed})
check("valid_sensor_A",msg("sensor-A",1),"accepted")
check("valid_sensor_B",msg("sensor-B",1),"accepted")
x=msg("sensor-A",2); x["temp_c"]=99; check("changed_reading",x,"rejected")
check("wrong_key",msg("sensor-A",2,key=b"X"*32),"rejected")
x=msg("sensor-A",2); del x["tag"]; check("missing_tag",x,"rejected")
x=msg("sensor-A",1); check("repeated_message",x,"rejected")
check("stale_timestamp",msg("sensor-A",2,at=NOW-30_001),"rejected")
OUT.mkdir(exist_ok=True); (OUT/"test_vectors.jsonl").write_text("".join(json.dumps(v,sort_keys=True)+"\n" for v in vectors))
(OUT/"gateway_rejections.jsonl").write_text("".join(json.dumps({"event":"iot_auth_rejection","test":v["test"],"decision":v["decision"],"reason":v["reason"]},sort_keys=True)+"\n" for v in vectors if v["decision"]=="rejected"))
print("\n".join(json.dumps(v,sort_keys=True) for v in vectors))
print(f"RESULT {sum(v['passed'] for v in vectors)}/{len(vectors)} vectors passed")
if not all(v["passed"] for v in vectors): raise SystemExit(1)
