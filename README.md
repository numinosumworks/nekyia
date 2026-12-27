<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/nekyia-disc.svg" alt="Nekyia mandala: a walled square with one open gate" width="160">
</p>

# Nekyia

A small gateway for homelabs, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: planned.** There is no design and no code yet. [Tinctura](https://github.com/numinosumworks/tinctura) is built first.

## What it will do

Nekyia decides what may enter your home network and which service it goes to. It follows the [Kubernetes Gateway API](https://gateway-api.sigs.k8s.io/), an open standard, so you can switch to or from it.

An agent does the work. Nekyia itself enforces what that agent may do, and risky steps need the owner's approval.

## Who it is for

One person with a home server or a few machines, and an AI agent that looks after them.

## Limits

- **For homelabs only.** It is not meant for production or for large companies.
- **Not directly on the public internet.** Blood's encryption is not audited, so Nekyia must not face the internet with it (rule BL4).
- **Blood is in early pre-alpha** and changes often.

## Open questions

The design has to answer these first:

- Which parts of the Gateway API the first version supports
- How it handles encrypted traffic without exposing Blood's own encryption to the internet
- Whether it can also run without Kubernetes

## Documents

| Document | What it holds |
|---|---|
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

In the Odyssey, Odysseus offers blood so that the dead can speak, and he decides who may come near. That rite is called a nekyia. Carl Jung used the word for the descent into the unconscious.

Nekyia is one of three Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura) and [Rubedo](https://github.com/numinosumworks/rubedo). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
