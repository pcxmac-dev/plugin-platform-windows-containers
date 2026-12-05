"""0.3.0: the one "run a service" interface (liminal-libs 1.93.0's ContainerHost) on a Docker engine for Windows
containers at its pipe. The plugin reads this PC through its stand-in powershell.exe (test_plugin.FakeWindows: Windows
11, build 26300) and is attached to a real apps.App beside the library's stand-in firewall and stand-in service plugins,
so the asker's gates are the real ones. Every docker.exe command goes through the plugin's own runner to the library's
FakeDocker, taught Windows' paths and docker.exe's pipe (FakeWindowsDocker), and since 0.3.2 this file's WindowsEngine
over it (a backup put back: the plugin's three scripts and a tar read from its file): nothing runs, nothing is pulled,
no port is opened, no NAT network is made."""
from __future__ import annotations

import copy
import io
import itertools
import json
import re
import subprocess
import tarfile
from pathlib import Path

import pytest

from liminal_libs.apps import App, asking
from liminal_libs.apps.asking import AskRefused
from liminal_libs.instances import Refusal
from liminal_libs.machines import standins
from liminal_libs.machines import containers
from liminal_libs.machines.containerhost import Create
from liminal_libs.machines.containers import ImagePin, ServiceSpec
from liminal_libs.machines.standins import FakeWindowsDocker, ServiceOwner, StandInNetworkHost
from plugin_platform_windows_containers import Refusal as PluginRefusal
from plugin_platform_windows_containers import WindowsContainersPlugin, scripts, services
from liminal_libs.machines.windows import PowerShell
from test_plugin import DOCKER, HOST_FOLDERS, FakeWindows

PIPE = "npipe:////./pipe/docker_engine"
DIG = "sha256:" + "a" * 64
SECRET = "canary-Wn42-never-shown"
HOME = "C:\\ProgramData\\Jenkins\\JenkinsHome"
NAT_PREFIX = standins.NAT_PREFIX  # "172.29.16.0/20", the library's stand-in's (1.95.0)


class Frame(App):
    NAME = "frame"

    def __init__(self, login):
        super().__init__(log=lambda m: None, login=login)
        self.off: set[str] = set()

    def disabled(self):
        return set(self.off)

    def known_plugins(self):
        return list(self._plugins.values())


def spec(owner="jenkins", name="ci", host=8080, lan=True, secrets=(), build=20348, system="windows"):
    image = {"ref": "docker.io/jenkins/jenkins:2.528.2-lts-jdk21-windowsservercore-ltsc2022", "digest": DIG,
             "system": system, "platforms": [f"{system}/amd64"], "os_build": build if system == "windows" else 0,
             "size": 3_600_000_000, "licence": "MIT"}
    return {"owner": owner, "name": name, "title": owner.capitalize(), "system": system, "parts": [{
        "name": "controller", "image": image,
        "ports": [{"name": "web", "container": 8080, "host": host, "lan": lan}],
        "volumes": [{"name": "home", "path": HOME if system == "windows" else "/var/jenkins_home",
                     "holds": "its jobs and history"}],
        "env": {"JAVA_OPTS": "-Dhudson.model.UsageStatistics.disabled=true"}, "secrets": list(secrets),
        "readable": [{"name": "unlock", "volume": "home", "path": "secrets/initialAdminPassword"}],
        "seeds": [{"volume": "home", "path": "init.groovy.d/off.groovy", "text": "// usage statistics off\n"}],
        "memory": 2 << 30, "health": {"port": "web", "path": "/login", "ready_s": 30}}]}


class WindowsEngine(FakeWindowsDocker):
    """The library's stand-in docker.exe at a pipe, taught 0.3.2's restore. The library's own knows 0.3.1's alone: any
    PowerShell empties the volume, and tar.exe unpacks bytes handed over. Here a throwaway container's PowerShell runs
    one of the plugin's three scripts, known by its whole text, and no other; and tar.exe unpacks the file it was given
    as its standard input (`source`) into the folder PREPARE made, never bytes. What an engine can do wrong is set by
    a test: `arrives` (how many of the backup's bytes reach tar.exe), `room` (how many bytes the volume takes beside
    what it holds), `held` (an entry of the volume that cannot be set aside), `left_old` (what it held cannot all be
    deleted after the swap), `raises` (a step whose docker.exe never answers: what its runner raises), `refuses` (a
    step whose container the engine does not start: its words), `cut_backup` (how many bytes of a backup reach its
    file). `steps`: a restore's steps as they ran; each call's `source` and `timeout` are kept beside its argv."""

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.arrives = self.room = self.cut_backup = None
        self.held, self.left_old = "", False
        self.raises: dict[str, Exception] = {}
        self.refuses: dict[str, str] = {}
        self.steps: list[str] = []
        self.staged: set[str] = set()  # the volumes that hold a .liminal-restore folder
        self._source = None

    def __call__(self, argv, timeout, stdin=None, env=None, binary=False, out=None, source=None):
        n, self._source = len(self.calls), source
        try:
            return super().__call__(argv, timeout, stdin=stdin, env=env, binary=binary, out=out)
        finally:
            if len(self.calls) > n:
                self.calls[n].update(source=source, timeout=timeout)

    def _step(self, name: str):
        self.steps.append(name)
        if name in self.raises:
            raise self.raises[name]
        return (125, "", f"docker: Error response from daemon: {self.refuses[name]}") if name in self.refuses else None

    def _run(self, args, stdin, out):
        entry = args[args.index("--entrypoint") + 1] if "--entrypoint" in args else ""
        mount = [args[i + 1] for i, a in enumerate(args) if a == "-v"][0]
        vol = mount.split(":")[0]
        files = self.volumes[vol]["files"]
        stage = services.STAGE + "/"

        def unstage() -> None:
            for k in [k for k in files if k.startswith(stage)]:
                del files[k]
            self.staged.discard(vol)
        if entry == "powershell":
            step = {services.PREPARE: "prepare", services.CLEAN: "clean", services.SWAP: "swap"}.get(args[-1])
            if step is None or args[-4:-1] != ["-NoProfile", "-NonInteractive", "-Command"] or mount != f"{vol}:C:\\v":
                return 2, "", "the stand-in's PowerShell runs the plugin's three restore scripts alone, the volume at C:\\v"
            refused = self._step(step)
            if refused:
                return refused
            if step != "swap":
                unstage()
                if step == "prepare":
                    self.staged.add(vol)
                return 0, "", ""
            if vol not in self.staged:
                return 1, "", ("the backup is not unpacked beside what the volume holds (.liminal-restore is not there): "
                               "the volume was left as it was")
            last = next((a.split("=", 1)[1] for i, a in enumerate(args)
                         if a.startswith(services.LAST_ENV + "=") and args[i - 1] == "-e"), "").replace("\\", "/")
            new = {k[len(stage):]: v for k, v in files.items() if k.startswith(stage)}
            if last and not any(k == last or k.startswith(last + "/") for k in new):
                unstage()
                return 1, "", "the backup did not arrive whole (its last entry is missing): the volume was left as it was"
            if self.held:
                unstage()
                return 1, "", (f"what the volume holds could not be set aside (Access to the path '{self.held}' is "
                               "denied.): the volume was left as it was")
            files.clear()  # the old set aside, the backup moved up without what it took along of an earlier restore
            files.update({k: v for k, v in new.items() if not k.startswith((stage, services.ASIDE + "."))})
            self.staged.discard(vol)
            return 0, "", ("the backup is back; what the volume held before could not all be deleted: it is in "
                           ".liminal-old.0" if self.left_old else "")
        if entry == "tar" and "-xf" in args:
            refused = self._step("unpack")
            if refused:
                return refused
            if args[args.index("-C") + 1] != f"C:\\v\\{services.STAGE}" or vol not in self.staged or mount != f"{vol}:C:\\v":
                return 1, "", ("tar.exe: could not chdir to the folder named (the stand-in unpacks into the folder "
                               "PREPARE made)")
            if self._source is None or stdin is not None:
                return 1, "", "the stand-in's tar.exe reads the file given as its standard input, never bytes handed over"
            with open(self._source, "rb") as f:
                raw = f.read()[:self.arrives]
            used = 0
            try:
                with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tar:
                    for m in tar:
                        try:  # an entry's bytes cut short: fewer than its header says, or (newer Pythons) a ReadError
                            data = tar.extractfile(m).read() if m.isfile() else b""
                        except tarfile.ReadError:
                            data = None
                        if data is None or len(data) < m.size:
                            return 1, "", (f"{m.name}: Truncated tar archive detected while reading data\n"
                                           "tar.exe: Error exit delayed from previous errors")
                        used += len(data)
                        if self.room is not None and used > self.room:
                            return 1, "", (f"{m.name}: Write failed: There is not enough space on the disk.\n"
                                           "tar.exe: Error exit delayed from previous errors")
                        if m.isfile():
                            files[stage + "/".join(x for x in m.name.split("/") if x not in ("", "."))] = data
            except tarfile.TarError as e:
                return 1, "", f"tar.exe: Error opening archive: {e}"
            return 0, "", ""
        got = super()._run(args, stdin, out)
        if entry == "tar" and "-cf" in args and out and self.cut_backup is not None:
            with open(out, "rb") as f:
                raw = f.read()
            with open(out, "wb") as f:
                f.write(raw[:self.cut_backup])
        return got


