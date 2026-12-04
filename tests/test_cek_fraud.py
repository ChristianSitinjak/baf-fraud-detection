"""Uji mode non-interaktif scripts.cek_fraud."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "scripts.cek_fraud", *args],
        cwd=ROOT, capture_output=True, text=True,
    )


def test_contoh_normal():
    result = run("--contoh", "normal")
    assert result.returncode == 0, result.stderr
    assert "HASIL: BUKAN FRAUD" in result.stdout


def test_contoh_penipuan():
    result = run("--contoh", "penipuan")
    assert result.returncode == 0, result.stderr
    assert "HASIL: FRAUD" in result.stdout
