# Changelog

## 0.3.6 (2026-12-04)

The T37d review's m3: its floor is liminal-libs 1.116.5 (it was 1.95.0). Beside 1.116.4, which asks `err` too, the
library read its two pipes without counting the turns of their output and errors in the room it asks, and cut docker's
own words at 300 characters before it masked them (the T37c verify's V7); 1.116.5 counts them and masks first. A test
reads the floor (tests/test_plugin.py).

A container's standard error streamed into a file of its own (T37d; the T37c review's M2). The library's `DockerRuntime`
keeps a service container's log before it removes it, streamed a line at a time through a pipe its runner writes to
(`out=`); its standard error went through the runner's `stderr=PIPE` and came back whole, held in memory (twice per
removal: its size, then its keeping). Now `service_run` takes `err=`: with `out`, the command's errors are written to
that file as they come and its errors answer "", so the library hands it a second pipe and both streams are read a line
at a time. `_service_command` hands `err` on; a test's service runner that takes none has its errors written there once
it answered. With a library older than liminal-libs 1.116.4 nothing asks `err` (its floor: above). The API card's words
are unchanged (the same listed command, still read whole before the container is removed).

- `plugin_platform_windows_containers/services.py`: `service_run(..., err=None)`, `takes`, `errors_into`.
- Tests (tests/test_services.py): the runner writes errors to `err`'s file; a removal keeps the container's errors
  through their own pipe, for a service runner that takes `err` and one that does not. Each fails with its change undone
  (Desktop/planning/logs/2026-12-04/t37d/build-tests.log).

## 0.3.5 (2026-12-04)

The API card names the whole log a service's container leaves (T37; liminal-libs 1.115.1, T47 review M4; the user:
"Keep all logs until an agent analyzes them"). The services' runtime is the library's `DockerRuntime` at the engine's
pipe, and since liminal-libs 1.115.1 it reads `docker -H PIPE logs --timestamps NAME` (all of it, no `--tail`) before a
service's container is removed, kept in a new file in the platform's `logs/containers` folder, secrets masked: the
Docker card now names that read on its own, beside the last lines' `logs --tail N --timestamps`. The plugin's own code
is unchanged; with an older library the read is not made and its test is skipped.

- `test_the_card_names_the_whole_log_kept_before_a_container_is_removed`: the service flow reads a container's whole
  log at its pipe before it removes that container, and the card names the read with what it is for (fails without the
  card's call).

## 0.3.4 (2026-12-01)

What it needs of a machine, said for the platform (Monday list item 19, part two; the user, 2026-11-18: a plugin whose
needs this machine cannot meet is not shown in the list on the left). `NEEDS` (liminal-libs 1.103.0's `needs`, read
by name and never called): Windows ("Windows containers are Windows' own", as `not_for_here()` says elsewhere) and an
edition whose Windows Features list Containers or Windows Sandbox, required. The rest are parts, each said unavailable
on its own while the plugin stays: the Microsoft-Hyper-V feature and Windows' hypervisor (Hyper-V isolation, and
Windows Sandbox), Windows Sandbox's own requirements from Microsoft's "Install Windows Sandbox" (AMD64, or Arm64 from
Windows 11 22H2; virtualization on in the BIOS or UEFI; 4 GB of memory; 1 GB free; its two cores left out, which
Windows 11 needs itself), and the internet for image pulls. Its engine, vmcompute, hns and the pipe's rights stay its
validity.

