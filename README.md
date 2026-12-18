# Authenticated IoT telemetry — clean start

This workspace was built from the unmodified Session 3 `iot_sender.py` and `iot_gateway.py` in `~/Downloads/SDWN_Lab_4_Scenarios/SDWN_Four_Scenarios_FINAL/sdwn-lab/scripts/`. The originals are in `originals/`; authenticated copies are in `src/`. Nothing here depends on any other hand-in.

## 1. Prepare the VM copy

Copy this folder into your Ubuntu course VM if it is not already shared. In a terminal, from this folder:

```bash
cd ~/iot-authenticated-lab
python3 src/init_keys.py
python3 src/test_vectors.py
python3 src/test_reboot.py
python3 src/benchmark_local.py
diff -u originals/iot_sender.py src/iot_sender.py > evidence/sender.diff || true
diff -u originals/iot_gateway.py src/iot_gateway.py > evidence/gateway.diff || true
```

The initializer creates one independent 256-bit key per sensor under `keys/`, with directory mode 0700 and key mode 0600. Keep `keys/` private and out of your hand-in. Test vectors use fixed test-only keys. They write `evidence/test_vectors.jsonl` and `evidence/gateway_rejections.jsonl`; the reboot test writes `evidence/reboot_test.json`.

The signed canonical bytes are compact sorted JSON containing exactly `device`, `seq`, `sent_at` (integer milliseconds), and `temp_c`. The gateway compares tags using `hmac.compare_digest`, rejects timestamps older than 30 seconds or over 2 seconds in the future, and commits each accepted sequence number to SQLite before accepting another message. Sender sequence counters also persist in SQLite.

## 2. Start the Session 3 topology

Use Lab 3 Scenario 4 for the normal setup. Open four terminal tabs. In Terminal D, set the source project path and stage the supplied lab, then perform the guide's preflight and cleanup:

```bash
SRC="$HOME/Downloads/SDWN_Lab_4_Scenarios/SDWN_Four_Scenarios_FINAL/sdwn-lab"
ls -l "$SRC/topology.py"
sudo install -d -m 755 /opt/sdwn-lab
sudo cp -a "$SRC/." /opt/sdwn-lab/
sudo install -m 644 /opt/sdwn-lab/scripts/sdwn_learning.py /opt/pox/ext/sdwn_learning.py
sudo systemctl start openvswitch-switch
sudo systemctl stop suricata
sudo ip link del mon-ovs 2>/dev/null || true
sudo mn -c
bash /opt/sdwn-lab/scripts/preflight.sh
sudo bash /opt/sdwn-lab/scripts/prepare_sensor.sh
sudo suricata -T -c /opt/sdwn-lab/config/suricata.yaml -S /opt/sdwn-lab/config/suricata.rules -l /var/log/suricata-sdwn
```

Continue only if `preflight.sh` and Suricata's configuration check succeed. In Terminal A start POX; in Terminal B start Mininet-WiFi:

```bash
# Terminal A
cd /opt/pox
python3 pox.py openflow.of_01 --address=127.0.0.1 --port=6633 sdwn_learning
```

```bash
# Terminal B
sudo env PYTHONPATH=/opt/mininet-wifi "$HOME/mininet-wifi-venv/bin/python" /opt/sdwn-lab/topology.py
```

At `mininet-wifi>`, check `nodes`, `sta1 ping -c 4 sta2`, and `sta3 ping -c 4 sta2`. Both pings must work before sending telemetry. In the Mininet prompt, `sta1` is sensor-A, `sta2` is the gateway (`10.0.0.2`), and `sta3` is sensor-B.

From a normal Ubuntu terminal, stage the clean project (adjust the source path if your VM has a different shared folder):

```bash
sudo install -d -m 755 /opt/sdwn-lab/authenticated
sudo cp -a "$HOME/iot-authenticated-lab/src" /opt/sdwn-lab/authenticated/
sudo install -d -m 700 /opt/sdwn-lab/authenticated/keys
sudo cp -n "$HOME/iot-authenticated-lab/keys/"*.key /opt/sdwn-lab/authenticated/keys/
sudo chmod 700 /opt/sdwn-lab/authenticated/keys
sudo chmod 600 /opt/sdwn-lab/authenticated/keys/*.key
sudo install -d -m 755 /opt/sdwn-lab/state
```