class World:
    def __init__(self, tmp_path, windows: FakeWindows | None = None, nat=True, build=20348):
        self.fake = WindowsEngine(nat=nat, build=build)
        self.folder = tmp_path
        self.windows = windows or FakeWindows()
        self.login = standins.login({"JENKINS_ADMIN_PASSWORD": SECRET})
        out = standins.Outside(sleep=lambda s: None, health=lambda h, p, path: True, platform="windows::TEST",
                               holders=lambda port: [], folder=tmp_path)
        self.plugin = WindowsContainersPlugin(PowerShell(runner=self.windows, env={}), system="win32", env={},
                                              exists=lambda path: path in HOST_FOLDERS, service_runner=self.fake,
                                              streamer=self.fake.stream, outside=out)
        self.app = Frame(self.login)
        self.firewall = StandInNetworkHost(own="windows", routes_to=("wsl",))
        self.jenkins = ServiceOwner("jenkins", host="windows-containers")
        self.gocd = ServiceOwner("gocd", host="windows-containers")
        for p in (self.plugin, self.firewall, self.jenkins, self.gocd):
            self.app.attach(p)

    def page(self, plugin, hook, *args):
        with asking.asking(asking.PAGE):
            return self.app.ask(plugin, hook, *args)

    def grant(self, plugin="jenkins"):
        self.page("windows-containers", "grant_service", plugin, "docker_engine")
        if "windows-containers" not in self.firewall.network_grants():
            self.page("standin-firewall", "grant_network", "windows-containers")

    def wait(self, work, who=None):
        w = self.plugin._svc.works.get(work)
        w.thread.join(20)
        assert not w.thread.is_alive()
        return (who or self.jenkins).call("service_work", work, 0)

    def carry(self, action, spec_=None, options=None, target="", who=None):
        who = who or self.jenkins
        plan = who.call("service_plan", action, f"{who.name}/ci", spec_, target, options or {})
        for a in plan["approve"]:
            words = self.page(a["plugin"], "plan_words", a["plan"])
            needed = {x["name"] for x in words["accepts"]}
            order = standins._ACCEPT_ORDER[a["plugin"] == "windows-containers"]
            self.page(a["plugin"], "approve_plan", a["plan"], *[k in needed for k in order])
        return plan, self.wait(who.call("apply_plan", plan["plan"])["work"], who=who)

    def runtime(self):
        return self.plugin.runtime_of(self.plugin.target("docker_engine"))


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def test_each_windows_engine_at_its_pipe_is_a_target_and_its_fit_says_how(world):
    got = world.jenkins.call("hosting", "jenkins", {"windows": spec()})
    assert [t["id"] for t in got["targets"]] == ["docker_engine"] and got["runtime"] == "windows-containers"
    t = got["targets"][0]
    assert (t["state"], t["system"], t["mechanism"], t["stack"], t["path"], t["firewall"]) == (
        "ready", "windows", "docker-windows", "windows", "direct", "windows")
    assert t["version"] == "27.3.1" and "Windows build 26300" in t["title"] and t["wsl"] == ""
    fit = t["fit"]
    assert fit["takes"] == ""
    assert fit["parts"]["network"]["fit"] == "differs" and NAT_PREFIX in fit["parts"]["network"]["words"]
    assert "N26" in fit["parts"]["network"]["words"]
    image = fit["parts"]["image"]
    assert image["fit"] == "exact" and "process isolation" in image["words"] and "3.6 GB" in image["words"]
    assert "Server Core images are several GB" in image["words"]
    assert world.fake.argv_of("network inspect") == [[DOCKER, "-H", PIPE, "network", "inspect", "nat"]]


def test_an_install_runs_docker_exe_at_its_pipe_and_never_powershell(world):
    world.grant()
    plan, end = world.carry("install", spec(secrets=[{"variable": "JENKINS_ADMIN_PASSWORD", "env": "ADMIN_PASSWORD"}]),
                            target="docker_engine")
    assert end["ok"], end
    assert {a["name"] for a in plan["accepts"]} == {"accept_differs", "accept_kept_secret", "accept_lan"}
    assert all(c["argv"][:3] == [DOCKER, "-H", PIPE] for c in world.fake.calls)
    assert world.windows.scripts and all(scripts.READ_MARK in s for s in world.windows.scripts)  # PowerShell: the read alone
    create = world.fake.argv_of("create")[0]
    line = " ".join(create)
    assert "--restart no --isolation process" in line and f"--memory {2 << 30}" in line and "--network nat" in line
    assert "--ip" not in create and "--network-alias" not in create and "--shm-size" not in create
    assert "-p 8080:8080/tcp" in line and "-e ADMIN_PASSWORD" in line and SECRET not in line
    assert f"-v liminal-jenkins-ci-home:{HOME}" in line and line.endswith("@" + DIG)
    assert next(c for c in world.fake.calls if c["key"] == "create")["env"] == {"ADMIN_PASSWORD": SECRET}  # no WSLENV
    assert world.fake.argv_of("network create") == [] and set(world.fake.networks) == {"nat"}
    assert world.fake.volumes["liminal-jenkins-ci-home"]["files"]["init.groovy.d/off.groovy"] == b"// usage statistics off\n"
    cp = next(c for c in world.fake.calls if c["key"] == "cp")
    assert cp["argv"][-2:] == ["-", "liminal-jenkins-ci-controller:C:\\"]
    said = json.dumps([plan, end, world.page("windows-containers", "status")])
    assert SECRET not in said
    assert any("its network nat found" in line_ and "its engine's own, shared" in line_ for line_ in end["lines"])  # joined


def test_a_linux_image_cannot_run_on_windows_containers(world):
    world.grant()
    linux = spec(system="linux")
    got = world.jenkins.call("hosting", "jenkins", {"linux": linux})
    assert got["targets"][0]["fit"] is None  # a Windows engine is judged for a Windows spec alone
    fit = world.runtime().fit(ServiceSpec.of(linux))
    assert fit.parts["image"].fit == "cannot" and "Windows images alone" in fit.takes
    with pytest.raises(Refusal, match="Windows images alone"):
        world.jenkins.call("service_plan", "install", "jenkins/ci", linux, "docker_engine", {})
    assert world.fake.changes() == []


@pytest.mark.parametrize("owner", ["gocd", "buildbot"])
def test_gocd_and_buildbot_are_not_yet_on_windows_containers(tmp_path, owner):
    w = World(tmp_path)
    who = ServiceOwner(owner, host="windows-containers")
    if owner != "gocd":
        w.app.attach(who)
    else:
        who = w.gocd
    linux = spec(owner=owner, system="linux")
    got = who.call("hosting", owner, {"linux": linux})
    fit = got["targets"][0]["fit"]
    assert fit["parts"]["image"]["fit"] == "cannot" and "not yet" in fit["takes"] and "decision 14 a" in fit["takes"]
    w.page("windows-containers", "grant_service", owner, "docker_engine")
    with pytest.raises(Refusal, match="not yet"):  # a Windows spec made for one anyway is refused all the same
        who.call("service_plan", "install", f"{owner}/ci", spec(owner=owner), "docker_engine", {})
    assert w.fake.changes() == []


def test_the_isolation_is_chosen_from_the_recorded_builds(tmp_path):
    rt = World(tmp_path).runtime()  # Windows 11 build 26300, Hyper-V on
    for build, iso in ((20348, "process"), (26100, "process"), (26300, "process"), (17763, "hyperv"), (26400, "")):
        assert rt.isolation(ImagePin.of({**spec(build=build)["parts"][0]["image"]}))[0] == iso, build
    newer = rt.fit(ServiceSpec.of(spec(build=26400)))
    assert newer.parts["image"].fit == "cannot" and "newer than this Windows" in newer.takes
    unpinned = rt.fit(ServiceSpec.of(spec(build=0)))
    assert "not pinned (os_build)" in unpinned.takes
    off = World(tmp_path, windows=FakeWindows(hyperv=False)).runtime()
    assert "Hyper-V is off" in off.fit(ServiceSpec.of(spec(build=17763))).takes
    assert off.fit(ServiceSpec.of(spec(build=20348))).takes == ""
    pins = [ImagePin.of({**spec(build=b)["parts"][0]["image"], "digest": "sha256:" + d * 64}) for b, d in
            ((17763, "1"), (20348, "2"), (26100, "3"), (26400, "4"))]
    assert services.choose_pin(pins, 26300, True, True).os_build == 26100  # process isolation, the newest
    assert services.choose_pin(pins[:1], 26300, True, True).os_build == 17763  # Hyper-V isolation, as the only one
    assert services.choose_pin(pins[:1], 26300, True, False) is None


