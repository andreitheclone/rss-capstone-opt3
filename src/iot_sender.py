#!/usr/bin/env python3
"""Session 3 sender copy that signs each reading with its enrolled device key."""
import argparse, json, socket, sqlite3, time
from pathlib import Path
from protocol import sign

def main():
    p=argparse.ArgumentParser(description="Authenticated simulated IoT sender")
    p.add_argument("--device",required=True); p.add_argument("--target",default="10.0.0.2"); p.add_argument("--port",type=int,default=56830)
    p.add_argument("--count",type=int,default=5); p.add_argument("--interval",type=float,default=.4); p.add_argument("--temp",type=float,default=23.)
    p.add_argument("--keys",default="/opt/sdwn-lab/authenticated/keys"); p.add_argument("--state",default="/opt/sdwn-lab/authenticated/sender.sqlite")
    a=p.parse_args()
    if a.target not in ("10.0.0.2","127.0.0.1"): p.error("target must be the lab gateway or localhost")
    if not 1<=a.count<=100 or not .01<=a.interval<=5: p.error("count must be 1..100; interval .01..5")
    keypath=Path(a.keys)/(a.device+".key")
    if not keypath.exists(): p.error("no enrolled key for device")
    key=bytes.fromhex(keypath.read_text().strip()); Path(a.state).parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(a.state); db.execute("CREATE TABLE IF NOT EXISTS counters(device TEXT PRIMARY KEY,seq INTEGER NOT NULL)"); db.commit()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        for _ in range(a.count):
            row=db.execute("SELECT seq FROM counters WHERE device=?",(a.device,)).fetchone(); seq=(row[0] if row else 0)+1
            db.execute("INSERT INTO counters VALUES(?,?) ON CONFLICT(device) DO UPDATE SET seq=excluded.seq",(a.device,seq)); db.commit()
            message=sign(key,{"device":a.device,"seq":seq,"sent_at":int(time.time()*1000),"temp_c":a.temp})
            sock.sendto(json.dumps(message,separators=(",",":"),sort_keys=True).encode(),(a.target,a.port)); time.sleep(a.interval)
    db.close(); print(f"SENT {a.count} authenticated readings from {a.device} to {a.target}:{a.port}",flush=True)

if __name__=="__main__": main()
