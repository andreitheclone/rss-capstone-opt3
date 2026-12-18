#!/usr/bin/env python3
"""Demonstrate durable sender counters and gateway replay floor across DB reopen."""
import json, sqlite3, tempfile
from pathlib import Path
from protocol import sign
from iot_gateway import decide
key=b"R"*32; keys={"sensor-A":key}; now=1_800_000_000_000
with tempfile.TemporaryDirectory() as td:
    sender=Path(td)/"sender.db"; gateway=Path(td)/"gateway.db"
    def next_seq():
        db=sqlite3.connect(sender); db.execute("CREATE TABLE IF NOT EXISTS seq(device TEXT PRIMARY KEY,n INTEGER)")
        row=db.execute("SELECT n FROM seq WHERE device='sensor-A'").fetchone(); n=(row[0] if row else 0)+1
        db.execute("INSERT INTO seq VALUES('sensor-A',?) ON CONFLICT(device) DO UPDATE SET n=excluded.n",(n,)); db.commit(); db.close(); return n
    def gw(payload):
        db=sqlite3.connect(gateway); db.execute("CREATE TABLE IF NOT EXISTS replay(device TEXT PRIMARY KEY,seq INTEGER NOT NULL)")
        result=decide(json.dumps(payload).encode(),keys,db,now); db.close(); return result
    sent=[next_seq(),next_seq()]
    db=sqlite3.connect(gateway); db.execute("CREATE TABLE replay(device TEXT PRIMARY KEY,seq INTEGER NOT NULL)"); db.commit(); db.close()
    accepted=[]
    for n in (10,11): accepted.append(gw(sign(key,{"device":"sensor-A","seq":n,"sent_at":now,"temp_c":21}))[0])
    reset=gw(sign(key,{"device":"sensor-A","seq":1,"sent_at":now,"temp_c":21}))
    result={"sender_sequences_after_two_process_style_reopens":sent,"gateway_after_reopen":accepted,"reset_sequence_decision":reset,"passed":sent==[1,2] and accepted==["accepted","accepted"] and reset==("rejected","old_or_repeated_sequence")}
    print(json.dumps(result,indent=2)); (Path(__file__).resolve().parents[1]/"evidence"/"reboot_test.json").write_text(json.dumps(result,indent=2)+"\n")
    if not result["passed"]: raise SystemExit(1)
