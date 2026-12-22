"""Create local, disabled bench configuration with a unique shared key."""

from pathlib import Path
import json
import secrets

ROOT = Path(__file__).resolve().parents[1]
cfg = ROOT / "config/bench.local.json"
header = ROOT / "firmware/include/local.h"
if cfg.exists() or header.exists():
    raise SystemExit("Existing local settings found. No files overwritten.")
settings = json.loads((ROOT / "config/bench.example.json").read_text())
settings["key"] = secrets.token_hex(32)
template = (ROOT / "firmware/include/settings.h").read_text()
for dest, body in [
    (cfg, json.dumps(settings, indent=2)),
    (header, template.replace('KEY[] = ""', 'KEY[] = "' + settings["key"] + '"')),
]:
    with dest.open("x") as f:
        dest.chmod(0o600)
        f.write(body + "\n")
print("Local configuration created. Network and motor outputs remain disabled.")