def test_an_older_build_is_made_with_hyper_v_isolation(tmp_path):
    w = World(tmp_path, build=17763)
    w.grant()
    _, end = w.carry("install", spec(build=17763), target="docker_engine")
    assert end["ok"], end
    assert "--isolation hyperv" in " ".join(w.fake.argv_of("create")[0])


def test_a_port_for_this_pc_alone_differs_since_windows_nat_takes_no_host_address(world):
    fit = world.runtime().fit(ServiceSpec.of(spec(lan=False)))
    assert fit.parts["ports"].fit == "differs" and "takes no host address" in fit.parts["ports"].words
    world.grant()
    _, end = world.carry("install", spec(lan=False), target="docker_engine")
    assert end["ok"] and "-p 8080:8080/tcp" in " ".join(world.fake.argv_of("create")[0])


def test_without_the_engines_nat_network_nothing_is_planned_and_none_is_made(tmp_path):
    w = World(tmp_path, nat=False)
    w.grant()
    with pytest.raises(Refusal, match="Liminal never makes one"):
        w.jenkins.call("service_plan", "install", "jenkins/ci", spec(), "docker_engine", {})
    assert w.fake.changes() == [] and w.fake.networks == {}
    with pytest.raises(Refusal, match="never makes one"):
        w.runtime().make_network("liminal-jenkins-ci", {"subnet": "10.77.1.0/24", "gateway": "10.77.1.1"}, {})


def test_remove_keeps_the_nat_network_and_its_data(world):
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    _, end = world.carry("remove")
    assert end["ok"] and world.fake.argv_of("network rm") == [] and "nat" in world.fake.networks
    assert "liminal-jenkins-ci-home" in world.fake.volumes and world.fake.containers == {}
    assert any("its engine's own network nat is left as it is (shared)" in line for line in end["lines"])  # 0.3.1: never asked
    with pytest.raises(Refusal, match="it stays"):  # and its runtime refuses to drop it all the same
        world.runtime().drop_network("nat")


def test_segments_are_the_shared_nat_network_with_its_members(world):
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    segs = world.jenkins.call("segments")["segments"]
    assert len(segs) == 1
    s = segs[0]
    assert (s["kind"], s["network"], s["bridge"], s["shared"], s["subnets"]) == ("hns-nat", "nat", "vEthernet (nat)", True,
                                                                                 [NAT_PREFIX])
    assert s["members"] == [{"sid": "jenkins/ci", "part": "controller", "container": "liminal-jenkins-ci-controller",
                             "mac": "02:42:00:00:00:01", "ipv4": "172.29.16.11", "assigned": "hns"}]
    assert world.jenkins.call("segments", "jenkins/ci")["segments"] == []  # the shared segment is no service's own


def test_its_readable_file_is_read_running_and_stopped(world):
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    world.fake.volumes["liminal-jenkins-ci-home"]["files"]["secrets/initialAdminPassword"] = b"unlock-me"
    assert world.jenkins.call("hosted_file", "jenkins/ci", "controller", "unlock")["text"] == "unlock-me"
    assert world.fake.argv_of("exec")[-1][-6:] == ["liminal-jenkins-ci-controller", "cmd", "/S", "/C", "type",
                                                   f"{HOME}\\secrets\\initialAdminPassword"]
    world.carry("stop")
    assert world.jenkins.call("hosted_file", "jenkins/ci", "controller", "unlock")["text"] == "unlock-me"
    assert world.fake.argv_of("cp")[-1][-2:] == [f"liminal-jenkins-ci-controller:{HOME}\\secrets\\initialAdminPassword", "-"]


def test_an_update_backs_up_through_the_images_tar_and_a_rollback_puts_it_back(world):
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    world.fake.volumes["liminal-jenkins-ci-home"]["files"]["config.xml"] = b"<hudson/>"
    newer = copy.deepcopy(spec())
    newer["parts"][0]["image"]["digest"] = "sha256:" + "b" * 64
    _, end = world.carry("update", newer)
    assert end["ok"], end
    backup = world.fake.argv_of("run")[0]
    assert backup[3:13] == ["run", "--rm", "--network", "none", "--isolation", "process", "--entrypoint", "tar", "-v",
                            "liminal-jenkins-ci-home:C:\\v:ro"]
    assert backup[-5:] == ["-C", "C:\\v", "-cf", "-", "."] and backup[13].endswith("@" + DIG)  # the image it ran from
    world.fake.volumes["liminal-jenkins-ci-home"]["files"]["config.xml"] = b"<changed/>"
    _, end = world.carry("rollback", options={"choice": "backup"})
    assert end["ok"], end
    made, unpacked, swapped = world.fake.argv_of("run")[1:]  # 0.3.2: unpacked beside what it holds, then swapped
    assert made[made.index("--entrypoint") + 1] == "powershell" and made[-2:] == ["-Command", services.PREPARE]
    assert unpacked[-4:] == ["-C", "C:\\v\\.liminal-restore", "-xf", "-"] and "-i" in unpacked
    assert swapped[swapped.index("--entrypoint") + 1] == "powershell" and swapped[-2:] == ["-Command", services.SWAP]
    assert world.fake.volumes["liminal-jenkins-ci-home"]["files"]["config.xml"] == b"<hudson/>"


def test_engines_that_are_not_ready_run_no_command_at_all(tmp_path):
    for kind, state in (("denied", "denied"), ("linux", "other kind")):
        w = World(tmp_path, windows=FakeWindows(engine=kind))
        targets = {t.id: t for t in w.plugin.runtime_targets()}
        assert targets["docker_engine"].state == state, kind
        with pytest.raises(PluginRefusal):
            w.plugin.runtime_of(targets["docker_engine"])
        w.page("windows-containers", "grant_service", "jenkins", "docker_engine")
        with pytest.raises(Refusal, match="Nothing here starts it"):
            w.jenkins.call("service_plan", "install", "jenkins/ci", spec(), "docker_engine", {})
        assert w.fake.calls == [], kind
    w = World(tmp_path, windows=FakeWindows(nerdctl=True))
    assert {t.id: t.state for t in w.plugin.runtime_targets()}["containerd"] == "not offered"
    twice = World(tmp_path, windows=FakeWindows(engine="twice"))
    assert [t.id for t in twice.plugin.runtime_targets()] == ["docker_engine"]  # one engine at two pipes, once


def test_its_own_remove_refuses_a_services_container(world):
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    world.windows.containers.append({"id": "3d" * 32, "name": "liminal-jenkins-ci-controller", "image": "jenkins",
                                     "state": "running", "status": "Up 1 minute", "isolation": "process", "ports": ""})
    world.plugin.forget()
    with pytest.raises(PluginRefusal, match="remove it on jenkins's page"):
        world.plugin.remove_container("liminal-jenkins-ci-controller", "docker_engine", None, True)
    assert not any(argv[1:2] == ["rm"] for _, argv in world.windows.ran)
    assert "liminal-jenkins-ci-controller" in world.fake.containers


def test_its_own_changes_are_its_pages_alone(world):
    for hook, args in (("start_container", ("iis",)), ("stop_container", ("pinger",)), ("remove_container", ("build",)),
                       ("launch_sandbox", ()), ("stop_sandbox", ("x",))):
        with pytest.raises(AskRefused):
            world.jenkins.call(hook, *args)
    assert world.windows.ran == []


def test_turning_it_off_stops_its_page_services(world):
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    world.app.off.add("windows-containers")
    world.app.detach("windows-containers")
    assert world.fake.containers["liminal-jenkins-ci-controller"]["state"] == "exited"
    assert world.fake.argv_of("rm") == [] and world.fake.argv_of("volume rm") == []


def test_the_page_lists_services_and_asks_the_engine_nothing_more_until_a_service_is_there(world):
    s = world.page("windows-containers", "status")
    titles = [t["title"] for t in s["tables"]]
    assert titles[-4:] == ["Liminal's services", "Waiting for your answer", "Service plugins", "Kept data"]
    assert {"approve", "decline", "grant", "revoke", "forget"} <= {f["id"] for f in s["forms"]}
    assert world.fake.calls == []  # nothing Liminal's there yet: its page reads no service
    world.grant()
    world.page("windows-containers", "status")
    assert world.fake.calls  # once a grant is made, its services are read


def test_the_conformance_sequence_runs_on_windows_containers(world):
    world.grant()
    done = standins.conformance(world.jenkins, world.page, spec(), "docker_engine", lambda work: world.wait(work))
    assert done[-1] == "conformance"
    assert world.fake.containers == {} and world.fake.volumes == {} and set(world.fake.networks) == {"nat"}
    assert all(c["argv"][:3] == [DOCKER, "-H", PIPE] for c in world.fake.calls)


def test_what_it_says_of_its_interface_is_sound():
    from liminal_libs import internal
    import plugin_platform_windows_containers as wc

    assert internal.problems(wc.MACHINE) == []
    assert wc.MACHINE.RUNTIME == "windows-containers" and "segments" in wc.MACHINE.HOOKS


