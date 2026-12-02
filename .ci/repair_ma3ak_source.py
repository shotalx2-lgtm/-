#!/usr/bin/env python3
from pathlib import Path
import re

root = Path("MA3AK-Android/app/src/main/java/com/ma3ak/app/MainActivity.kt")
if not root.exists():
    raise SystemExit(f"Missing source file: {root}")

lines = root.read_text(encoding="utf-8").splitlines()
seen_imports = set()
filtered = []
for line in lines:
    if line.startswith("import "):
        if line in seen_imports:
            continue
        seen_imports.add(line)
    filtered.append(line)

targets = {
    "openQrImage": re.compile(r"^\s*private\s+val\s+openQrImage\s*="),
    "chooseQrImage": re.compile(r"^\s*fun\s+chooseQrImage\s*\("),
    "clearScannedQr": re.compile(r"^\s*fun\s+clearScannedQr\s*\("),
}

result = []
seen_members = set()
i = 0
while i < len(filtered):
    line = filtered[i]
    key = next((name for name, pattern in targets.items() if pattern.match(line)), None)
    if key is None:
        result.append(line)
        i += 1
        continue

    # Capture a full Kotlin declaration, including multiline lambda/function bodies.
    block = [line]
    depth = line.count("{") - line.count("}")
    j = i + 1
    while depth > 0 and j < len(filtered):
        block.append(filtered[j])
        depth += filtered[j].count("{") - filtered[j].count("}")
        j += 1

    if key not in seen_members:
        seen_members.add(key)
        result.extend(block)
    i = j

root.write_text("\n".join(result) + "\n", encoding="utf-8")
print("MA3AK source repair completed")
print("Unique imports:", len(seen_imports))
print("Retained QR declarations:", ", ".join(sorted(seen_members)))
