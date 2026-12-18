# -*- coding: utf-8 -*-
"""Seed initial content_gate_runs rows for existing calculators (one per slug, idempotent)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.config_loader import load_config
from api.services.calculator_service import seed_content_gate_initial_runs

if __name__ == "__main__":
    cfg = load_config()
    n = seed_content_gate_initial_runs(cfg, force=True)
    print(f"seeded {n} content_gate_runs")