def test_a_runtime_is_reached_at_a_pipe_alone():
    with pytest.raises(Refusal, match="own pipe"):
        services.WindowsRuntime(DOCKER, "tcp://127.0.0.1:2375", lambda *a, **k: (0, "", ""))
    with pytest.raises(Refusal, match="own pipe"):
        services.WindowsRuntime("", PIPE, lambda *a, **k: (0, "", ""))


def test_the_runner_runs_docker_exe_windowless_with_the_secret_in_its_environment_alone(monkeypatch):
    seen = {}

    def run(args, **kw):
        seen.update(args=args, **kw)
        return subprocess.CompletedProcess(args, 0, b"ok", b"")
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setenv("LIMINAL_PLATFORM_DIR", "C:\\liminal")
    code, out, _ = services.service_run([DOCKER, "-H", PIPE, "create", "-e", "ADMIN_PASSWORD", "x"], 5,
                                        env={"ADMIN_PASSWORD": SECRET})
    assert (code, out) == (0, "ok") and seen["args"][0] == DOCKER and SECRET not in " ".join(seen["args"])
    assert seen["env"]["ADMIN_PASSWORD"] == SECRET and "LIMINAL_PLATFORM_DIR" not in seen["env"]
    assert seen["stdin"] == subprocess.DEVNULL and seen.get("shell") is None
    import os
    if os.name == "nt":
        assert seen["creationflags"] == 0x08000000  # CREATE_NO_WINDOW


def service_flow(tmp_path) -> FakeWindowsDocker:
    """Every service command the plugin runs (for its API card's test): the conformance sequence, a file, its logs, a
    rollback that puts a backup back."""
    w = World(tmp_path)
    w.grant()
    w.carry("install", spec(), target="docker_engine")
    w.fake.volumes["liminal-jenkins-ci-home"]["files"]["secrets/initialAdminPassword"] = b"x"
    w.jenkins.call("hosted_file", "jenkins/ci", "controller", "unlock")
    w.carry("stop")
    w.jenkins.call("hosted_file", "jenkins/ci", "controller", "unlock")
    w.jenkins.call("hosted_logs", "jenkins/ci")
    w.carry("start")
    newer = copy.deepcopy(spec())
    newer["parts"][0]["image"]["digest"] = "sha256:" + "b" * 64
    w.carry("update", newer)
    w.carry("rollback", options={"choice": "backup"})
    w.carry("remove")
    w.carry("delete_data", options={"backups": "delete"})
    w.jenkins.call("segments")
    return w.fake


# -- 0.3.1: liminal-libs 1.95.0's hooks -------------------------------------------------------------------------------------
def test_the_firewall_is_told_the_engines_own_nat_network_as_it_is(world):
    """network_want: the nat network, its prefix as read (found), HNS giving the addresses, shared, no route."""
    assert world.runtime().network_want(None, "jenkins/ci") == {"network": "nat", "found": NAT_PREFIX, "assigns": "hns",
                                                                "shared": True, "route": False}
    world.grant()
    plan, end = world.carry("install", spec(), target="docker_engine")
    assert end["ok"], end
    a = next(x for x in world.firewall._book.all() if x.sid == "jenkins/ci")
    assert (a.prefix, a.found, a.shared, a.assigns, a.addresses, a.route) == (NAT_PREFIX, True, True, "hns", {}, None)
    assert not any(s["kind"] == "route" for steps in world.firewall.ran for s in steps)  # no route asked
    said = " ".join(line for steps in world.firewall.ran for line in [str(steps)])
    assert "route" not in said
    assert world.fake.argv_of("network create") == [] and "--network nat" in " ".join(world.fake.argv_of("create")[0])


def test_a_second_service_shares_the_nat_prefix_and_neither_frees_it(world):
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    world.page("windows-containers", "grant_service", "gocd", "docker_engine")
    other = spec(owner="jenkins", name="ci", host=8090)  # the same recipe, a second service of its own
    other["name"] = "two"
    plan = world.jenkins.call("service_plan", "install", "jenkins/two", other, "docker_engine", {})
    assert plan.get("plan") and not plan.get("refused"), plan  # the shared prefix is reserved for both
    shared = [x for x in world.firewall._book.all() if x.prefix == NAT_PREFIX]
    assert {x.sid for x in shared} == {"jenkins/ci", "jenkins/two"} and all(x.shared for x in shared)


def test_create_joins_the_nat_network_alone(world):
    pin = ImagePin.of(spec()["parts"][0]["image"])
    part = ServiceSpec.of(spec()).parts[0]
    assert pin.os_build == 20348
    with pytest.raises(Refusal, match="joins the engine's own nat network alone"):
        world.runtime().create(Create("liminal-jenkins-ci-controller", part, {}, (), (), {}, {}, "liminal-jenkins-ci", "",
                                      "controller", (), (), "no"))
    assert world.fake.changes() == []
    # an address the base hands (none with HNS assigning; a reserved one all the same) never becomes --ip on nat
    world.runtime().create(Create("liminal-jenkins-ci-controller", part, {}, (), (), {}, {}, "nat", "172.29.16.40",
                                  "controller", (), (), "no"))
    create = world.fake.argv_of("create")[0]
    assert "--ip" not in create and create[create.index("--network") + 1] == "nat"


def test_each_target_says_its_windows_build_and_isolation_and_a_pin_is_chosen_by_it(tmp_path):
    w = World(tmp_path)  # Windows 11 build 26300, Hyper-V on
    row = w.jenkins.call("hosting", "jenkins", {})["targets"][0]
    assert (row["os_build"], row["isolation"]) == (26300, "process")
    pins = [{**spec(build=b)["parts"][0]["image"], "digest": "sha256:" + d * 64} for b, d in
            ((17763, "1"), (20348, "2"), (26100, "3"), (26400, "4"))]
    assert containers.choose_pin(pins, row).os_build == 26100  # the newest older than this build (no 26300 pin)
    assert containers.choose_pin(pins + [{**pins[0], "os_build": 26300}], row).os_build == 26300  # its own build first


def test_gocd_and_buildbot_are_told_not_yet_through_no_spec_fit_and_others_are_not(world):
    t = world.plugin.target("docker_engine")
    for owner in ("gocd", "buildbot"):
        fit = world.plugin.no_spec_fit(t, owner)
        assert fit.parts["image"].fit == "cannot" and "not yet" in fit.takes and "decision 14 a" in fit.takes
    assert world.plugin.no_spec_fit(t, "jenkins") is None
    assert "hosting" not in type(world.plugin).__dict__  # the base's hosting, answered through its hook


def test_each_plan_says_where_the_engine_keeps_its_data(world):
    world.grant()
    plan = world.jenkins.call("service_plan", "install", "jenkins/ci", spec(), "docker_engine", {})
    words = world.page("windows-containers", "plan_words", plan["plan"])["words"]
    assert "(C:\\ProgramData\\docker)" in words and "in the engine's data folder" in words
    assert world.fake.argv_of("info") == [[DOCKER, "-H", PIPE, "info", "--format", "{{json .DockerRootDir}}"]]


# -- 0.3.2: a backup put back beside what the volume holds (the review of 2026-11-26, plugins-os-ai P2-3) -------------------
VOLUME = "liminal-jenkins-ci-home"
SEED = {"init.groovy.d/off.groovy": b"// usage statistics off\n"}  # what an install seeds: the backup's last entry
HELD = {**SEED, "a.xml": b"<a/>" * 200, "config.xml": b"<hudson/>"}  # a.xml: 800 bytes, a header and two blocks in the tar
A_ENDS, CONFIG_ENDS = 1536, 2560  # where a.xml's entry ends in the backup's tar, and config.xml's
SINCE = {"config.xml": b"<converted/>", "since.xml": b"<s/>"}  # what the volume holds after the update
LAST = "init.groovy.d\\off.groovy"
NOT_UNPACKED = ("the backup could not be unpacked beside what the volume holds (it was cut on its way, or there is no room "
                "for both): the volume was left as it was")
UNSURE = ("this was while the backup was being moved into place, so the volume may hold the backup, what it held before "
          "(in .liminal-old.N), or part of each")
TOOK = "docker run took more than 3600 s"
ROOT = "C:\\ProgramData\\docker"  # the stand-in engine's DockerRootDir
# liminal-libs 1.111.0: a Roll back… puts the backup back before its swap, and starts again what it stopped where the
# restore says it changed nothing (containers.Unchanged); a restore that may have changed it leaves it stopped
RESTORES_FIRST = hasattr(containers, "Unchanged")
# liminal-libs 1.111.0 (the user, 2026-11-30: "Label with its backup"): a container names the backup its update made,
# and a Roll back… puts back that one (it took the newest whole backup until then)
LABELLED = hasattr(containers, "BACKUP_LABEL")
CONTROLLER = "liminal-jenkins-ci-controller"
# liminal-libs 1.111.1 (the user, 2026-11-30: "Keep it until answered"): the older …-previous stays until the update's
# new container has answered (the Windows engine keeps the one set aside under …-before, as Docker's)
KEPT_UNTIL_ANSWERED = hasattr(containers, "PREVIOUS_KEPT_UNTIL_ANSWERED")


