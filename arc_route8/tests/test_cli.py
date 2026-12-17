import json
from pathlib import Path
import sys

import pytest

from arc_route8 import ledger
from arc_route8.__main__ import main


def test_example_and_restart(tmp_path, monkeypatch, capsys):
    sample = Path(__file__).resolve().parents[1] / "example.json"
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(ledger, "RUNTIME", tmp_path / "runtime")
    monkeypatch.setattr(sys, "argv", ["arc_route8", "demo", str(sample)])
    main()
    status = json.loads(capsys.readouterr().out)
    assert (status["mode"], status["state"], status["last"]["actual"]) == ("offline", "READY", 16)
    assert len(status["parents"]) == 8
    assert sum(p["verdict"] == "ARC_DELIVERABLE" for p in status["parents"]) == 1
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    monkeypatch.setattr(sys, "argv", ["arc_route8", "demo"])
    main()
    assert json.loads(capsys.readouterr().out) == status


def test_external_directory_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "RUNTIME", tmp_path / "route7")
    with pytest.raises(ValueError, match="local"):
        ledger.open_ledger("demo")
    assert not list(tmp_path.iterdir())
