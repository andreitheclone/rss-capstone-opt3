#!/usr/bin/env python3
"""Create unique 256-bit classroom keys for the enrolled sensors."""
import argparse, os, secrets
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument("--directory",default="keys"); a=p.parse_args()
d=Path(a.directory); d.mkdir(parents=True,exist_ok=True); os.chmod(d,0o700)
for name in ("sensor-A","sensor-B"):
    f=d/(name+".key")
    if not f.exists(): f.write_text(secrets.token_hex(32)+"\n"); os.chmod(f,0o600)
print(f"Enrolled keys available in {d} (directory 0700, key files 0600); existing keys were preserved")
