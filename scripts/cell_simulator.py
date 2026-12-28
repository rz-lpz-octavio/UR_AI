"""Play the part of the station: answer the robot's outputs with sensor signals.

The signal map is read from a private file, because it describes the station.
Each signal is either always on, or turns on some time after an output does and
turns off with it.
"""

import json


class Cell:
    def __init__(self, map_path):
        self.signals = json.loads(map_path.read_text(encoding="utf-8"))
        self.on_since = {}

    def inputs(self, now, output_bits):
        """Return {input number: value} for the current outputs."""
        values = {}
        for signal in self.signals:
            if signal.get("always"):
                values[signal["input"]] = True
                continue
            output = signal["follows_output"]
            if output_bits >> output & 1:
                started = self.on_since.setdefault(signal["input"], now)
                values[signal["input"]] = now - started >= signal["delay_s"]
            else:
                self.on_since.pop(signal["input"], None)
                values[signal["input"]] = False
        return values
