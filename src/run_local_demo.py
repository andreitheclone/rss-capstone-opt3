#!/usr/bin/env python3
"""Run actual UDP sender and gateway processes over localhost with temporary state."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent
with tempfile.TemporaryDirectory() as td:
    td=Path(td); log=td/"gateway.jsonl"; db=td/"gateway.sqlite"; senderdb=td/"sender.sqlite"
    cmd=[sys.executable,"-u",str(HERE/"iot_gateway.py"),"--bind","127.0.0.1","--port","56839","--keys",str(ROOT/"keys"),"--db",str(db),"--log",str(log)]
    gateway=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        time.sleep(.25)
        for device,temp in (("sensor-A",22),("sensor-B",24)):
            subprocess.run([sys.executable,str(HERE/"iot_sender.py"),"--device",device,"--target","127.0.0.1","--port","56839","--keys",str(ROOT/"keys"),"--state",str(senderdb),"--count","3","--interval","0.02","--temp",str(temp)],check=True)
        time.sleep(.25)
    finally:
        gateway.terminate()
        try: gateway.wait(timeout=3)
        except subprocess.TimeoutExpired: gateway.kill(); gateway.wait()
    records=[json.loads(line) for line in log.read_text().splitlines()]
    counts={d:sum(r["decision"]=="accepted" and r.get("device")==d for r in records) for d in ("sensor-A","sensor-B")}
    result={"scope":"two sender processes and gateway over localhost UDP; not Mininet WLAN","accepted_by_device":counts,"rejections":sum(r["decision"]=="rejected" for r in records),"passed":counts=={"sensor-A":3,"sensor-B":3} and not any(r["decision"]=="rejected" for r in records)}
    (ROOT/"evidence"/"local_udp_demo.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    if not result["passed"]: raise SystemExit(1)