If the VM is not sharing this host directory, copy `iot-authenticated-lab` into the VM first (for example with the VM shared-folder mechanism), then run these commands there. Provision the keys securely in a real deployment; this lab copy operation is only for the isolated classroom VM.

## 3. Run two enrolled sensors

At `mininet-wifi>`:

```text
sta2 sh -c 'python3 -u /opt/sdwn-lab/authenticated/src/iot_gateway.py --bind 10.0.0.2 --port 56830 --keys /opt/sdwn-lab/authenticated/keys --db /opt/sdwn-lab/authenticated/gateway.sqlite --log /opt/sdwn-lab/state/iot-gateway-auth.jsonl > /opt/sdwn-lab/state/iot-gateway-auth-console.log 2>&1 & echo $! > /opt/sdwn-lab/state/iot-gateway-auth.pid'
sta1 python3 /opt/sdwn-lab/authenticated/src/iot_sender.py --device sensor-A --keys /opt/sdwn-lab/authenticated/keys --state /opt/sdwn-lab/authenticated/sender.sqlite --count 5 --interval 0.4 --temp 22
sta3 python3 /opt/sdwn-lab/authenticated/src/iot_sender.py --device sensor-B --keys /opt/sdwn-lab/authenticated/keys --state /opt/sdwn-lab/authenticated/sender.sqlite --count 5 --interval 0.4 --temp 24
```

The shared SQLite sender DB is keyed by device name. Production sensors should each have their own protected counter store. In a separate Ubuntu terminal, inspect the gateway log with `sudo tail -n 20 /opt/sdwn-lab/state/iot-gateway-auth.jsonl`; valid packets show `decision: accepted`. Rejections create one JSONL record each with a reason.

## 4. Exercise rejections and reboot behavior

Run the local test vector script from Step 1; it checks valid A and B messages, changed reading, wrong key, missing tag, repeated message and stale timestamp. To exercise actual sender and gateway processes over localhost UDP in your VM, run `python3 src/run_local_demo.py`; it checks all six readings are accepted. The gateway's live JSONL log uses the same decision/reason format. `test_reboot.py` demonstrates persistent sender counter state and rejection of a counter reset by the gateway. Do not delete `gateway.sqlite` during a sensor reboot; if a real sensor loses its counter, re-enroll it with a new key/identity or recover a securely stored counter. Never reset the gateway replay database to accommodate a reboot.

## 5. Measure cost

`python3 src/benchmark_local.py` measures serialized payload bytes and in-process verifier cost. For the requested network measurement, run two equal 100-message rounds through Mininet. First stop the HMAC gateway if it is running. In Terminal D, stage the current gateway and clear old benchmark logs and state so runs do not mix:

```bash
sudo cp "$HOME/iot-authenticated-lab/src/iot_gateway.py" /opt/sdwn-lab/authenticated/src/iot_gateway.py
sudo rm -f /opt/sdwn-lab/state/plain.jsonl /opt/sdwn-lab/state/auth.jsonl
sudo rm -f /opt/sdwn-lab/authenticated/plain.sqlite /opt/sdwn-lab/authenticated/benchmark-auth.sqlite /opt/sdwn-lab/authenticated/benchmark-sender.sqlite
```

Start the supplied gateway's explicit **plain measurement mode** (no security; isolated lab only):

```text
sta2 sh -c 'python3 -u /opt/sdwn-lab/authenticated/src/iot_gateway.py --plain --bind 10.0.0.2 --port 56830 --keys /opt/sdwn-lab/authenticated/keys --db /opt/sdwn-lab/authenticated/plain.sqlite --log /opt/sdwn-lab/state/plain.jsonl > /opt/sdwn-lab/state/plain-console.log 2>&1 & echo $! > /opt/sdwn-lab/state/bench.pid'
sta2 sh -c 'for i in $(seq 1 50); do grep -q READY /opt/sdwn-lab/state/plain-console.log && exit 0; sleep 0.1; done; exit 1'
sta1 python3 /opt/sdwn-lab/scripts/iot_sender.py --device sensor-A --count 100 --interval 0.01 --temp 22
sta3 python3 /opt/sdwn-lab/scripts/iot_sender.py --device sensor-B --count 100 --interval 0.01 --temp 24
sta2 sh -c 'kill "$(cat /opt/sdwn-lab/state/bench.pid)"'
```

