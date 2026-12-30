"""A see-through picture above everything in a gamescope window, through its Wayland layer (zwlr_layer_shell_v1).

It speaks the few messages of Wayland that are needed, so no library is needed. gamescope 3.17 shows the layer
point for point and does not fit it to the window, so the owner has to say how large the window is. Mouse and keyboard go through it to the game.

@relation(R-TELL-12, scope=file)
"""
import mmap
import os
import select
import socket
import struct

DISPLAY, REGISTRY = 1, 2


def _text(s: str) -> bytes:
    b = s.encode() + b"\0"
    return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)


class Layer:
    def __init__(self, name: str, size: tuple[int, int], title: str = "backseat"):
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(name if name.startswith("/") else os.path.join(os.environ["XDG_RUNTIME_DIR"], name))
        self._next, self._data, self._known, self.size, self._used, ready = REGISTRY, b"", {}, size, {}, []
        self._ready = lambda: ready.append(1)
        self._send(DISPLAY, 1, self._id(REGISTRY))
        self._send(DISPLAY, 0, self._id())                       # answers when all is told
        self._wait(lambda: "zwlr_layer_shell_v1" in self._known and "wl_shm" in self._known and "wl_compositor" in self._known)
        compositor, shm, shell = (self._bind(n, v) for n, v in (("wl_compositor", 4), ("wl_shm", 1), ("zwlr_layer_shell_v1", 4)))
        self.surface, region, self.role = self._new(), self._new(), self._new()
        self._send(compositor, 0, self.surface)
        self._send(compositor, 1, region)
        self._send(int.from_bytes(self.surface, "little"), 5, region)      # an empty region: no mouse
        self._send(shell, 0, self.role, self.surface, struct.pack("<II", 0, 3), _text(title))
        self._surface, self._role = int.from_bytes(self.surface, "little"), int.from_bytes(self.role, "little")
        self._send(self._role, 0, struct.pack("<II", *size))
        self._send(self._role, 1, struct.pack("<I", 1 | 4))      # at the top and at the left
        self._send(self._role, 2, struct.pack("<i", -1))
        self._send(self._surface, 6)
        self._wait(lambda: ready)
        w, h = self.size
        self._bytes, fd = w * h * 4, os.memfd_create("backseat")
        os.ftruncate(fd, 2 * self._bytes)
        self.memory, pool = mmap.mmap(fd, 2 * self._bytes), self._new()
        self._send(shm, 0, pool, struct.pack("<i", 2 * self._bytes), fd=fd)
        os.close(fd)
        self._pool = int.from_bytes(pool, "little")

    def _id(self, n: int | None = None) -> bytes:
        self._next = n or self._next + 1
        return struct.pack("<I", self._next)

    _new = _id

    def _bind(self, name: str, version: int) -> int:
        number, highest = self._known[name]
        new = self._new()
        self._send(REGISTRY, 0, struct.pack("<I", number), _text(name), struct.pack("<I", min(version, highest)), new)
        return int.from_bytes(new, "little")

    def _send(self, to: int, what: int, *parts: bytes, fd: int | None = None) -> None:
        body = b"".join(parts)
        message = struct.pack("<IHH", to, what, 8 + len(body)) + body
        if fd is None:
            self.s.sendall(message)
        else:
            socket.send_fds(self.s, [message], [fd])

    def _wait(self, done, seconds: float = 3) -> None:
        while not done():
            if not self.listen(seconds):
                raise OSError("this gamescope has no layer for boxes")

    def listen(self, seconds: float = 0) -> bool:
        """Take in what gamescope says. False when it says nothing."""
        if not select.select([self.s], [], [], seconds)[0]:
            return False
        new = self.s.recv(65536)
        if not new:
            raise OSError("gamescope has ended")
        self._data += new
        while len(self._data) >= 8:
            sender, what, size = struct.unpack_from("<IHH", self._data)
            if len(self._data) < size:
                break
            body, self._data = self._data[8:size], self._data[size:]
            self._heard(sender, what, body)
        return True

    def _heard(self, sender: int, what: int, body: bytes) -> None:
        if sender == DISPLAY and what == 0:
            raise OSError("gamescope refuses the layer: " + body[12:].rstrip(b"\0").decode(errors="replace"))
        if sender == REGISTRY and what == 0:
            number, n = struct.unpack_from("<II", body)
            self._known[body[8:8 + n - 1].decode()] = (number, struct.unpack_from("<I", body, len(body) - 4)[0])
        elif sender == getattr(self, "_role", None):
            if what == 1:
                raise OSError("the layer was closed")
            self._send(self._role, 6, body[:4])
            self._ready()
        elif sender in self._used and what == 0:                 # gamescope does not need it any more
            del self._used[sender]
            self._send(sender, 0)

    def show(self, picture: bytes) -> bool:
        """The whole picture: blue, green, red, alpha for each point, colours already multiplied by alpha."""
        self.listen()
        free = {0, 1} - set(self._used.values())
        if not free:
            return False                                         # try again a moment later
        half, (w, h) = free.pop(), self.size
        self.memory[half * self._bytes:(half + 1) * self._bytes] = picture
        new = self._new()                                        # gamescope never reads the same buffer twice
        self._send(self._pool, 0, new, struct.pack("<iiiiI", half * self._bytes, w, h, w * 4, 0))
        self._used[int.from_bytes(new, "little")] = half
        self._send(self._surface, 1, new, struct.pack("<ii", 0, 0))
        self._send(self._surface, 2, struct.pack("<iiii", 0, 0, *self.size))
        self._send(self._surface, 6)
        return True

    def close(self) -> None:
        self.s.close()
        self.memory.close()
