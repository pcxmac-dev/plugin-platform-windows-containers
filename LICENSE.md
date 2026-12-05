# Licence

What you may do with this repository's code, and what the parts of it that are not Liminal's ask of you.

## This repository's code

Everything in this repository that Liminal's authors wrote (its code, tests, test data and documents: all of it but
what the next section names) is under the BSD Zero Clause License (0BSD, SPDX `0BSD`). Its full text is in
[LICENSE](LICENSE). In short: you may use, copy, change and pass it on for any purpose, with or without a fee, with no
conditions at all, not even keeping a notice. It comes with no warranty of any kind.

The copyright holder may release future versions under a stricter licence. Every version already released stays under
0BSD for good: what you have under 0BSD, you keep under 0BSD. Contributions from outside are accepted only under 0BSD,
on terms that keep that freedom for the holder.

## Third-party parts in this repository

None.

## Dependencies (installed, not included)

What pip installs with this package. None of it is in this repository.

- **liminal-libs** (`>=1.116.5`, pcxmac-dev/liminal-libs): Liminal's own library, under 0BSD (decision D21). Its own
  dependencies and their licences are listed in its LICENSE.md.

For the tests only (the `dev` extra, never installed with the plugin): pytest (MIT). The CI workflow
(`.github/workflows/ci.yml`) runs on GitHub with GitHub's `actions/checkout` and `actions/setup-python` (both MIT):
build-time only, never shipped.

All of these are notice-only at most: whoever redistributes one of them keeps its licence and copyright notices with it.
None asks more than that.

## Software and services it drives

- **Windows' container platform**: the Containers and Windows Sandbox features, the Host Compute Service (`vmcompute`),
  the Host Network Service (`hns`) and Windows Sandbox's `wsb` command: parts of Microsoft Windows, under your Windows
  licence (proprietary). The plugin reads them through Windows PowerShell and can turn the Containers feature on when
  you confirm it.
- **The engines that run Windows containers**, whichever you installed: Docker Engine (Apache-2.0, the Moby project and
  Docker's CLI); Docker Desktop (the Docker Subscription Service Agreement, proprietary: free for personal use,
  education, non-commercial open source and businesses under 250 employees and $10 million a year, a paid subscription
  otherwise); Mirantis Container Runtime (commercial: its terms UNKNOWN, to check); containerd with nerdctl (both
  Apache-2.0). Reached through the `docker` or `nerdctl` command.
- **Windows container images** (Windows Server Core, Nano Server, from mcr.microsoft.com): pulled only by you, under
  Microsoft's container image terms (to confirm); such an image may only run on a properly licensed Windows host.

None of this is in this repository or shipped by Liminal. You install each program (or the plugin installs it on your
click, from its maker's own servers) and you accept its licence or terms yourself. Liminal runs it as a separate program
and talks to it over its command line, its API or its files, so its licence places no condition on Liminal's code.
Conditions would apply only to whoever passes that software itself on to others, for example in an installer or a disk
image.

Liminal's master licence summary: https://github.com/pcxmac-dev/liminal/blob/main/LICENSES.md
