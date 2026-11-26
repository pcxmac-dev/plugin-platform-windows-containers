"""What the plugin needs of a machine (0.3.4: NEEDS, the needs plan's rows, liminal-libs 1.103.0): Windows, and an edition
whose Windows Features list Containers or Windows Sandbox, required (one turned off is a need of the moment: decision
18); Hyper-V isolation, Windows Sandbox's own requirements (Microsoft's "Install Windows Sandbox") and image pulls, each
a part. Its base's NEEDS is read through getattr alone (by ast here: a plain ContainerHost.NEEDS would fail to load on a
library before 1.103.0), and its own not_for_here() says the same off Windows. Judged against the library's recorded
machines once it has them; nothing of this machine is read."""
from __future__ import annotations

import ast
import copy
import inspect

import pytest

import plugin_platform_windows_containers as module
from plugin_platform_windows_containers import WindowsContainersPlugin
from test_plugin import plugin

FEATURES = ("windows.feature", "Containers|Containers-DisposableClientVM")
ROWS = [("kernel", "windows", "required"), (*FEATURES, "required"), ("windows.feature", "Microsoft-Hyper-V", "part"),
        ("virtualization", "hypervisor", "part"), ("architecture", "x86-64|arm64", "part"),
        ("virtualization", "firmware", "part"), ("memory", ">= 4 GiB", "part"), ("disk", ">= 1 GiB", "part"),
        ("internet", "yes", "part")]


def test_the_bases_needs_are_read_through_getattr_alone():
    tree = ast.parse(inspect.getsource(module))
    assert [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == "NEEDS"] == []
    read = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "getattr"
            and len(n.args) == 3 and isinstance(n.args[1], ast.Constant) and n.args[1].value == "NEEDS"]
    assert len(read) == 1 and read[0].args[0].id == "ContainerHost"
    assert isinstance(read[0].args[2], ast.Tuple) and not read[0].args[2].elts
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "NEEDS"]


def test_its_rows_and_their_words():
    rows = WindowsContainersPlugin.NEEDS
    assert [(r[0], r[1], r[2]) for r in rows] == ROWS
    assert all(len(r) == 4 and all(isinstance(x, str) and x for x in r) for r in rows)
    sandbox = [r for r in rows if r[3].startswith("Windows Sandbox: ")]
    assert [r[0] for r in sandbox] == ["architecture", "virtualization", "memory", "disk"]  # M12: its page's, no cores
    assert dict(((r[0], r[1]), r[3]) for r in rows)[("internet", "yes")] == "image pulls"


def test_its_own_words_off_windows_agree_with_its_kernel_row():
    assert plugin(system="win32")[0].not_for_here() == ""
    said = plugin(system="linux")[0].not_for_here()
    assert said == "Windows containers are Windows' own, and this machine runs Linux"
    assert said.startswith(dict(((r[0], r[3]) for r in WindowsContainersPlugin.NEEDS))["kernel"])


def test_the_librarys_own_check_of_them():
    needs = pytest.importorskip("liminal_libs.needs", reason="the library has no needs module yet (1.103.0)")
    assert needs.says(WindowsContainersPlugin) and needs.problems(WindowsContainersPlugin) == []
    assert needs.problems(module.MACHINE) == []


def judged(facts, **kw):
    needs = pytest.importorskip("liminal_libs.needs", reason="the library has no needs module yet (1.103.0)")
    a = needs.judge(needs.declared(WindowsContainersPlugin), facts, **kw)
    return a, {(r["attribute"], r["value"]): r["state"] for r in a["rows"] if r["attribute"]}


def machine(name):
    return pytest.importorskip("liminal_libs.needs_machines").facts_of(name)


def test_met_once_containers_or_windows_sandbox_is_on():
    a, states = judged(machine("windows-containers-on"))
    assert a["met"] is True and set(states.values()) == {"met"}


def test_this_pc_with_both_off_is_red_decision_18():
    a, states = judged(machine("this-pc"))  # Hyper-V on, Containers and Windows Sandbox off
    assert (a["met"], a["sort"]) == (False, "moment") and states[FEATURES] == "unmet"
    assert [r["how"] for r in a["rows"] if r["attribute"] == "windows.feature" and r["strength"] == "required"][0] \
        .startswith("turn it on in Windows Features")
    assert states[("windows.feature", "Microsoft-Hyper-V")] == "met"


def test_windows_home_never_can_shaded():
    a, states = judged(machine("windows-11-home"))
    assert (a["met"], a["sort"]) == (False, "machine") and states[FEATURES] == "unmet"


def test_a_windows_server_whose_features_are_roles_is_never_hidden():
    a, states = judged(machine("windows-server-hyperv"))
    assert a["met"] is None and states[FEATURES] == "unknown"


def test_windows_sandboxs_parts_said_alone_the_plugin_staying():
    machines = pytest.importorskip("liminal_libs.needs_machines")
    from liminal_libs import facts

    raw = copy.deepcopy(machines.WINDOWS["windows-containers-on"][1])
    raw["memory"] = {"installed": 2 * 2**30, "usable": 2 * 2**30 - 2**28}
    raw["disk"] = {"free": 2**29, "path": "C:\\"}
    a, states = judged(facts.parse_windows(raw))
    assert a["met"] is True  # parts: its containers are read and changed as before
    assert states[("memory", ">= 4 GiB")] == "unmet" and states[("disk", ">= 1 GiB")] == "unmet"


def test_not_for_a_linux():
    machines = pytest.importorskip("liminal_libs.needs_machines")
    own = plugin(system="linux")[0].not_for_here()
    for name in machines.LINUX:
        a, states = judged(machines.facts_of(name), own=own)
        assert (a["met"], a["sort"]) == (False, "machine"), name
        assert states[("kernel", "windows")] == "unmet" and states[FEATURES] == "na"
