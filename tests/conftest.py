"""Nothing in these tests starts a process or reaches the network: subprocess and a connection out are refused (each test
hands the plugin a stand-in for powershell.exe), and LIMINAL_ELEVATE and LIMINAL_PLATFORM_DIR are cleared. The room a
restore reads on this machine's disk is the test's word, never this PC's."""
from __future__ import annotations

import socket
import subprocess

import pytest


@pytest.fixture(autouse=True)
def nothing_runs(monkeypatch):
    def refused(*a, **k):
        raise AssertionError("a test started a process or reached for the network")
    monkeypatch.setattr(subprocess, "run", refused)
    monkeypatch.setattr(subprocess, "Popen", refused)
    monkeypatch.setattr(socket, "create_connection", refused)
    monkeypatch.delenv("LIMINAL_ELEVATE", raising=False)
    monkeypatch.delenv("LIMINAL_PLATFORM_DIR", raising=False)


@pytest.fixture(autouse=True)
def room(monkeypatch):
    """The bytes free on the disk that holds the engine's data folder, as a restore reads it (answer D): 20 GiB unless a
    test says another (`room["free"]`; None: it cannot be read)."""
    from plugin_platform_windows_containers import services

    said = {"free": 20 << 30, "asked": [], "real": services.free_on}

    def free_on(path):
        said["asked"].append(path)
        return said["free"] if path else None

    monkeypatch.setattr(services, "free_on", free_on)
    return said
