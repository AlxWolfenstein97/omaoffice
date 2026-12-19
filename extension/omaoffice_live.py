"""OmaOffice live colors: applies a theme picked while LibreOffice is open.

OmaOffice writes live.json in its state folder; this watches it and sets the
same values through LibreOffice's configuration API, which open documents
repaint from, as when you change colors in Tools > Options. It also touches
live.alive, so OmaOffice knows LibreOffice will take the change live.
"""
import json
import os
import threading
import time

import uno
import unohelper
from com.sun.star.task import XJob

IMPL = "io.github.alxwolfenstein97.omaoffice.Live"
STATE = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"),
                     "omarchy", "omaoffice")
LIVE, ALIVE = os.path.join(STATE, "live.json"), os.path.join(STATE, "live.alive")
_started = threading.Lock()


def _mtime(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def _access(provider, path):
    arg = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
    arg.Name, arg.Value = "nodepath", path
    return provider.createInstanceWithArguments(
        "com.sun.star.configuration.ConfigurationUpdateAccess", (arg,))


def apply(ctx, data):
    provider = ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.configuration.ConfigurationProvider", ctx)
    schemes = _access(provider, data["scheme_path"])
    name = data["scheme_name"]
    if not schemes.hasByName(name):
        schemes.insertByName(name, schemes.createInstance())
    node = schemes.getByName(name)
    for role, props in data["roles"].items():
        if node.hasByName(role):
            entry = node.getByName(role)
            for key, value in props.items():
                if entry.hasByName(key):
                    entry.replaceByName(key, value)
    schemes.commitChanges()
    for path, prop, kind, value in data["props"]:
        access = _access(provider, path)
        uno.invoke(access, "replaceByName", (prop, uno.Any(kind, value)))
        access.commitChanges()
    refresh(ctx, provider)


def refresh(ctx, provider):
    """What a restart would redo: pick the icon set again for the toolkit's
    light or dark look (LibreOffice keeps the old one when GTK switches),
    and redraw every window, rulers included."""
    misc = _access(provider, "/org.openoffice.Office.Common/Misc")
    if misc.getByName("SymbolStyle") == "auto":
        for style in ("colibre", "auto"):
            misc.replaceByName("SymbolStyle", style)
            misc.commitChanges()
    frames = ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.frame.Desktop", ctx).getFrames()
    for i in range(frames.getCount()):
        window = frames.getByIndex(i).getContainerWindow()
        if window is not None:
            window.invalidate(1 | 8)  # InvalidateStyle CHILDREN | UPDATE


def watch(ctx):
    os.makedirs(STATE, exist_ok=True)
    seen = _mtime(LIVE)
    while True:
        with open(ALIVE, "w") as f:
            f.write(str(os.getpid()))
        now = _mtime(LIVE)
        if now is not None and now != seen:
            seen = now
            try:
                with open(LIVE) as f:
                    apply(ctx, json.load(f))
            except Exception as exc:  # keep watching; leave a trace for omaoffice
                with open(os.path.join(STATE, "live.error"), "w") as f:
                    f.write(repr(exc))
        time.sleep(1)


class Live(unohelper.Base, XJob):
    def __init__(self, ctx):
        self.ctx = ctx

    def execute(self, args):
        if _started.acquire(blocking=False):
            threading.Thread(target=watch, args=(self.ctx,), daemon=True).start()
        return None


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(Live, IMPL, ("com.sun.star.task.Job",))
