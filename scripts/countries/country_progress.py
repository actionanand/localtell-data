"""Country-only progress utilities; never estimate an unknown total."""
from contextlib import nullcontext
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from progress_logging import ProgressReporter


class ByteProgress:
    def __init__(self, label, total, emit=print, unit="bytes"):
        self.label, self.total, self.emit = label, total, emit
        self.unit = unit
        self.next_percent = 10
        self.last_bytes = 0

    def update(self, done):
        if self.total and self.total > 0:
            percent = min(100, done * 100 // self.total)
            if percent >= self.next_percent:
                self.emit(f"{self.label}: {percent}% ({done:,}/{self.total:,} {self.unit})", flush=True)
                self.next_percent = (percent // 10 + 1) * 10
        elif done - self.last_bytes >= 10 * 1024 * 1024:
            self.emit(f"{self.label}: {done:,} bytes (total unknown)", flush=True)
            self.last_bytes = done

    def finish(self, done):
        if self.total is not None and done != self.total:
            raise ValueError(f"{self.label}: expected {self.total} bytes, received {done}")
        self.update(done)
        if self.total is None:
            self.emit(f"{self.label}: completed {done:,} bytes", flush=True)


def phase(progress, description):
    return progress.phase(description) if progress else nullcontext()


def reporter(config):
    return ProgressReporter(True, config["countryName"], interval=15)
