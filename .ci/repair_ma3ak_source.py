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

# Use ComposeView directly to avoid an unresolved Activity Compose extension.
result = [line for line in result if line.strip() != "import androidx.activity.compose.setContent"]
if "import androidx.compose.ui.platform.ComposeView" not in result:
    anchor = "import androidx.compose.ui.platform.LocalLayoutDirection"
    if anchor in result:
        result.insert(result.index(anchor) + 1, "import androidx.compose.ui.platform.ComposeView")
    else:
        result.insert(1, "import androidx.compose.ui.platform.ComposeView")

replaced = False
for index, line in enumerate(result):
    if "setContent { Ma3akTheme { Ma3akApp(this) } }" in line:
        indent = line[:len(line) - len(line.lstrip())]
        result[index] = indent + "setContentView(ComposeView(this).apply { setContent { Ma3akTheme { Ma3akApp(this@MainActivity) } } })"
        replaced = True
        break

if not replaced:
    raise SystemExit("Could not find the expected Compose content root to update")

root.write_text("\n".join(result) + "\n", encoding="utf-8")
print("MA3AK source repair completed")
print("Unique imports:", len(seen_imports))
print("Retained QR declarations:", ", ".join(sorted(seen_members)))
print("Compose root:", "ComposeView")
