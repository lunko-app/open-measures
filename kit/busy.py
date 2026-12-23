"""What else the computer did during a question: programs that build code, and how much of the processor was taken by everybody.
Time and energy are read from quiet questions only. Windows and Linux; elsewhere nothing is recorded and every question counts as quiet."""
import ctypes
import os
import threading
import time

BUILDERS = {"cargo", "rustc", "cl", "link", "lld", "lld-link", "rust-lld", "ld", "cc1", "cc1plus", "gcc", "g++", "clang", "clang++", "clang-cl", "ninja", "cmake",
            "msbuild", "javac", "kotlinc", "swiftc", "makensis"}
EVERY = 2.0


def _names_windows():
    class Entry(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("usage", ctypes.c_uint32), ("pid", ctypes.c_uint32), ("heap", ctypes.c_size_t), ("module", ctypes.c_uint32),
                    ("threads", ctypes.c_uint32), ("parent", ctypes.c_uint32), ("priority", ctypes.c_int32), ("flags", ctypes.c_uint32), ("name", ctypes.c_wchar * 260)]
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    entry = Entry()
    entry.size = ctypes.sizeof(Entry)
    snapshot = ctypes.c_void_p(k.CreateToolhelp32Snapshot(2, 0))
    out, there = [], k.Process32FirstW(snapshot, ctypes.byref(entry))
    while there:
        out.append(entry.name)
        there = k.Process32NextW(snapshot, ctypes.byref(entry))
    k.CloseHandle(snapshot)
    return out


def _times_windows():
    idle, kernel, user = ctypes.c_uint64(), ctypes.c_uint64(), ctypes.c_uint64()
    ctypes.WinDLL("kernel32").GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    return idle.value, kernel.value + user.value                   # the time of the kernel holds the idle time


def _names_linux():
    out = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/comm", encoding="utf-8", errors="replace") as f:
                out.append(f.read().strip())
        except OSError:
            continue
    return out


def _times_linux():
    with open("/proc/stat", encoding="utf-8") as f:
        numbers = [int(n) for n in f.readline().split()[1:9]]
    return numbers[3] + numbers[4], sum(numbers)


class Busy:
    def __init__(self, rented=False):
        """`rented`: whatever else a rented machine does is part of the offer, so its load is written down and excuses nothing"""
        self.rented, self.rows, self.ends = rented, [], threading.Event()
        self.names, self.times = (_names_windows, _times_windows) if os.name == "nt" else (_names_linux, _times_linux) if os.path.exists("/proc/stat") else (None, None)

    def start(self):
        if self.names:
            threading.Thread(target=self._read, daemon=True).start()
        return self

    def _read(self):
        idle, whole = self.times()
        while not self.ends.wait(EVERY):
            try:
                building = sum(n.lower().removesuffix(".exe") in BUILDERS for n in self.names())
                now_idle, now_whole = self.times()
            except OSError:
                continue
            taken = 100 * (1 - (now_idle - idle) / (now_whole - whole)) if now_whole > whole else 0
            idle, whole = now_idle, now_whole
            self.rows.append((time.monotonic(), building, taken))

    def between(self, began, ended):
        """The most programs that built code at once, and the mean share of the processor that was taken, in per cent"""
        rows = [r for r in self.rows if began - EVERY <= r[0] <= ended + EVERY]
        if not rows:
            return None
        return {"builders": max(r[1] for r in rows), "processor": round(sum(r[2] for r in rows) / len(rows)), **({"rented": True} if self.rented else {})}

    def stop(self):
        self.ends.set()
