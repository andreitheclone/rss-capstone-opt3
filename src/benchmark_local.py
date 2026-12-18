#!/usr/bin/env python3
"""Loopback processing comparison; use in the VM for a repeatable local cost estimate."""
import csv, json, statistics, time
from pathlib import Path
from protocol import sign
from iot_gateway import decide
ROOT=Path(__file__).resolve().parents[1]; key=b"M"*32; keys={"sensor-A":key}; N=5000; now=int(time.time()*1000)
plain={"device":"sensor-A","seq":1,"sent_at":now,"temp_c":22}
signed=sign(key,plain); plain_wire=json.dumps(plain,separators=(",",":"),sort_keys=True).encode(); signed_wire=json.dumps(signed,separators=(",",":"),sort_keys=True).encode()
db=__import__('sqlite3').connect(":memory:"); db.execute("CREATE TABLE replay(device TEXT PRIMARY KEY,seq INTEGER NOT NULL)")
times=[]; lats=[]
for i in range(N):
    obj=sign(key,{"device":"sensor-A","seq":i+1,"sent_at":now,"temp_c":22}); wire=json.dumps(obj,separators=(",",":"),sort_keys=True).encode()
    sent=time.perf_counter_ns(); t=time.perf_counter_ns(); decision,_=decide(wire,keys,db,now); times.append((time.perf_counter_ns()-t)/1000); lats.append((time.perf_counter_ns()-sent)/1e6)
    if decision!="accepted": raise RuntimeError(decision)
out={"scope":"in-process loopback-style verifier benchmark, no UDP/WLAN","messages":N,"plain_bytes_per_message":len(plain_wire),"hmac_bytes_per_message":len(signed_wire),"hmac_verification_median_us":statistics.median(times),"hmac_end_to_end_software_median_ms":statistics.median(lats),"plain_gateway_crypto_verification_us":0,"plain_end_to_end_not_measured":True}
(ROOT/"evidence"/"benchmark_local.json").write_text(json.dumps(out,indent=2)+"\n"); print(json.dumps(out,indent=2))
