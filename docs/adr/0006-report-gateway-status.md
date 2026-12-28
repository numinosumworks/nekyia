# 0006. Write the status of Gateways, and read no Secrets

- **Status:** Proposed
- **Date:** 2026-12-28

## Context

[The design](../design.md) says that Nekyia's account in the cluster can only read routes and services and report the status of routes. The Gateway API also wants a status on each `Gateway` and `GatewayClass`. Without it, other programs wait forever, and the official tests do not start. It also lets a `Gateway` name a `Secret` with a certificate and its key.

## Decision

The account may also write the status of `Gateway` and `GatewayClass`, and nothing else in them. It cannot read any `Secret`. A `Gateway` that names the Secret `web/photos` gets the certificate in the folder `web_photos` of Nekyia's certificates.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Write the status of Gateways, read no Secrets | Follows the Gateway API, and a stolen token opens nothing | Certificates must be copied to the folder |
| Only the status of routes | Exactly what the design says | A `Gateway` never becomes ready, and the official tests cannot run |
| Also read Secrets | Works like other gateways | A stolen token gives every password in the cluster |

## Consequences

- A stolen token can write a wrong status, but cannot change a route or read a password.
- The official tests that use certificates run only after `tools/conformance.sh` has copied the test certificates to the folder.
