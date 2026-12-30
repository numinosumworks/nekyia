<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/nekyia-disc.svg" alt="Nekyia mandala: a walled square with one open gate" width="160">
</p>

# Nekyia

A small gateway for homelabs, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: being built.** The first version is written and being tested. There is no release yet. [The progress file](docs/plans/progress.md) says what was tested, and with which result.

## What it does

Nekyia decides what may enter your home network and which service it goes to. It follows the [Kubernetes Gateway API](https://gateway-api.sigs.k8s.io/), an open standard, so you can switch to or from it.

You decide which names and ports may be open. An agent adds the routes inside that boundary, and each change can be undone. Nekyia itself enforces this, whichever tool the agent uses.

It works without Kubernetes, with routes from files, and with [k3s](https://k3s.io) 1.37 or newer. It runs on Debian 12 and 13 and Ubuntu 24.04 and 26.04, on x86-64 and arm64.

## Installing it

There is no release yet, so this does not work today. After the first release, on a server with systemd:

```sh
curl -fsSLO https://github.com/numinosumworks/nekyia/releases/latest/download/install.sh
sudo sh install.sh
sudo nekyia allow '*.home.example'
```

`install.sh` checks the signature before it runs anything, and `allow` shows first what it opens. Your agent then works as a user in the group `nekyia`, without `sudo`. [Tools](docs/tools.md) has the commands to upgrade, go back, back up and uninstall.

## Who it is for

One person with a home server or a few machines, and an AI agent that looks after them.

## Limits

- **For homelabs only.** It is not meant for production or for large companies.
- **Not directly on the public internet.** Blood's encryption is not audited, so Nekyia must not face the internet with it (rule BL4).
- **Blood is in early pre-alpha** and changes often.

## Documents

| Document | What it holds |
|---|---|
| [Design](docs/design.md) | What Nekyia does, how it works and when it is done |
| [Roadmap](docs/roadmap.md) | What Nekyia can do, what comes next and what stays out |
| [Tools](docs/tools.md) | Every command, for agents and for the owner |
| [Error codes](docs/errors.md) | What each one means and what to do |
| [Benchmark](docs/benchmark.md) | Size, memory and speed next to five other gateways |
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

In the Odyssey, Odysseus offers blood so that the dead can speak, and he decides who may come near. That rite is called a nekyia. Carl Jung used the word for the descent into the unconscious.

Nekyia is one of the [Numinosum Works](https://numinosum.works) projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Sigillum](https://github.com/numinosumworks/sigillum), [Rosarium](https://github.com/numinosumworks/rosarium), [Vas](https://github.com/numinosumworks/vas), [Circulatio](https://github.com/numinosumworks/circulatio) and [Draconis](https://github.com/numinosumworks/draconis). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