Back in Terminal D, save the plain log into the project evidence directory and clear the lab log path:

```bash
sudo cp /opt/sdwn-lab/state/plain.jsonl "$HOME/iot-authenticated-lab/evidence/plain.jsonl"
sudo rm -f /opt/sdwn-lab/state/auth.jsonl
```

At the Mininet prompt, start an authenticated gateway with its own replay DB and log, then repeat with authenticated senders for both stations. Do not mix the two runs in one log or reuse the same replay DB.

```text
sta2 sh -c 'python3 -u /opt/sdwn-lab/authenticated/src/iot_gateway.py --bind 10.0.0.2 --port 56830 --keys /opt/sdwn-lab/authenticated/keys --db /opt/sdwn-lab/authenticated/benchmark-auth.sqlite --log /opt/sdwn-lab/state/auth.jsonl > /opt/sdwn-lab/state/auth-console.log 2>&1 & echo $! > /opt/sdwn-lab/state/bench.pid'
sta2 sh -c 'for i in $(seq 1 50); do grep -q READY /opt/sdwn-lab/state/auth-console.log && exit 0; sleep 0.1; done; exit 1'
sta1 python3 /opt/sdwn-lab/authenticated/src/iot_sender.py --device sensor-A --keys /opt/sdwn-lab/authenticated/keys --state /opt/sdwn-lab/authenticated/benchmark-sender.sqlite --count 100 --interval 0.01 --temp 22
sta3 python3 /opt/sdwn-lab/authenticated/src/iot_sender.py --device sensor-B --keys /opt/sdwn-lab/authenticated/keys --state /opt/sdwn-lab/authenticated/benchmark-sender.sqlite --count 100 --interval 0.01 --temp 24
sta2 sh -c 'kill "$(cat /opt/sdwn-lab/state/bench.pid)"'
```

Copy the authenticated log from Terminal D, then summarize both:

```bash
python3 src/summarize_network.py evidence/plain.jsonl evidence/auth.jsonl
```

The summarizer reports median bytes/message, gateway processing μs/message, and one-way timestamp latency ms/message for accepted packets. The timestamp is taken at each sender and gateway on the same VM; it is not RTT. Report the sample count and VM conditions. The plain gateway mode deliberately has no authentication and must only be used for this isolated comparison. The plain sender and unmodified gateway remain in `originals/` as your baseline reference.

## 6. Explain scale and compare TLS

For 100 devices, enroll each identity with an independently generated random key, deliver it over a protected provisioning channel, store only that sensor's key on the sensor, and keep the gateway key map in a restricted secret manager/HSM-backed store with rotation and audit. The VM's filesystem is shared across Mininet nodes and does not model sensor isolation.

| Protection | HMAC per message | TLS channel |
|---|---|---|
| Integrity | Authenticates each signed telemetry object | Authenticates records on that connection |
| Sender identity | Gateway maps enrolled device ID to its unique key | Server certificate identifies gateway; sensor identity needs client certificates or application credentials |
| Confidentiality | None; JSON remains readable | Yes, for the live channel |
| Replay across reconnects | Sequence and durable gateway state detect it | TLS record sequencing protects a session; durable application replay state is still needed across sessions |
| Cost | 32-byte tag (64 printable hex characters), extra JSON/schema/HMAC work, per-device keys | Handshake traffic and per-record framing/tag; TCP/TLS state and certificate management |

Session 4's TLS record authentication is a channel property and does not replace the per-sensor enrollment and durable application sequence checks used here.

## Hand-in checklist

- `src/iot_sender.py` and `src/iot_gateway.py`: edited copies.
- `evidence/sender.diff` and `evidence/gateway.diff`: diffs against the untouched originals.
- `evidence/test_vectors.jsonl`, `evidence/gateway_rejections.jsonl`: fixture results and rejection reasons.
- `evidence/reboot_test.json`: counter restart result.
- `evidence/local_udp_demo.json`: generated when the localhost UDP demo is run in the VM.
- `evidence/benchmark_local.json`: local overhead estimate; replace/supplement it with VM network measurements.
- `src/summarize_network.py`: summarizes fresh plain and authenticated gateway logs.
- Do not include `keys/` or SQLite databases in the submission.
