#!/usr/bin/env python3
"""ceiling_drive.py keeps clear of other robots: the rule alone, without a robot or the hub.
  python3 tools/test_ceiling_others.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ceiling_drive import in_way
K = {"kraken": (0.095, -0.068, 0.24)}                        # where Cyclops drove into it on 2026-12-23
for what, a, b, want in (
    ("the leg that hit it", (-0.70, 0.12), (0.0, -0.22), "kraken"), ("the next leg", (-0.28, 0.05), (0.10, 0.25), "kraken"), ("right past it", (-0.9, 0.35), (0.9, 0.35), "kraken"),
    ("wide of it", (-0.9, 0.75), (0.9, 0.75), None), ("backing away while touching", (-0.146, 0.128), (-0.54, -0.08), None), ("nobody there", (-0.7, 0.1), (0.0, -0.2), "none")):
    got = in_way(a, b, {} if want == "none" else K); assert got == (None if want == "none" else want), (what, got); print("ok ", what)
