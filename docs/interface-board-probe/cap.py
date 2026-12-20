#!/usr/bin/env python3
"""Capture on the Saleae Logic 8 through Logic 2's automation server (lauren).
    cap.py NAME SECONDS [analog]   -> ~/logic2/caps/NAME/{digital.csv,analog.csv}"""
import os, sys
from saleae import automation
name, secs = sys.argv[1], float(sys.argv[2]); analog = len(sys.argv) > 3
out = os.path.expanduser(f"~/logic2/caps/{name}"); os.makedirs(out, exist_ok=True)
ch = list(range(8))
dev = automation.LogicDeviceConfiguration(enabled_digital_channels=ch, digital_sample_rate=10_000_000,
        **(dict(enabled_analog_channels=ch, analog_sample_rate=31_250) if analog else {}), digital_threshold_volts=None)
with automation.Manager.connect(port=10430) as m:
    with m.start_capture(device_configuration=dev, capture_configuration=automation.CaptureConfiguration(
            capture_mode=automation.TimedCaptureMode(duration_seconds=secs))) as c:
        c.wait()
        c.export_raw_data_csv(directory=out, digital_channels=ch, **(dict(analog_channels=ch) if analog else {}))
print(out, os.listdir(out))
