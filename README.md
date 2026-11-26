# plugin-platform-windows-containers

Windows containers for Liminal: the Containers and Windows Sandbox features, the engines that run Windows containers
with their containers (process or Hyper-V isolation) and images, Windows Sandbox and its `.wsb` files; a container
started, stopped or removed, a sandbox launched or closed, each change confirmed.

The user's words (2026-11-08): "also if there is a windows container format, a plugin for that, ... and a plugin for
windows virtualization too"; earlier: "basically the platform is the interface for the software/hardware which
facilitates the liminal framework".

## Windows' container formats

Windows has two of its own, and this plugin covers both:

- **Windows Server containers**: OCI images made from Windows Server Core or Nano Server (`mcr.microsoft.com/windows/...`),
  run by an engine (Docker Engine as the `docker` service, Docker Desktop switched to Windows containers, Mirantis
  Container Runtime, or containerd with nerdctl) through Windows' Host Compute Service (`vmcompute`) and Host Network
  Service (`hns`), on the Containers feature. Each runs with **process isolation** (sharing this Windows' kernel: the
  image's build must be this host's, but Windows Server 2022 images run so on Windows 11 and Windows Server 2025, and
  Windows Server 2025 images on Windows 11 24H2 and later) or **Hyper-V isolation** (a utility VM of its own, running
  older images too; Windows 10 and 11 default to it, so it needs Hyper-V).
- **Windows Sandbox**: a clean, throwaway Windows in a window, Hyper-V isolated (the Containers-DisposableClientVM
  feature), configured by a `.wsb` file (XML: networking, the GPU, the microphone, the camera, the printers, the
  clipboard, folders of this PC mapped in read-only or writable, a command at logon, its memory). Windows 11 24H2 added
  its command, `wsb` (start, list, connect, stop).

