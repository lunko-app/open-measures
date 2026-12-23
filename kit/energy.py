"""Energy of the graphics card, read once a second from nvidia-smi. Without such a card the numbers stay empty."""
import shutil
import subprocess
import threading
import time


class Meter:
    def __init__(self):
        self.program = shutil.which("nvidia-smi")
        self.rows = []
        self.process = None
        self.reader = None
        self.card = None

    def start(self):
        if not self.program:
            return self
        try:
            name = subprocess.run([self.program, "--query-gpu=name", "--format=csv,noheader"],
                                  capture_output=True, text=True, timeout=30)
            self.card = name.stdout.strip().splitlines()[0] if name.stdout.strip() else None
            self.process = subprocess.Popen(
                [self.program, "--query-gpu=power.draw,memory.used,utilization.gpu",
                 "--format=csv,noheader,nounits", "-l", "1"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except (OSError, subprocess.SubprocessError):
            self.process = None
            return self
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        return self

    def _read(self):
        for line in self.process.stdout:
            parts = [p.strip() for p in line.split(",")]
            try:
                self.rows.append((time.monotonic(), float(parts[0]), float(parts[1]), float(parts[2])))
            except (ValueError, IndexError):
                continue

    def between(self, began, ended):
        """Watt-hours, mean watts and highest memory use between two moments of time.monotonic()."""
        rows = [r for r in self.rows if began <= r[0] <= ended]
        if len(rows) < 2:
            return None
        watts = sum(r[1] for r in rows) / len(rows)
        return {
            "watt_hours": round(watts * (ended - began) / 3600, 4),
            "watts": round(watts, 1),
            "memory_mb": max(r[2] for r in rows),
            "samples": len(rows),
        }

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