A platform that judges needs then leaves it out of its list while both features are off, as on this PC on 2026-11-26
(red: "turn it on in Windows Features", the plan's decision 18), and on Windows Home and on a Linux (shaded on
Connections' Plugins tab: nothing changes it there). A Windows Server, whose features are roles, is never hidden:
judged by the plugin's own status as before. A service plugin asking it while it is out of the list gets the
platform's refusal, as for a plugin not valid today. Its base's rows are read through `getattr` alone, so an older
library loads it as before, and the floor stays at liminal-libs 1.95.0.

- Made as 0.3.2 on 0.3.1 (2026-11-26) and carried onto 0.3.3: main's own 0.3.2 and 0.3.3 came first, so it is 0.3.4.
  Nothing in it changed.
- Tests: `tests/test_needs.py`: the getattr idiom by ast, its nine rows and their words, `not_for_here()` agreeing
  with its Windows row, the library's own check of them, and their judgement against the library's recorded machines
  (the features on; this PC with both off; Windows 11 Home; Windows Server; little memory and room; every Linux).

## 0.3.3 (2026-11-30, provisional)

The user's answer of 2026-11-30 to what NL 6 left open ("Keep it until answered"), on liminal-libs 1.111.1. Needs
nothing new: the suite also holds on liminal-libs 1.111.0 and 1.110.1, where the new tests are skipped.

- **An update keeps the older `...-previous` until its new container has answered.** liminal-libs 1.111.1 removes it
  only then, since the Windows engine keeps the container an update sets aside under `...-before`, as Docker's: an
  update whose new container never answers keeps it, and a Roll back… goes back to it. The plugin's code did not
  change (its runtime is built on the library's DockerRuntime). Its card's `docker rename` said `...-previous` at once,
  as before liminal-libs 1.111.0; it says `...-before` until the new one has answered, and when the older one goes.
- Tests: while a second update's new container is waited for, all three containers are there, and the older one is
  removed only once the new one has answered; a second update whose new container never answers keeps it, and the
  Roll back… goes back to it (both skipped before liminal-libs 1.111.1); the card says it. Taken out once each, the
  card's words and the library's two pieces fail one of them (3 of 3).

## 0.3.2 (2026-11-27)

One finding of the review of 2026-11-26 (item 14; plugins-os-ai P2-3), a P2. No new requirement.

- **A rollback's backup is put back beside what the volume holds** (`services.py`: `WindowsRuntime.restore`). It read
  the whole tar into the platform (`read_bytes`, held again by the pipe to docker.exe), then emptied the volume
  (`Get-ChildItem C:\v | Remove-Item`), and only then unpacked: a tar.exe that failed or ran out of its hour, a stream
  cut on its way or a platform out of memory left the service's volume empty, with nothing saying so. Now:
  - the tar is checked whole on this machine before the engine is asked anything (`whole_tar`: its headers alone are
    read, one kept at a time: every entry's bytes there, the archive's end after the last);
  - docker.exe reads it from its file itself (`source`, through `service_run`, the plugin's `_service_command` and the
    runtime's `_fed`): nothing of it is held here;
  - the image's PowerShell makes an empty folder inside the volume (`PREPARE`: `.liminal-restore`), the image's tar.exe
    unpacks into it, and what an unpack that failed left there is removed (`CLEAN`);
  - only then does `SWAP` look for the backup's last entry there (tar.exe ends well on a stream cut between two
    entries too), set what the volume holds aside by renames (`.liminal-old.N`, each put back if one cannot be), move
    the backup's entries up, and delete the old, last.

  Every failure before the swap ends with "the volume was left as it was", tar.exe's or docker's own words before it;
  one during the swap says where the backup and what the volume held are; one whose own words did not come (a
  docker.exe that never answered) says that it cannot be said. What could not be deleted of the old at the end is said
  on the work's lines, and the restore stands. It needs room for both.
- **A backup is kept only whole** (`WindowsRuntime.backup`): the tar is checked with `whole_tar` once tar.exe ended. One
  that is not whole, or whose tar.exe failed, is deleted, and the update stops, in words, before anything of the
  service is touched (it was kept as the backup, and `0` bytes were said for one that was not there).
- **The three scripts** are one line each with single quotes alone (nothing of them depends on how a command line
  carries a line break or a double quote), every path `\\?\C:\v\...` (no length refuses it), a failure one line on
  their errors.

- Then the user's answers of 2026-11-27 (the review's second pass, 2026-11-30). **A restore with no room for both
  copies is refused, nothing changed** (answer D): the room on this machine's disk that holds the engine's data folder
  (`free_on(data_root())`: its volumes are there) is read before the engine is asked anything, and a backup whose
  files need more (`whole_tar`'s `holds`, counted from its headers) is refused with what its data needs, what is free
  and what more is needed; where it cannot be read, the room is said not known and the unpack tried. **A restore that
  changed nothing says so** (answer 6, "Restore first, swap after", in liminal-libs 1.111.0): PREPARE's and an
  unpack's failures, the room's refusal, a tar not whole on this machine and a swap whose own words end "the volume
  was left as it was" raise `containers.Unchanged` (DockerFailed on a library before it), so that the Roll back… starts
  the service again as it was; one that may have changed it (during the swap, or with no words) still leaves it
  stopped. On 1.111.0 a backup that is not whole is refused by the library itself as the Roll back… is planned.

- And the user's answer of 2026-11-30 ("Label with its backup"): liminal-libs 1.111.0 names on each container an
  update makes the backup that update made (`liminal.backup`), and its Roll back… puts back exactly that one. Here
  nothing changes in the code: `create` hands docker.exe every label it is given, and the rows are the library's
  (`DockerRuntime._part_row`). A test holds it for this engine: two later updates whose pull failed after their whole
  backups, the first update's backup kept and put back.

Not this plugin's to change, said to the library: the same restore in its `machines/dockerruntime.py`; a failed backup
leaves its dated folder, which a later rollback takes for the latest; a rollback names the previous part back before it
puts the data back, so one whose restore fails cannot be asked again. (Each is done in liminal-libs 1.111.0.)

Tests: a backup put back from its file (no bytes handed over, the three steps and their commands, the volume as the
backup had it); each failure before the swap (a stream cut inside an entry and between two, no room, an entry that
cannot be set aside, a container that does not start, a docker.exe that never answers): the volume as it was, in
those words, what was unpacked removed; what could not be removed said, and removed by the next restore; a swap whose
own words did not come never said to have left the volume as it was; what it says while it ends well on the work's
lines; a backup not whole on this machine never put back, the engine not asked; a backup cut short not kept, the
service as it was; the scripts' text and their order; a tar found whole from its headers alone (what is read is
counted, nothing of it kept), each way of being cut refused; the last entry as the swap is told it; the runner handing
a file to docker.exe and closing it. Each part taken out once fails one of them (31 of 31). The scripts were run once by
hand with this PC's Windows PowerShell 5.1 and tar.exe (bsdtar 3.8.9) over scratch folders standing for `C:\v` (no test
starts a process): a whole backup over a changed volume (read-only, hidden and system files, a path of more than 260
characters, names with spaces and brackets), a stream cut inside an entry and between two, an earlier restore's
leftovers in the volume and in the backup, an empty volume, an empty backup, a file of the volume held open (nothing
set aside, the volume as it was). Not tried: a Windows container (no engine was asked), an image's own tar.exe and
PowerShell, a volume without room; this PC has long paths on (LongPathsEnabled 1), so `\\?\` was not seen to matter.
The second pass: a restore without room refused with both numbers and the engine asked nothing, the room not known
said, the room read on this machine's disk (the reader itself over a test folder; the tests' world is given its
word), a tar not whole on this machine, the service started again on liminal-libs 1.111.0 after each failure before
the swap and never after one that may have changed the volume; on liminal-libs 1.110.1 and 1.111.0 alike. Each part
taken out once fails one of them (10 of 10). The scripts did not change. The label (2026-11-30): two updates that
failed after their whole backups, the backup of the update undone kept and put back, never a newer one; on liminal-libs
1.110.1 it is skipped (the newest whole backup is put back there).
Seen by the way: this PC's tar.exe ends with an access violation (0xC0000005) on a name with characters outside its
ANSI code page (CJK, Greek); a backup of such a volume then fails, and the update stops with nothing kept.

## 0.3.1 (2026-11-25)

On liminal-libs 1.95.0's hooks (SERVICE-INTERFACE.md §9.2); needs liminal-libs>=1.95.0.
- **The engine's own network, in the library's words**: its runtime's `network_want` answers `{"network": "nat",
  "found": <the nat prefix read>, "assigns": "hns", "shared": True, "route": False}`, so the firewall reserves that
  prefix as it is (none handed out of the pool, no address given: HNS gives them), records it shared, and makes no
  route; the base names `nat` on the install line and in `create`, and its Remove never drops it ("left as it is
  (shared)"). `create` joins the network the base names and refuses any but `nat`.
- **Each target's build**: `Target.os_build` (this Windows' build) and `Target.isolation` (what a pin of that same build
  gets here: process, or Hyper-V on a client that needs it). A service plugin picks its pin with
  `containers.choose_pin(pins, options["target"])` at Install…; the plugin's own `choose_pin` stays for its fit.
- **GoCD and Buildbot "not yet"** through the base's `no_spec_fit(target, owner)`, in place of its own `hosting`.
- **Where the data lives**: `read_root` on its runtime, so each plan says the engine's DockerRootDir
  (C:\ProgramData\docker) beside the target's words; `docker -H PIPE info --format {{json .DockerRootDir}}` is named on
  its API card.
- **Its tests** use the library's `standins.FakeWindowsDocker` in place of their own copy.

## 0.3.0 (2026-11-25)

Windows containers host Liminal's services: liminal-libs 1.93.0's one "run a service" interface (`ContainerHost`) on each
Docker engine for Windows containers at its own pipe, through the library's `DockerRuntime` (services.py:
`WindowsRuntime`). Monday list items 34 and 35's foundation; service-containers-design §4.2 and the networking design's
§5.2. Needs liminal-libs>=1.93.0.
- **Its targets**: each Docker engine for Windows containers at its pipe (Docker Engine, Docker Desktop switched to
  Windows containers), ready while it answers; one engine at two pipes once. A denied pipe ("denied": docker-users),
  one not answering, and Docker Desktop running Linux containers ("other kind": the Docker plugin hosts those, and no
  plugin switches its kind) are not ready and are asked nothing; containerd through nerdctl is listed, "not offered"
  until its port mappings and restart choices are checked.
- **docker.exe, run directly** (`docker.exe -H npipe:////./pipe/<pipe> ...`), windowless, never inside a PowerShell
  script; no UAC path for a service's commands, so a secret given by environment (`-e NAME`, its value in docker.exe's
  environment alone) is never handed to an elevation. The runner leaves Liminal's variables and every plugin's declared
  pairs out of docker.exe's environment.
