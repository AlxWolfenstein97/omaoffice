"""OmaOffice live check: the extension sets exactly what the settings-file
write puts on disk, and its package builds. Run from check.sh's fixture
environment (OMAOFFICE_HOME, OMARCHY_PATH with a "fixture" theme).
"""
import py_compile
import re
import sys
import zipfile
import xml.dom.minidom
from pathlib import Path

here = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(here / "lib"))
import omaoffice  # noqa: E402

fail = []
palette = omaoffice.palette_from_theme("fixture")
payload = omaoffice.live_payload(palette)
items = "".join(omaoffice.owned_items(palette))

for role, props in payload["roles"].items():
    node = re.search(rf'<node oor:name="{role}">(.*?)</node>', items)
    if not node:
        fail.append(f"{role} not in the xcu write")
        continue
    for key, value in props.items():
        disk = re.search(rf'<prop oor:name="{key}" oor:op="fuse"><value>([^<]*)</value>', node.group(1))
        want = str(value).lower() if isinstance(value, bool) else str(value)
        if not disk or disk.group(1) != want:
            fail.append(f"{role}.{key}: live {want}, xcu {disk and disk.group(1)}")
for path, name, _kind, value in payload["props"]:
    disk = re.search(rf'<item oor:path="{re.escape(path)}"><prop oor:name="{name}" oor:op="fuse"><value>([^<]*)</value>', items)
    want = str(value).lower() if isinstance(value, bool) else str(value)
    if not disk or disk.group(1) != want:
        fail.append(f"{name}: live {want}, xcu {disk and disk.group(1)}")
if len(payload["roles"]) != items.count('<node oor:name=') - 1:
    fail.append("role count differs from the xcu write")

ext = here / "extension"
py_compile.compile(str(ext / "omaoffice_live.py"), doraise=True)
for f in ("description.xml", "Jobs.xcu", "META-INF/manifest.xml"):
    xml.dom.minidom.parse(str(ext / f))
names = set(zipfile.ZipFile(omaoffice.live_oxt()).namelist())
want = {"description.xml", "Jobs.xcu", "META-INF/manifest.xml", "omaoffice_live.py"}
if names != want:
    fail.append(f"oxt holds {sorted(names)}")

if fail:
    print("\n".join(fail))
    sys.exit(1)
print(f"live extension sets what the settings file gets ({len(payload['roles'])} roles, {len(payload['props'])} settings), package builds")