def left_stopped(said: str) -> str:
    """What a Roll back… says of a restore that may have changed the volume: its words, and on liminal-libs 1.111.0 the
    library's after them."""
    if not RESTORES_FIRST:
        return said
    return (f"{VOLUME}: {said}. whether {VOLUME} holds what it held is as said; jenkins/ci's containers are left "
            "stopped, and a Roll back… asked again puts it back")


def started_again(end) -> bool:
    """Whether the Roll back… started the service again as it was (liminal-libs 1.111.0), its controller running."""
    return any(w.startswith("liminal-jenkins-ci-controller started again: nothing of jenkins/ci was changed")
               for w in end["lines"])


def newer():
    s = copy.deepcopy(spec())
    s["parts"][0]["image"]["digest"] = "sha256:" + "b" * 64
    return s


def updated(world, files=HELD):
    """A service installed, its volume holding `files`, then updated: its backup's tar."""
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    world.fake.volumes[VOLUME]["files"].update(files)
    _, end = world.carry("update", newer())
    assert end["ok"], end
    [stamp] = (world.folder / "containers" / "backups" / "jenkins-ci").iterdir()
    return stamp / "home.tar"


def rolled_back(world, **wrong):
    """What the volume holds changed since the update, then a rollback that puts the backup back, the engine doing
    `wrong` on the way: (the work's end, the throwaway containers it ran)."""
    files = world.fake.volumes[VOLUME]["files"]
    files.clear()
    files.update(SINCE)
    for k, v in wrong.items():
        setattr(world.fake, k, v)
    asked = len(world.fake.calls)
    _, end = world.carry("rollback", options={"choice": "backup"})
    return end, [c for c in world.fake.calls[asked:] if c["key"] == "run"]


def test_a_backup_is_put_back_from_its_file_beside_what_the_volume_holds(world):
    """P2-3: the restore read the whole tar into this process and handed it over as bytes, after emptying the volume."""
    backup = updated(world)
    end, runs = rolled_back(world)
    assert end["ok"], end
    made, unpacked, swapped = runs
    assert world.fake.steps == ["prepare", "unpack", "swap"]
    assert made["argv"][-4:] == ["-NoProfile", "-NonInteractive", "-Command", services.PREPARE]
    assert unpacked["argv"][3:6] == ["run", "--rm", "-i"]
    assert unpacked["argv"][-4:] == ["-C", "C:\\v\\.liminal-restore", "-xf", "-"]
    assert unpacked["stdin"] is None and unpacked["source"] == str(backup)  # read from its file by docker.exe itself
    assert unpacked["timeout"] == services.BACKUP_S == 3600.0
    assert swapped["argv"][-4:] == ["-NoProfile", "-NonInteractive", "-Command", services.SWAP]
    assert swapped["argv"][swapped["argv"].index("-e") + 1] == "LIMINAL_RESTORE_LAST=" + LAST
    for c in runs:  # each a throwaway container of the service's own image, off the network, the volume at C:\v
        a = c["argv"]
        assert a[:5] == [DOCKER, "-H", PIPE, "run", "--rm"] and c["stdin"] is None
        assert a[a.index("--network") + 1] == "none" and a[a.index("--isolation") + 1] == "process"
        assert a[a.index("-v") + 1] == VOLUME + ":C:\\v" and a[a.index("-v") + 2].endswith("@" + DIG)
    assert world.fake.volumes[VOLUME]["files"] == HELD and not world.fake.staged  # what it held since is gone
    assert any(f"put back from {backup.parent.name} ({backup.stat().st_size:,} bytes)" in line for line in end["lines"])


@pytest.mark.parametrize("wrong, steps, said", (
    # the stream cut inside an entry: tar.exe fails
    ({"arrives": A_ENDS + 512 + 4}, ["prepare", "unpack", "clean"],
     "config.xml: Truncated tar archive detected while reading data; tar.exe: Error exit delayed from previous errors; "
     + NOT_UNPACKED),
    # cut between two entries: tar.exe ends well on half a backup, and the swap finds its last entry missing
    ({"arrives": CONFIG_ENDS}, ["prepare", "unpack", "swap"],
     "the backup did not arrive whole (its last entry is missing): the volume was left as it was"),
    ({"room": 500}, ["prepare", "unpack", "clean"],
     "a.xml: Write failed: There is not enough space on the disk.; tar.exe: Error exit delayed from previous errors; "
     + NOT_UNPACKED),
    ({"held": "\\\\?\\C:\\v\\config.xml"}, ["prepare", "unpack", "swap"],
     "what the volume holds could not be set aside (Access to the path '\\\\?\\C:\\v\\config.xml' is denied.): the volume "
     "was left as it was"),
    ({"raises": {"prepare": services.DockerFailed(TOOK)}}, ["prepare"], TOOK + ": the volume was left as it was"),
    ({"refuses": {"prepare": "the container could not be started"}}, ["prepare"],
     "docker: Error response from daemon: the container could not be started: the volume was left as it was"),
    ({"raises": {"unpack": services.DockerFailed(TOOK)}}, ["prepare", "unpack", "clean"], TOOK + "; " + NOT_UNPACKED),
    ({"refuses": {"unpack": "the container could not be started"}}, ["prepare", "unpack", "clean"],
     "docker: Error response from daemon: the container could not be started; " + NOT_UNPACKED)))
def test_a_restore_that_fails_before_the_swap_leaves_the_volume_as_it_was(world, wrong, steps, said):
    """P2-3: the volume was emptied first, so a stream cut on its way, a volume without room or a tar.exe that never
    ended left it empty or half filled. The backup on this machine is whole in each case: what fails is its way there."""
    backup = updated(world)
    end, runs = rolled_back(world, **wrong)
    assert end["ok"] is False and end["answer"]["said"] == said
    assert world.fake.steps == steps and len(runs) == len(steps)
    assert world.fake.volumes[VOLUME]["files"] == SINCE and not world.fake.staged
    assert services.whole_tar(backup)[1] == LAST  # the backup itself is whole, and still there
    assert started_again(end) is RESTORES_FIRST  # 1.111.0: it changed nothing, so the service runs again as it was
    if RESTORES_FIRST:
        assert world.fake.containers["liminal-jenkins-ci-controller"]["state"] == "running"


def test_a_restore_with_no_room_for_both_copies_is_refused_and_nothing_changes(world, room):
    """Answer D (the user, 2026-11-27: "refused, nothing changed"): the room on the disk that holds the engine's data
    is read first, and a backup whose files need more is refused with both numbers, the engine asked nothing."""
    backup = updated(world)
    room["free"] = 100
    holds = sum(map(len, HELD.values()))
    end, runs = rolled_back(world)
    assert end["ok"] is False and end["answer"]["said"] == (
        f"there is no room for {VOLUME}'s backup beside what it holds: its data needs {holds:,} bytes and 100 are free "
        f"on the disk that holds it ({ROOT}; {holds - 100:,} more are needed): nothing of {VOLUME} is changed. Make "
        "room there, then ask again")
    assert runs == [] and world.fake.steps == [] and room["asked"][-1] == ROOT
    assert world.fake.volumes[VOLUME]["files"] == SINCE and started_again(end) is RESTORES_FIRST
    assert services.whole_tar(backup).holds == holds


def test_the_room_is_read_on_this_machines_disk(room, tmp_path):
    """The real reader (the tests' world is given its word): a folder's disk, read; no folder named, or one that is not
    there, not known."""
    assert room["real"](str(tmp_path)) > 0
    assert room["real"]("") is None and room["real"](str(tmp_path / "gone" / "deeper")) is None


def test_a_restore_where_the_room_cannot_be_read_says_so_and_goes_on(world, room):
    updated(world)
    room["free"] = None
    end, _ = rolled_back(world)
    assert end["ok"] and world.fake.volumes[VOLUME]["files"] == HELD
    assert any(w.startswith(f"{VOLUME}: the room on the disk that holds it could not be read (the engine's data folder "
                            f"{ROOT}): not known") for w in end["lines"])


def test_what_an_unpack_left_behind_is_said_when_it_cannot_be_removed(world):
    backup = updated(world)
    end, runs = rolled_back(world, arrives=A_ENDS + 512 + 4, raises={"clean": services.DockerFailed(TOOK)})
    assert end["ok"] is False and end["answer"]["said"].endswith(
        NOT_UNPACKED + "; what was unpacked of the backup may still be in .liminal-restore, which the next restore "
        f"removes first ({TOOK})")
    files = world.fake.volumes[VOLUME]["files"]
    assert set(files) == {*SINCE, ".liminal-restore/a.xml"}  # half a backup beside the volume's own files, untouched
    assert {k: v for k, v in files.items() if k in SINCE} == SINCE
    world.fake.arrives, world.fake.raises = None, {}
    asked = len(world.fake.steps)
    image = runs[0]["argv"][runs[0]["argv"].index("-v") + 2]
    # the next restore removes it first, then goes on (asked of the runtime itself: the library's rollback is not
    # asked twice)
    assert world.runtime().restore(VOLUME, image, backup, lambda line: None, lambda: False) == backup.stat().st_size
    assert world.fake.steps[asked:] == ["prepare", "unpack", "swap"] and files == HELD


