#!/usr/bin/env python3
"""Canonical telemetry encoding and per-device HMAC-SHA256 helpers."""
import hashlib
import hmac
import json

FIELDS = ("device", "seq", "sent_at", "temp_c")

def canonical(message):
    body = {name: message[name] for name in FIELDS}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def tag_for(key, message):
    return hmac.new(key, canonical(message), hashlib.sha256).hexdigest()

def sign(key, message):
    result = {name: message[name] for name in FIELDS}
    result["tag"] = tag_for(key, result)
    return result
