"""A tiny Wayland client: what windows.py, look.py and clipboard.py need to talk to the COSMIC compositor.

    with Client() as wl:                      connects and reads the list of what the compositor offers
        thing = wl.bind("some_interface")     start using one of those
        wl.send(thing, opcode, payload)       a request
        wl.roundtrip(handler)                 handler(object id, opcode, payload) for every event until all is answered

Pure Python, no extra packages. The connection is always closed, also when something goes wrong.
"""
import array
import os
import select
import socket
import struct

_DISPLAY, _REGISTRY, _SYNC = 1, 2, 3  # object ids; new ones start at 4


def uint(*values):
    """Numbers as the wire wants them."""
    return struct.pack(f"<{len(values)}I", *values)


def read_uint(payload, offset=0):
    return struct.unpack_from("<I", payload, offset)[0]


def text(value):
    """A string as the wire wants it: length, bytes, a zero, padded to 4."""
    raw = value.encode() + b"\0"
    return uint(len(raw)) + raw + b"\0" * (-len(raw) % 4)


_INVISIBLE = dict.fromkeys([0x200E, 0x200F, 0x061C, *range(0x202A, 0x202F), *range(0x2066, 0x206A)])


def read_text(payload, offset=0):
    """(string, offset just after it). Without the invisible signs Chrome puts around an Arabic title: with them "- YouTube" was not the end any more."""
    size = read_uint(payload, offset)
    start = offset + 4
    return payload[start:start + max(size - 1, 0)].decode("utf-8", "replace").translate(_INVISIBLE), start + size + (-size % 4)


class Client:
    def __init__(self):
        path = os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
        self._buffer = b""
        self._last_id = _SYNC
        self.offers = {}  # interface -> (name, version)
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.socket.settimeout(2.0)
            self.socket.connect(path)
            self.send(_DISPLAY, 1, uint(_REGISTRY))  # get_registry
            self.roundtrip(self._on_offer)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def close(self):
        self.socket.close()

    def _on_offer(self, obj, op, payload):
        if obj == _REGISTRY and op == 0:
            interface, offset = read_text(payload, 4)
            self.offers[interface] = (read_uint(payload), read_uint(payload, offset))

    def has(self, *interfaces):
        return all(i in self.offers for i in interfaces)

    def new_id(self):
        self._last_id += 1
        return self._last_id

    def bind(self, interface, version=1):
        obj = self.new_id()
        self.send(_REGISTRY, 0, uint(self.offers[interface][0]) + text(interface) + uint(version, obj))
        return obj

    def send(self, obj, opcode, payload=b"", fd=None):
        message = uint(obj, ((8 + len(payload)) << 16) | opcode) + payload
        if fd is None:
            self.socket.sendall(message)
        else:  # a file handed over to the compositor
            self.socket.sendmsg([message], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [fd]))])

    def _messages(self):
        """(object, opcode, payload) of every complete message that has arrived."""
        while len(self._buffer) >= 8:
            obj, word = struct.unpack_from("<II", self._buffer)
            size, op = word >> 16, word & 0xFFFF
            if len(self._buffer) < size:
                return
            payload, self._buffer = self._buffer[8:size], self._buffer[size:]
            if obj == _DISPLAY and op == 0:
                raise RuntimeError("wayland error: " + repr(payload))
            yield obj, op, payload

    def listen(self, handler, done):
        """Hand every event to handler until done() is true. Raises if the compositor goes silent for 2 s or hangs up."""
        while True:
            for event in self._messages():
                handler(*event)
                if done():
                    return
            if done():
                return
            if not (chunk := self.socket.recv(65536)):
                raise RuntimeError("compositor closed the connection")
            self._buffer += chunk

    def arrived(self, handler):
        """Hand over what has come in, without waiting."""
        while select.select([self.socket], [], [], 0)[0]:
            if not (chunk := self.socket.recv(65536)):
                raise RuntimeError("compositor closed the connection")
            self._buffer += chunk
        for event in self._messages():
            handler(*event)

    def roundtrip(self, handler=lambda *_event: None):
        """Everything sent so far has been handled by the compositor, and its events by handler."""
        answered = []

        def on_event(obj, op, payload):
            if obj == _SYNC and op == 0:
                answered.append(True)
            else:
                handler(obj, op, payload)

        self.send(_DISPLAY, 0, uint(_SYNC))
        self.listen(on_event, lambda: answered)