@pytest.mark.parametrize("wrong, said", (
    ({"raises": {"swap": services.DockerFailed(TOOK)}}, f"{TOOK}: {UNSURE}"),
    ({"refuses": {"swap": "the container could not be started"}},
     f"docker: Error response from daemon: the container could not be started: {UNSURE}")))
def test_a_swap_whose_own_words_did_not_come_is_never_said_to_have_left_the_volume_as_it_was(world, wrong, said):
    updated(world)
    end, _ = rolled_back(world, **wrong)
    assert end["ok"] is False and end["answer"]["said"] == left_stopped(said) and "left as it was" not in said
    assert not started_again(end)  # it may have changed the volume: never started on it


def test_what_the_swap_says_while_it_ends_well_is_on_the_works_lines(world):
    updated(world)
    end, _ = rolled_back(world, left_old=True)
    assert end["ok"] and world.fake.volumes[VOLUME]["files"] == HELD
    assert ("the backup is back; what the volume held before could not all be deleted: it is in .liminal-old.0"
            in end["lines"])


def test_a_backup_that_is_not_whole_on_this_machine_is_never_put_back(world):
    backup = updated(world)
    backup.write_bytes(backup.read_bytes()[:A_ENDS])  # cut between two of its entries since it was made
    if RESTORES_FIRST:  # the library looks at the backup itself, whole or not, as the Roll back… is planned
        with pytest.raises(Refusal, match=(f"the backup {backup.parent.name} that jenkins/ci's last update made is not "
                                           "whole for every one of its volumes") if LABELLED else
                           "jenkins/ci has no backup that is whole for every one of its volumes"):
            rolled_back(world)
        runs = [c for c in world.fake.calls if c["key"] == "run" and "--entrypoint" in c["argv"]
                and "powershell" in c["argv"]]
    else:
        end, runs = rolled_back(world)
        assert end["ok"] is False and end["answer"]["said"] == (
            "home.tar is not a whole tar: it ends after an entry, without the end of an archive (cut short)")
    # refused before the engine is asked anything for it: no throwaway container at all
    assert runs == [] and world.fake.steps == [] and world.fake.volumes[VOLUME]["files"] == SINCE


@pytest.mark.skipif(not LABELLED, reason="liminal-libs before 1.111.0 puts back the newest whole backup")
def test_a_rollback_after_updates_that_failed_puts_back_the_backup_of_the_update_it_undoes(world):
    """The order the user asked about, on Windows containers: the update a Roll back… undoes made a backup (HELD), and
    the version it put in wrote SINCE. Two later updates each made another whole backup (SINCE) and then replaced
    nothing: their pull failed. The container names its own update's backup (a label docker.exe was handed, read back
    by the library's rows), pruning keeps that one besides the two newest, and the Roll back… puts it back, never a
    newer whole one."""
    backup = updated(world)
    first, folder = backup.parent.name, backup.parent.parent
    assert world.fake.containers[CONTROLLER]["labels"]["liminal.backup"] == first
    assert world.runtime().state(CONTROLLER)["backup"] == first
    files = world.fake.volumes[VOLUME]["files"]
    files.clear()
    files.update(SINCE)
    third = newer()
    third["parts"][0]["image"]["digest"] = "sha256:" + "c" * 64
    world.fake.fail["pull"] = "manifest unknown"
    for _ in range(2):
        _, end = world.carry("update", third)
        assert end["ok"] is False and "manifest unknown" in end["answer"]["said"]
    del world.fake.fail["pull"]
    later = sorted(d.name for d in folder.iterdir() if d.name != first)
    assert len(later) == 2 and all(containers.looks_whole(folder / n / "home.tar") for n in later) and first < later[0]
    plan, end = world.carry("rollback", options={"choice": "backup"})
    assert first in plan["words"] and not any(n in plan["words"] for n in later)
    assert end["ok"], end
    assert world.fake.volumes[VOLUME]["files"] == HELD  # the data from before the update it undid, not SINCE
    assert world.fake.containers[CONTROLLER]["image"].endswith(DIG)


@pytest.mark.skipif(not KEPT_UNTIL_ANSWERED, reason="liminal-libs before 1.111.1 removes the older …-previous first")
def test_an_update_keeps_the_older_previous_until_its_new_container_has_answered(world):
    """liminal-libs 1.111.1 (the user, 2026-11-30: "Keep it until answered"), on Windows containers: while a second
    update's new container is waited for, the one it set aside is …-before and the older …-previous is still there; it
    is removed only once the new one has answered, as the one before takes its name."""
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    _, end = world.carry("update", newer())
    assert end["ok"], end
    second = world.fake.containers[CONTROLLER]["id"]
    names = [CONTROLLER, CONTROLLER + "-before", CONTROLLER + "-previous"]
    seen: list = []

    def health(host, port, path):  # asked while the new container is waited for
        seen.append([n for n in names if n in world.fake.containers])
        return True
    world.plugin.out.health = health
    _, end = world.carry("update", _third())
    assert end["ok"], end
    assert seen and all(s == names for s in seen)  # all three meanwhile
    assert [n for n in names if n in world.fake.containers] == [CONTROLLER, CONTROLLER + "-previous"]
    assert world.fake.containers[CONTROLLER + "-previous"]["id"] == second  # the one before; the older one removed


def _third():
    s = newer()
    s["parts"][0]["image"]["digest"] = "sha256:" + "c" * 64
    return s


@pytest.mark.skipif(not KEPT_UNTIL_ANSWERED, reason="liminal-libs before 1.111.1 removes the older …-previous first")
def test_an_update_whose_new_container_never_answers_keeps_the_older_previous_to_go_back_to(world):
    """The order the user answered (2026-11-30: "Keep it until answered"), on Windows containers: a second update's
    new container never answered, and its undo named the one before back. The older …-previous was removed before the
    swap, so a Roll back… had nothing to go back to; it is kept now, and the Roll back… goes back to it."""
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    first = world.fake.containers[CONTROLLER]["id"]
    _, end = world.carry("update", newer())
    assert end["ok"], end
    second = world.fake.containers[CONTROLLER]["id"]
    assert world.fake.containers[CONTROLLER + "-previous"]["id"] == first
    third = newer()
    third["parts"][0]["image"]["digest"] = "sha256:" + "c" * 64
    ticks = itertools.count(0, 100)
    world.plugin.out.health = lambda host, port, path: False
    world.plugin.out.clock = lambda: float(next(ticks))
    _, end = world.carry("update", third)
    assert end["ok"] is False and "did not answer" in end["answer"]["said"]
    assert world.fake.containers[CONTROLLER]["id"] == second and world.fake.containers[CONTROLLER]["state"] == "running"
    assert world.fake.containers[CONTROLLER + "-previous"]["id"] == first  # the older one, kept to go back to
    assert CONTROLLER + "-before" not in world.fake.containers
    world.plugin.out.health = lambda host, port, path: True
    _, end = world.carry("rollback")
    assert end["ok"], end
    assert world.fake.containers[CONTROLLER]["id"] == first and CONTROLLER + "-previous" not in world.fake.containers


def test_a_restore_of_a_tar_that_is_not_whole_asks_the_engine_nothing(world, tmp_path):
    """Its own look comes before the engine is asked anything (a backup cut since the Roll back… looked): it changed
    nothing, and says so."""
    backup = updated(world)
    cut = tmp_path / "home.tar"
    cut.write_bytes(backup.read_bytes()[:A_ENDS])
    asked = len(world.fake.calls)
    with pytest.raises(Exception, match="home.tar is not a whole tar") as refused:
        world.runtime().restore(VOLUME, "img@" + DIG, cut, lambda w: None, lambda: False)
    assert isinstance(refused.value, getattr(containers, "Unchanged", services.DockerFailed))
    assert world.fake.calls[asked:] == [] and world.fake.steps == []


@pytest.mark.parametrize("cut, why", ((700, "(700 bytes): it was cut short"),
                                      (A_ENDS, ": it ends after an entry, without the end of an archive (cut short)"),
                                      (A_ENDS + 512, "(unexpected end of data): it was cut short, or is no tar")))
