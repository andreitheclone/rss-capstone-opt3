#!/usr/bin/env python3
"""Session 3 UDP gateway copy with HMAC, freshness and persistent replay checks."""
import argparse, hmac, json, signal, socket, sqlite3, time
from pathlib import Path
from protocol import FIELDS, canonical, tag_for

RUNNING = True

def shutdown(_sig, _frame):
    global RUNNING
    RUNNING = False

def load_keys(directory):
    result = {}
    for path in Path(directory).glob("*.key"):
        result[path.stem] = bytes.fromhex(path.read_text().strip())
    return result

def decide(raw, keys, db, now_ms=None, window_ms=30_000):
    """Return (decision, detail); update last-sequence only after full validation."""
    now_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    try:
        obj = json.loads(raw.decode("utf-8"))
    except Exception:
        return "rejected", "invalid_json"
    if not isinstance(obj, dict):
        return "rejected", "invalid_schema"
    if "tag" not in obj:
        return "rejected", "missing_tag"
    if set(obj) != set(FIELDS) | {"tag"}:
        return "rejected", "invalid_schema"
    device = obj.get("device")
    if not isinstance(device, str) or device not in keys:
        return "rejected", "unknown_device"
    if type(obj["seq"]) is not int or obj["seq"] < 1:
        return "rejected", "invalid_sequence"
    if type(obj["sent_at"]) is not int:
        return "rejected", "invalid_timestamp"
    if type(obj["temp_c"]) not in (int, float) or not -50 <= obj["temp_c"] <= 150:
        return "rejected", "invalid_reading"
    if not isinstance(obj["tag"], str) or len(obj["tag"]) != 64:
        return "rejected", "missing_or_invalid_tag"
    expected = tag_for(keys[device], obj)
    if not hmac.compare_digest(expected, obj["tag"]):
        return "rejected", "bad_hmac"
    if obj["sent_at"] < now_ms - window_ms or obj["sent_at"] > now_ms + 2_000:
        return "rejected", "stale_timestamp" if obj["sent_at"] < now_ms-window_ms else "future_timestamp"
    row = db.execute("SELECT seq FROM replay WHERE device=?", (device,)).fetchone()
    if row and obj["seq"] <= row[0]:
        return "rejected", "old_or_repeated_sequence"
    db.execute("INSERT INTO replay(device,seq) VALUES(?,?) ON CONFLICT(device) DO UPDATE SET seq=excluded.seq", (device, obj["seq"]))
    db.commit()
    return "accepted", "ok"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bind", default="10.0.0.2"); p.add_argument("--port", type=int, default=56830)
    p.add_argument("--keys", default="/opt/sdwn-lab/authenticated/keys")
    p.add_argument("--db", default="/opt/sdwn-lab/authenticated/gateway.sqlite")
    p.add_argument("--log", default="/opt/sdwn-lab/state/iot-gateway-auth.jsonl")
    p.add_argument("--plain", action="store_true", help="measurement baseline only; accepts unauthenticated JSON like Session 3")
    a = p.parse_args()
    global RUNNING
    signal.signal(signal.SIGTERM, shutdown); signal.signal(signal.SIGINT, shutdown)
    keys = load_keys(a.keys); Path(a.db).parent.mkdir(parents=True, exist_ok=True); Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(a.db); db.execute("CREATE TABLE IF NOT EXISTS replay(device TEXT PRIMARY KEY, seq INTEGER NOT NULL)"); db.commit()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock, open(a.log, "a", buffering=1) as log:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); sock.bind((a.bind, a.port)); sock.settimeout(1)
        print(f"AUTHENTICATED GATEWAY READY {a.bind}:{a.port}", flush=True)
        while RUNNING:
            try: raw, addr = sock.recvfrom(4096)
            except socket.timeout: continue
            except OSError: break
            start = time.perf_counter_ns()
            if a.plain:
                try:
                    obj = json.loads(raw.decode("utf-8"))
                    device = str(obj["device"])[:40]; seq = int(obj["seq"]); temp = float(obj["temp_c"]); sent_at = int(round(float(obj["sent_at"])*1000))
                    if not -50 <= temp <= 150: raise ValueError("temperature outside range")
                    decision, reason = "accepted", "plain_baseline"
                except Exception:
                    obj = {}; device = None; seq = None; temp = None; sent_at = None
                    decision, reason = "rejected", "invalid_plain_telemetry"
            else:
                decision, reason = decide(raw, keys, db)
                try: obj = json.loads(raw.decode("utf-8"))
                except Exception: obj = {}
                sent_at = obj.get("sent_at")
                if isinstance(sent_at, (int,float)) and sent_at < 100_000_000_000: sent_at *= 1000
                device = obj.get("device"); seq = obj.get("seq"); temp = obj.get("temp_c")
            verify_ns = time.perf_counter_ns()-start
            received_ms=int(time.time()*1000)
            record = {"decision":decision,"reason":reason,"src_ip":addr[0],"wire_bytes":len(raw),"verification_ns":verify_ns,"received_ms":received_ms}
            if device is not None: record["device"]=device
            if seq is not None: record["seq"]=seq
            if temp is not None: record["temp_c"]=temp
            if sent_at is not None:
                record["sent_at_ms"]=int(sent_at); record["latency_ms"]=received_ms-int(sent_at)
            log.write(json.dumps(record, sort_keys=True)+"\n")
            print(json.dumps(record, sort_keys=True), flush=True)
    db.close()

if __name__ == "__main__": main()
