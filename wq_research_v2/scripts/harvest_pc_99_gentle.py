#!/usr/bin/env python3
"""Thin CLI entry point forwarding to wq_research_v2.pc_batch_harvester."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wq_research_v2.pc_batch_harvester import main

if __name__ == "__main__":
    raise SystemExit(main())