def test_a_backup_cut_short_is_not_kept_and_the_update_stops_before_anything_is_touched(world, cut, why):
    """A backup no rollback could put back is not kept as one: cut inside an entry, between two, or after a header."""
    world.grant()
    world.carry("install", spec(), target="docker_engine")
    world.fake.volumes[VOLUME]["files"].update(HELD)
    world.fake.cut_backup = cut
    _, end = world.carry("update", newer())
    assert end["ok"] is False
    assert end["answer"]["said"] == "home.tar is not a whole tar" + (" " if why[0] == "(" else "") + why
    folder = world.folder / "containers" / "backups" / "jenkins-ci"
    assert [f.name for d in folder.iterdir() for f in d.iterdir()] == []  # nothing of it is kept
    current = world.fake.containers["liminal-jenkins-ci-controller"]  # the service as it was: not updated, not stopped
    assert current["image"].endswith("@" + DIG) and current["state"] == "running"
    assert "liminal-jenkins-ci-controller-previous" not in world.fake.containers
    assert world.fake.volumes[VOLUME]["files"] == HELD


def test_the_restore_scripts_touch_nothing_of_the_volume_before_the_backup_is_whole_beside_it():
    """The three scripts as they were seen to run, once, by hand (this PC's Windows PowerShell 5.1 and tar.exe over
    scratch folders standing for C:\\v: no test starts a process): their text, and the order that makes them safe."""
    assert services.PREPARE == (
        r"$ErrorActionPreference = 'Stop'; $s = '\\?\C:\v\.liminal-restore'; "
        r"try { if ([IO.Directory]::Exists($s) -or [IO.File]::Exists($s)) { Remove-Item -LiteralPath $s -Recurse -Force }; "
        r"[void][IO.Directory]::CreateDirectory($s) } "
        r"catch { [Console]::Error.WriteLine('the folder a backup is unpacked into (.liminal-restore) could not be made "
        r"ready (' + $_.Exception.GetBaseException().Message + '): the volume was left as it was'); exit 1 }; exit 0")
    assert services.CLEAN == (
        r"$s = '\\?\C:\v\.liminal-restore'; if ([IO.Directory]::Exists($s) -or [IO.File]::Exists($s)) "
        r"{ Remove-Item -LiteralPath $s -Recurse -Force -ErrorAction SilentlyContinue }; "
        r"if ([IO.Directory]::Exists($s) -or [IO.File]::Exists($s)) { [Console]::Error.WriteLine('what was unpacked of the "
        r"backup could not all be removed: it is in .liminal-restore, which the next restore removes first'); exit 1 }; "
        r"exit 0")
    swap = (
        r"$ErrorActionPreference = 'Stop'",
        r"$v = '\\?\C:\v'",
        r"$s = $v + '\.liminal-restore'",
        r"$kept = ': the volume was left as it was'",
        r"function Say($w) { [Console]::Error.WriteLine($w) }",
        r"function Fail($w) { Say $w; exit 1 }",
        r"function There($p) { [IO.Directory]::Exists($p) -or [IO.File]::Exists($p) }",
        r"function Drop($p) { if (There $p) { Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction SilentlyContinue } }",
        r"if (-not [IO.Directory]::Exists($s)) { Fail ('the backup is not unpacked beside what the volume holds "
        r"(.liminal-restore is not there)' + $kept) }",
        r"$last = $env:LIMINAL_RESTORE_LAST",
        r"if ($last -and -not (There ($s + '\' + $last))) { Drop $s; Fail ('the backup did not arrive whole (its last "
        r"entry is missing)' + $kept) }",
        r"try { foreach ($e in [IO.Directory]::GetFileSystemEntries($s)) { $name = [IO.Path]::GetFileName($e); "
        r"if ($name -eq '.liminal-restore' -or $name -like '.liminal-old.*') "
        r"{ Remove-Item -LiteralPath $e -Recurse -Force } } } "
        r"catch { $why = $_.Exception.GetBaseException().Message; Drop $s; "
        r"Fail ('the unpacked backup could not be made ready (' + $why + ')' + $kept) }",
        r"$n = 0",
        r"while (There ($v + '\.liminal-old.' + $n)) { $n++ }",
        r"$on = '.liminal-old.' + $n",
        r"$o = $v + '\' + $on",
        r"$moved = New-Object System.Collections.ArrayList",
        r"try { [void][IO.Directory]::CreateDirectory($o); foreach ($e in [IO.Directory]::GetFileSystemEntries($v)) { "
        r"$name = [IO.Path]::GetFileName($e); if ($name -eq '.liminal-restore' -or $name -eq $on) { continue }; "
        r"[IO.Directory]::Move($e, $o + '\' + $name); [void]$moved.Add($name) } } "
        r"catch { $why = $_.Exception.GetBaseException().Message; $stuck = 0; "
        r"foreach ($name in $moved) { try { [IO.Directory]::Move($o + '\' + $name, $v + '\' + $name) } "
        r"catch { $stuck++ } }; "
        r"if ($stuck -eq 0) { try { [IO.Directory]::Delete($o) } catch { }; Drop $s; "
        r"Fail ('what the volume holds could not be set aside (' + $why + ')' + $kept) }; "
        r"Fail ('what the volume holds could not be set aside (' + $why + '), and ' + $stuck + ' of its entries could not "
        r"be put back: they are in ' + $on + ', and the backup is whole in .liminal-restore') }",
        r"try { foreach ($e in [IO.Directory]::GetFileSystemEntries($s)) "
        r"{ [IO.Directory]::Move($e, $v + '\' + [IO.Path]::GetFileName($e)) }; [IO.Directory]::Delete($s) } "
        r"catch { Fail ('not all of the backup could be moved up (' + $_.Exception.GetBaseException().Message + '): what "
        r"was not is in .liminal-restore, and what the volume held is in ' + $on) }",
        r"Remove-Item -LiteralPath $o -Recurse -Force -ErrorAction SilentlyContinue",
        r"if (There $o) { Say ('the backup is back; what the volume held before could not all be deleted: it is in ' "
        r"+ $on) }",
        r"exit 0")
    assert services.SWAP == "; ".join(swap)
    for script in (services.PREPARE, services.CLEAN, services.SWAP):  # one line, single quotes alone: one argument
        assert '"' not in script and "\n" not in script and "%" not in script
    at = [next(i for i, line in enumerate(swap) if line.startswith(start)) for start in (
        "if ($last -and", "try { foreach ($e in [IO.Directory]::GetFileSystemEntries($s)) { $name",
        "try { [void][IO.Directory]::CreateDirectory($o)", "try { foreach ($e in [IO.Directory]::GetFileSystemEntries($s)) {"
        " [IO.Directory]::Move", "Remove-Item -LiteralPath $o")]
    # found whole, its leftovers dropped, the old set aside, the new moved up, the old deleted: in this order
    assert at == sorted(at) and len(set(at)) == 5
    before = "; ".join(swap[:at[2]])  # before the swap nothing is moved, and nothing removed but under its own folder
    assert "Move(" not in before and "Delete(" not in before
    assert re.findall(r"Remove-Item -LiteralPath (\S+)", before) == ["$p", "$e"]
    assert set(re.findall(r"Drop (\$\w+)", before)) == {"$s"}
    assert re.findall(r"GetFileSystemEntries\((\$\w+)\)", before) == ["$s"]
    assert all("$kept" not in line for line in swap[at[3]:])  # never said once the backup is being moved up
    for script in (services.PREPARE, services.CLEAN):  # neither names anything but that folder
        assert re.findall(r"Remove-Item -LiteralPath (\S+)", script) == ["$s"]
        assert "$v" not in script and "Move(" not in script


class Counting:
    """A file that counts what is read of it."""

    def __init__(self, path, mode):
        self.f, self.read_bytes = open(path, mode), 0

    def read(self, n=-1):
        got = self.f.read(n)
        self.read_bytes += len(got)
        return got

    def __getattr__(self, name):
        return getattr(self.f, name)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()


def tar_of(files: dict) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for path, raw in files.items():
            info = tarfile.TarInfo(path)
            info.size, info.mtime = len(raw), 0
            tar.addfile(info, io.BytesIO(raw))
    return buf.getvalue()