- **Windows images alone, each part's isolation from its pin's `os_build`** against this Windows' build (`runs_here`,
  Microsoft's version compatibility): process isolation where that build runs that way here, Hyper-V isolation
  otherwise (it needs Hyper-V: "cannot" while it is off); an image newer than this Windows, or with no build pinned,
  cannot; a Linux image cannot. `choose_pin` picks, of a service's Windows pins, the one this Windows runs best. The
  fit says each part's isolation and its size (Server Core images are several GB).
- **GoCD and Buildbot "not yet"** (decision 14 a: their makers publish Linux images alone): their fit on every target
  says so, for the Linux spec they hand and for any Windows spec made for them.
- **The engine's one NAT network** (N26): Windows holds one per host, so Liminal makes none and removes none. Every
  service joins the engine's own `nat` (read at each plan: "cannot" while it is not there), and the fit says "differs"
  (one service can reach another's ports there), which asks accept_differs; the firewall's plan carries no route (the
  Windows firewall's own stack). HNS hands out the addresses (no `--ip` until it is checked on the engine's own NAT
  network) and Docker's own names find a container by its name (no network aliases). Its segments are that one shared
  `hns-nat` segment, its members by their containers' labels.
- **Ports**: WinNAT's mappings on this PC's IPv4 addresses; a port meant for this PC alone "differs" (Windows' NAT takes
  no host address, so it is published on every address too, and Windows Firewall decides who reaches it).
- **Data and files**: named volumes at the image's `C:\` paths; seeds as one tar at `C:\`; a readable file by
  `cmd /S /C type` while it runs, `docker cp` when stopped; an update's backup through the image's own tar.exe (`run
  --rm --network none --isolation ...`), a rollback's put back after the image's PowerShell empties the volume.
- **Its page** gains Liminal's services, Waiting for your answer, Service plugins and Kept data (the base's), read only
  once a service plugin asked, a grant, a plan or a work is held, or an engine lists a container named as a service's.
