"""Read the text the user copied (clipboard), on COSMIC/Wayland, read only.

Uses the compositor's data-control protocol, so no extra packages (wl-clipboard is
not installed). It only READS the clipboard; it never writes to it.
"""
import os
import select
import time

from .wayland import Client, read_text as read_string, read_uint, text, uint

MIMES = ("text/plain;charset=utf-8", "text/plain", "UTF8_STRING", "STRING", "TEXT")
MAX_BYTES = 20000
_MANAGER = "zwlr_data_control_manager_v1"
_COPIED, _SELECTED = 1, 3  # the event that says what is on the clipboard / what is selected right now


def read_text(source="clipboard", limit=MAX_BYTES):
    """Text (up to `limit` bytes), "" if empty or not text. `source` is "clipboard" (what was copied) or "primary"
    (what is selected right now, no copy needed). Raises RuntimeError if unsupported."""
    primary = source == "primary"
    with Client() as wl:
        if not wl.has(_MANAGER, "wl_seat"):
            raise RuntimeError("this desktop does not let me read the clipboard")
        if primary and wl.offers[_MANAGER][1] < 2:
            raise RuntimeError("this desktop cannot read the selection, only the clipboard")
        offer, kinds = _current_offer(wl, 2 if primary else 1, _SELECTED if primary else _COPIED)
        kind = next((m for m in MIMES if m in kinds), None)
        return _receive(wl, offer, kind, limit) if kind else ""  # else: empty, an image, a file...


def _current_offer(wl, version, wanted):
    """(id, kinds of data) of what is copied or selected."""
    manager, seat, device = wl.bind(_MANAGER, version), wl.bind("wl_seat"), wl.new_id()
    wl.send(manager, 1, uint(device, seat))  # get_data_device
    offers, current = {}, []

    def on_event(obj, op, payload):
        if obj == device and op == 0:
            offers[read_uint(payload)] = []
        elif obj == device and op == wanted:
            current[:] = [read_uint(payload)]
        elif obj in offers and op == 0:
            offers[obj].append(read_string(payload)[0])

    wl.roundtrip(on_event)
    if not current:
        wl.roundtrip(on_event)
    offer = current[0] if current else 0
    return offer, offers.get(offer, [])


def _receive(wl, offer, kind, limit=MAX_BYTES):
    """The app that owns the text writes it into a pipe; wait at most 2 s for it."""
    readable, writable = os.pipe()
    try:
        try:
            wl.send(offer, 0, text(kind), fd=writable)
        finally:
            os.close(writable)  # only the other side may keep it open, or the end never comes
        wl.roundtrip()
        data, end = b"", time.monotonic() + 2.0
        while len(data) < limit and select.select([readable], [], [], max(0.0, end - time.monotonic()))[0]:
            if not (chunk := os.read(readable, 65536)):
                break
            data += chunk
    finally:
        os.close(readable)
    return data[:limit].decode("utf-8", "replace").strip()