def test_a_tar_is_found_whole_from_its_headers_alone(tmp_path, monkeypatch):
    big = {"./a/first.bin": b"\0" * (3 << 20), "./b/second.bin": b"x" * (1 << 20), "./c.txt": b"last"}
    raw = tar_of(big)
    whole = tmp_path / "whole.tar"
    whole.write_bytes(raw)
    opened = []

    def opener(path, mode):
        opened.append(Counting(path, mode))
        return opened[-1]
    assert services.whole_tar(whole, opener) == (len(raw), "c.txt") == services.whole_tar(whole)
    assert services.whole_tar(whole).holds == sum(map(len, big.values()))  # answer D: what its files need unpacked
    assert opened[0].read_bytes < 8192 < (4 << 20) < len(raw)  # three headers and the archive's end: never an entry's bytes
    walked, real = [], tarfile.open
    monkeypatch.setattr(tarfile, "open", lambda *a, **k: walked.append(real(*a, **k)) or walked[-1])
    services.whole_tar(whole)
    monkeypatch.undo()
    assert walked[0].members == []  # no entry kept as it walks: a volume of a million files costs no more than one
    ends = []
    with tarfile.open(whole, "r:") as tar:
        while tar.next() is not None:
            ends.append(tar.offset)
    for name, cut, why in (("inside", ends[0] - 4096, "unexpected end of data"),
                           ("between", ends[1], "ends after an entry"),
                           ("header", ends[1] + 512, "unexpected end of data"),
                           ("odd", ends[2] + 100, "bytes): it was cut short"),
                           ("one-block", ends[2] + 512, "ends after an entry"),
                           ("empty", 0, "(0 bytes): it was cut short")):
        part = tmp_path / f"{name}.tar"
        part.write_bytes(raw[:cut])
        with pytest.raises(services.DockerFailed, match=re.escape(f"{name}.tar is not a whole tar")) as refused:
            services.whole_tar(part)
        assert why in str(refused.value), (name, str(refused.value))
    (tmp_path / "exact.tar").write_bytes(raw[:ends[2] + 1024])  # its last entry and the two empty blocks: whole
    assert services.whole_tar(tmp_path / "exact.tar") == (ends[2] + 1024, "c.txt")
    (tmp_path / "noise.tar").write_bytes(b"\x07not a tar at all" * 256)
    with pytest.raises(services.DockerFailed, match="noise.tar is not a whole tar"):
        services.whole_tar(tmp_path / "noise.tar")
    with pytest.raises(services.DockerFailed, match="gone.tar is not there"):
        services.whole_tar(tmp_path / "gone.tar")
    (tmp_path / "none.tar").write_bytes(tar_of({}))  # an empty volume's: no entry, and whole
    assert services.whole_tar(tmp_path / "none.tar") == (10240, "")


def test_the_last_entry_is_named_as_a_path_under_the_folder_it_is_unpacked_into(tmp_path):
    """What the swap looks for: the last entry that can be named to it, as Windows writes a path; the folder's own
    entry, one that climbs out, a name that is not plain text and one too long are passed over for the one before."""
    for names, last in ((["./", "./jobs/", "./jobs/a/config.xml"], "jobs\\a\\config.xml"),
                        (["./a.txt", "./empty-folder/"], "empty-folder"),
                        (["a.txt", "b\\c.txt"], "b\\c.txt"),
                        (["./a.txt", "./"], "a.txt"),
                        (["./a.txt", "./../b.txt"], "a.txt"),
                        (["./a.txt", "./line\nbreak.txt"], "a.txt"),
                        (["./a.txt", "./" + "n" * 1001], "a.txt"),
                        (["./a.txt", "./" + "n" * 1000], "n" * 1000),
                        (["./"], "")):
        t = tmp_path / "t.tar"
        t.write_bytes(tar_of({n: b"" for n in names}))
        assert services.whole_tar(t)[1] == last, names
    assert services._staged("./undecodable-\udcff.txt") == "" and services._staged(".//a//b/") == "a\\b"


def test_the_runner_hands_a_backups_file_to_docker_exe_and_never_reads_it(monkeypatch, tmp_path):
    """A backup put back is never read into this process: its file is opened and handed to docker.exe as its standard
    input (the command reads it), closed once the command ended; bytes and a file together are refused."""
    seen = {}

    def recording(args, **kw):
        seen.clear()
        seen.update(args=args, **kw)
        seen["fed"] = kw["stdin"].read(5) if hasattr(kw.get("stdin"), "read") else None  # the command reads it, not we
        return subprocess.CompletedProcess(args, 0, b"", b"")
    monkeypatch.setattr(subprocess, "run", recording)
    backup = tmp_path / "home.tar"
    backup.write_bytes(b"tar's bytes, as large as a volume")
    assert services.service_run([DOCKER, "-H", PIPE, "run", "-i"], 3600, source=str(backup)) == (0, "", "")
    assert "input" not in seen and seen["fed"] == b"tar's" and seen["timeout"] == 3600
    assert Path(seen["stdin"].name) == backup and seen["stdin"].mode == "rb" and seen["stdin"].closed
    assert services.service_run([DOCKER, "cp", "-", "c:C:\\"], 5, stdin=b"seed") == (0, "", "") and seen["input"] == b"seed"
    assert services.service_run([DOCKER, "ps"], 5) == (0, "", "") and seen["stdin"] is subprocess.DEVNULL
    with pytest.raises(services.DockerFailed, match="from bytes or from a file, not both"):
        services.service_run([DOCKER, "run"], 5, stdin=b"x", source=str(backup))
    with pytest.raises(services.DockerFailed, match="gone.tar could not be read"):
        services.service_run([DOCKER, "run"], 5, source=str(tmp_path / "gone.tar"))
    # through the plugin: its own runner hands the file on by name; a runner written before 0.3.2 is asked as before
    given = {}
    p = WindowsContainersPlugin(PowerShell(runner=FakeWindows(), env={}), system="win32", env={},
                                exists=lambda path: path in HOST_FOLDERS,
                                service_runner=lambda argv, timeout, **kw: given.update(kw) or (0, "", ""))
    assert p._service_command([DOCKER], 5, source=str(backup)) == (0, "", "") and given["source"] == str(backup)
    given.clear()
    p._service_command([DOCKER], 5)
    assert "source" not in given


# -- 0.3.6 (T37d; the T37c review's M2): a container's standard error streamed into a file of its own -----------------
def test_the_service_runner_writes_a_commands_errors_to_the_file_err_names(monkeypatch, tmp_path):
    """With `out` and `err`, docker.exe's output and errors go to their own files as they come (the library streams a
    container's log through two pipes): nothing held here, its errors answered "". Undone (no `err`), its errors are
    held whole and given back."""
    seen = {}

    def run(args, **kw):
        seen.update(kw)
        kw["stdout"].write(b"2026-12-04T10:00:00Z out\n")
        kw["stderr"].write(b"2026-12-04T10:00:01Z err\n")
        return subprocess.CompletedProcess(args, 0, None, None)
    monkeypatch.setattr(subprocess, "run", run)
    out, err = tmp_path / "out", tmp_path / "err"
    got = services.service_run([DOCKER, "-H", PIPE, "logs", "--timestamps", "c"], 5, binary=True, out=str(out),
                               err=str(err))
    assert got == (0, b"", "") and seen["stderr"] is not subprocess.PIPE
    assert out.read_bytes() == b"2026-12-04T10:00:00Z out\n" and err.read_bytes() == b"2026-12-04T10:00:01Z err\n"


@pytest.mark.parametrize("runner_takes_err", [True, False])
def test_a_removal_keeps_the_containers_errors_through_its_own_pipe(tmp_path, runner_takes_err):
    """The plugin's runner takes `err=`, so the library's DockerRuntime hands it a pipe for the container's standard
    error (never given back whole); a service runner (a test's) that does not take it has its errors written there
    once it answered. Either way the kept log holds them, after a line that says so. Undone (no `err=`), the library
    reads the plugin's runner as one that gives errors back whole."""
    from liminal_libs.machines.dockerruntime import DockerRuntime

    if not hasattr(DockerRuntime, "_takes"):
        pytest.skip("liminal-libs older than 1.116.4 streams no log: it asks no err=")

    w = World(tmp_path)
    if runner_takes_err:
        fake = w.fake
        w.plugin._service_runner = (lambda argv, timeout, stdin=None, env=None, binary=False, out=None, source=None,
                                    err=None: standins.FakeDocker.__call__(fake, argv, timeout, stdin=stdin, env=env,
                                                                           binary=binary, out=out, err=err))
    assert DockerRuntime(["docker"], w.plugin._service_command)._takes("err")
    w.grant()
    _, end = w.carry("install", spec(), target="docker_engine")
    assert end["ok"], end
    w.fake.logs[CONTROLLER] = ["2026-12-04T10:00:00Z started"]
    w.fake.err_logs[CONTROLLER] = ["2026-12-04T10:00:01Z a warning"]
    _, end = w.carry("remove")
    assert end["ok"], end
    (kept,) = (tmp_path / "logs" / "containers").glob(f"{CONTROLLER}.*.log")
    stream, sections = "output", {"output": [], "error": []}  # (the two pipes are read on threads of their own)
    for line in kept.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"--- {CONTROLLER}: its standard "):
            stream = line.split()[-2]
        else:
            sections[stream].append(line)
    assert sections == {"output": ["2026-12-04T10:00:00Z started"], "error": ["2026-12-04T10:00:01Z a warning"]}


def test_the_plugins_own_runner_hands_err_to_service_run(monkeypatch):
    """0.3.6 (T37d; the T37c review's M2): with no stand-in runner, the plugin's service command hands `err` on to
    service_run (nothing run here: service_run is a stand-in). Undone, the errors come back whole."""
    import types

    from plugin_platform_windows_containers import WindowsContainersPlugin, services

    seen = {}
    monkeypatch.setattr(services, "service_run", lambda argv, timeout, **kw: seen.update(kw) or (0, b"", ""))
    bare = types.SimpleNamespace(_service_runner=None)
    got = WindowsContainersPlugin._service_command(bare, ["docker", "logs", "c"], 5, binary=True, out="o", err="e")
    assert got == (0, b"", "") and seen["out"] == "o" and seen["err"] == "e"