- **Its own changes guarded**: Remove… of a service's container is refused, pointing at its owner's page; its own change
  hooks (start_container, stop_container, remove_container, launch_sandbox, stop_sandbox) are its page's alone
  (PAGE_ONLY_HOOKS, N1 a); its reads are declared (READ_HOOKS: engines, containers, images, sandboxes).
- Its API card names every command a service's plans run (create, cp, rename, run, exec, logs, inspect, volume ls,
  inspect, create and rm, network inspect nat, image inspect, pull), each with what it is used for.
- Tests: `test_services.py` (a Windows engine on the library's FakeDocker taught docker.exe's pipe and Windows' paths,
  beside the stand-in firewall and service plugins on a real apps.App: the exact argv at the pipe, the canary secret,
  the isolation from recorded builds, a Linux image refused, GoCD and Buildbot "not yet", the nat network never made or
  removed, the engines not ready, the guards, the conformance sequence); each of its 24 gates taken out once made a
  test fail.

## 0.2.1 (2026-11-15)

Drawn under the platform's Virtualization plugins section, in the list on the left (the user: "platform needs a virtualization plugins section"; "just like cloud plugins"; "docker, libvirt, kubernetes, lxc should be in virtualization"): `SECTION = "virtualization"`, liminal-libs 1.51.0's machine-plugin attribute. liminal-platform 0.26.0 draws it; an older platform keeps the plugin under Machine plugins. Nothing else changes.