Linux containers (Docker Desktop's default, Docker in WSL) are not Windows containers: the Docker and WSL plugins have
them, and this plugin offers no Docker instance of its own (the framework's services are Linux images).

## What it reads

One PowerShell read (the library's `machines.windows.PowerShell`, windowless) gives everything the page shows; every
program it asks is started with no window (`CreateNoWindow`), its output and errors apart, within 20 seconds:

- The rights (elevated; Hyper-V Administrators), Windows' build, whether the hypervisor runs.
- The features (`Win32_OptionalFeature`, readable by anyone): Containers, Windows Sandbox, Hyper-V, the Virtual Machine
  Platform; the services: `vmcompute`, `hns`, `docker`, `com.docker.service`, `containerd`.
- The engines: the docker command asked at each Docker engine pipe there is (`docker_engine`, `docker_engine_windows`,
  `dockerDesktopWindowsEngine`) and at each docker context's pipe (`docker info`): one saying `OSType: windows` is
  listed with its containers (`docker ps -a`, each one's isolation from `docker container inspect`) and its images
  (`docker images`, each one's Windows build from `docker image inspect`); one engine reached at two pipes once; Docker
  Desktop running Linux containers said so (switch it to Windows containers); a pipe denied said so (join
  docker-users). containerd through `nerdctl` (its default namespace).
- Which images this Windows runs, and with which isolation (Microsoft's version compatibility).
- Windows Sandbox: `wsb --raw list` (the sandboxes running), or its program (`WindowsSandbox.exe`); the `.wsb` files
  in the platform's folder's `windows-containers/sandboxes` (`LIMINAL_PLATFORM_DIR`, else the data folder's
  `platform/`), each read and said in words (a file declaring a DOCTYPE or an ENTITY, or over 64 KB, is not read; a
  mapped folder missing on this PC is said, since Windows Sandbox would not start).
- The compute systems the Host Compute Service runs (`hcsdiag list`: Windows containers, Windows Sandbox, WSL 2's VM),
  only when the platform is elevated or in Hyper-V Administrators.

What is read is kept 10 s; a change reads again. Nothing runs between asks.

Present when Windows containers or Windows Sandbox is turned on; otherwise not present, saying how to turn them on
(`Enable-WindowsOptionalFeature -Online -FeatureName Containers, Containers-DisposableClientVM -All`, as administrator,
then a restart), or that the edition has neither (Windows Home). On Linux or macOS it is not for this machine at all.

## The changes, each confirmed on the page

| Button | Hook | What runs |
| --- | --- | --- |
| Start | `start_container(name, engine, container_id)` | `docker -H <pipe> start <id>` (or `nerdctl start`) |
| Stop | `stop_container(name, engine, container_id)` | `docker stop`: asked to shut down, ended after 10 s |
| Remove… | `remove_container(name, engine, container_id, accept_force)` | `docker rm` (its image and named volumes kept); a running one confirmed again, then `rm -f` |
| Launch… (a `.wsb`'s row) | `launch_sandbox(path, accept_settings, seen)` | its settings are the confirmation; `wsb --raw start --config <its XML>`, then `wsb connect` for its window (or `WindowsSandbox.exe <file>`) |
| Launch Windows Sandbox… | `launch_sandbox(path, accept_settings)` | any `.wsb` by its path (its settings said and confirmed again), or Windows Sandbox's own defaults |
| Close… | `stop_sandbox(sandbox_id)` | `wsb stop --id <id>` |

A container is always named to its engine by its Id, and the name the page showed must still be its name; the engine is
one the read found, never one typed. A second confirmation is a refusal naming the argument that accepts it
(`Refusal.accept`), which the platform's page (0.6.0) asks as its own step. A change runs as the platform does; denied
(the engine's pipe is for administrators and its group), it is asked again through Windows' prompt (UAC) when
`LIMINAL_ELEVATE=prompt`, else it fails saying how to give it the rights.

The read hooks `engines`, `containers`, `images` and `sandboxes` give the same as lists, for the platform's other clients.

## Liminal's services (0.3.0)

It hosts Liminal's services through liminal-libs 1.93.0's one "run a service" interface (`ContainerHost`: `hosting`,
`service_plan`, `approve_plan`, `apply_plan`, `service_work` and the rest), on each Docker engine for Windows containers
at its pipe. A service plugin's plan is said in this plugin's words and approved on its page (each accept in turn); its
work runs `docker.exe -H npipe:////./pipe/<pipe>` directly, windowless, never a PowerShell script, a secret by
environment alone. Windows images only, each with the isolation its pinned build gets here (process where it can,
Hyper-V otherwise; newer than this Windows: cannot). Every service joins the engine's one `nat` network (Windows holds
one per host: Liminal never makes or removes one), which the plan says "differs" and asks you to accept. GoCD and
Buildbot are not offered here yet: their makers publish Linux images alone.

Since 0.3.1 (liminal-libs 1.95.0's hooks): the firewall is told the `nat` network as the engine has it (its prefix
reserved as it is, HNS giving the addresses, shared, no route); each target says this Windows' build and the isolation
a pin of that build gets (`os_build`, `isolation`), so that a service plugin picks its pin with
`containers.choose_pin(pins, options["target"])`; GoCD and Buildbot are told "not yet" through `no_spec_fit`; and each
plan says where the engine keeps its data (`docker info`'s DockerRootDir).

Since 0.3.2 (the review of 2026-11-26) a rollback's backup is put back beside what the volume holds. The tar is checked
whole on this machine first (its headers alone are read: every entry's bytes there, the archive's end after the last);
`docker.exe` reads it from its file itself, so nothing of it is held by the platform, whatever its size; the image's
tar.exe unpacks it into a folder of its own inside the volume (`.liminal-restore`); and only once it is whole there
(tar.exe ended well, and the backup's last entry is there) does the image's PowerShell set the volume's files aside by
renames (`.liminal-old.N`), move the backup's up, and delete the old, last. Before 0.3.2 the whole tar was read into
memory and the volume was emptied first, so an unpack that failed left the volume empty. A stream cut on its way, a
volume without room for both, a container that does not start: each leaves the volume as it was, and says so; a
failure during the swap says where the backup and what the volume held are, or that it cannot be said. It needs room
for both, and a restore without it is refused, nothing changed (the user, 2026-11-27: "refused, nothing changed"): the
room on this machine's disk that holds the engine's data folder (DockerRootDir, where its volumes are) is read before
the engine is asked anything, and a backup whose files need more is refused, saying what its data needs, what is free
and what more is needed; where it cannot be read, that is said (not known) and the unpack tried. A restore that changed
nothing says so to liminal-libs 1.111.0 (`containers.Unchanged`), whose Roll back… puts the backup back before it swaps
the containers and then starts the service again as it was. A backup is kept only once it is whole, too: one that is
not is deleted, and the update stops before anything of the service is touched. Each container an update makes names
the backup that update made (the label `liminal.backup`, handed to docker.exe as every label of Liminal's): liminal-libs
1.111.0 puts back exactly that one (the user, 2026-11-30: "Label with its backup"), never a newer whole backup a later
update made before it failed. An update sets the current container aside as `...-before` until its new one has
answered, and keeps the older `...-previous` until then (liminal-libs 1.111.1; the user, 2026-11-30: "Keep it until
answered"): an update that fails leaves it to go back to.

## Its API

What it attaches to, as its page shows it (plugin API 2.2: `apis.py`, read on the makers' pages on 2026-11-11), each
one's parts and commands, those the plugin uses first and the rest after them:

- **Windows containers (Host Compute Service)**: [Containers on Windows](https://learn.microsoft.com/en-us/virtualization/windowscontainers/),
  [isolation modes](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/hyperv-container),
  [version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility),
  the [Host Compute System](https://learn.microsoft.com/en-us/virtualization/api/hcs/overview) and hcsdiag.
- **Docker Engine on Windows (named pipes)**: [Configure Docker in Windows](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-docker/configure-docker-daemon),
  [dockerd](https://docs.docker.com/reference/cli/dockerd/) and the [docker CLI](https://docs.docker.com/reference/cli/docker/).
- **nerdctl (containerd)**: [nerdctl](https://github.com/containerd/nerdctl) and its
  [command reference](https://github.com/containerd/nerdctl/blob/main/docs/command-reference.md).
- **Windows Sandbox (wsb)**: [Windows Sandbox](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/),
  its [command line](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-cli)
  and [its .wsb configuration](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file).

`api_facts()` says what the last read holds, asking nothing: the features and services, each engine at its pipe,
containerd, Windows Sandbox, how long ago. `LIMINAL_VENDOR_PAGES=1 pytest tests/test_apis.py` checks that every address
on the cards still answers.

## What it needs of a machine

Since 0.3.4 it says so in `NEEDS` (liminal-libs 1.103.0's `needs`): Windows, and an edition whose Windows Features
list Containers or Windows Sandbox, required; Hyper-V isolation (the feature and Windows' hypervisor), Windows
Sandbox's own requirements (AMD64 or Arm64, virtualization on in the firmware, 4 GB of memory, 1 GB free) and the
internet for image pulls, each a part. A platform that judges needs leaves it out of its list while both features
are off, saying how to turn them on, and where Windows has neither; a Windows Server, whose features are roles, is
never hidden.

## From the command line

```
python -m plugin_platform_windows_containers status
python -m plugin_platform_windows_containers engines | containers | images | sandboxes
python -m plugin_platform_windows_containers start iis [--engine docker_engine]
python -m plugin_platform_windows_containers stop iis
python -m plugin_platform_windows_containers remove iis [--force]
python -m plugin_platform_windows_containers sandbox C:\Users\you\Desktop\tools.wsb [--accept]
python -m plugin_platform_windows_containers sandbox                  # Windows Sandbox's own defaults
python -m plugin_platform_windows_containers close-sandbox <id>
```

## Tests

```
python -m pytest -q
```

Over a stand-in for `powershell.exe` only (recorded JSON: this PC's own read, and the same read's shape with the
commands' outputs as docker, nerdctl, wsb and hcsdiag print them); no test starts a process or reaches the network.