## 0.2.0 (2026-11-11)

Its API on its page (plugin API 2.2, liminal-libs 1.49.0; the user: "each plugin should reflect the the API its attached
to, and present links that provide documentation, the plugin interface should more or less contain what it already has,
BUT, it should also expose more of what the API is about"). Needs liminal-libs>=1.49.0.

- `apis` (apis.py): four cards, read on their makers' pages on 2026-11-11. **Windows containers (Host Compute
  Service)**: Microsoft's Windows containers documentation (isolation modes, version compatibility, base images, the
  container platform, requirements, troubleshooting, the HCS's own reference), 13 parts (features, the platform's
  services, isolation, version compatibility, base images and the compute systems used; networking, storage, gMSA, GPU,
  resource controls, Dockerfiles, Kubernetes not), the CIM classes, services and `hcsdiag list` it reads. **Docker Engine
  on Windows (named pipes)**: Microsoft's Configure Docker in Windows, dockerd's pipes, the CLI pages, Docker Desktop and
  its license; the pipes listed, `docker context ls`, and at each pipe `info`, `ps`, `container inspect`, `images`,
  `image inspect`, `start`, `stop`, `rm`, beside run, pull, exec and logs it does not. **nerdctl (containerd)**: its
  command reference, containerd's documentation; `info`, `ps`, `images`, `start`, `stop`, `rm`. **Windows Sandbox
  (wsb)**: its overview, its command line, the .wsb configuration and its samples; `wsb --raw list`, `start`,
  `connect`, `stop`, WindowsSandbox.exe with a .wsb, beside exec, share and ip.
- `api_facts()`: what the last read holds, asking nothing: Windows, the Containers feature, vmcompute and hns, the
  compute systems listed; each Docker engine at its pipe (its version, Windows or Linux containers, its default
  isolation and counts, or why it does not answer); containerd's version; Windows Sandbox's command and the sandboxes
  running; how long ago.
- Tests: the cards are sound; they name every program and command the plugin runs (read from the scripts the stand-in
  powershell.exe is given: the read's Invoke-Native calls and each change's) and every cmdlet the read runs, and no
  other; the facts ask nothing; with LIMINAL_VENDOR_PAGES=1, every address on the cards answers (all did on 2026-11-11).

## 0.1.0 (2026-11-08)

The first release: Windows containers for the platform (the user: "also if there is a windows container format, a plugin
for that"), on the library's MachinePlugin and machines.windows.PowerShell (liminal-libs 1.30.0):

- One read of the rights, Windows' build, the features (Containers, Windows Sandbox, Hyper-V), the services (`vmcompute`,
  `hns`, Docker's, containerd's), the engines at their pipes and contexts (Windows engines listed with their containers'
  isolation and their images' builds; Linux ones and denied pipes said), containerd through nerdctl, Windows Sandbox
  (`wsb` or its program, the sandboxes running, the `.wsb` files in the platform's folder) and, with the rights, the
  Host Compute Service's compute systems (`hcsdiag list`); every program started with no window, within 20 s.
- Which images this Windows runs with process or Hyper-V isolation (Microsoft's version compatibility).
- Present when Windows containers or Windows Sandbox is on; how to turn them on when off; not for Linux or macOS.
- The page's tables (Engines, Containers, Images, Windows Sandbox, Sandboxes running, Compute systems) and forms: a
  container started, stopped or removed (a running one confirmed twice), Windows Sandbox launched with a `.wsb` (its
  settings said first) or its defaults, a sandbox closed.
- A denied change asked again through UAC with `LIMINAL_ELEVATE=prompt`.
- `python -m plugin_platform_windows_containers status | engines | containers | images | sandboxes | start | stop |
  remove | sandbox | close-sandbox`.
