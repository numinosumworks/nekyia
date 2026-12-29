# Architecture decision records

The important choices in this project, and why they were made. How and when to write one, with a template, is in the [shared ADR instructions](https://github.com/numinosumworks/.github/blob/main/adr/README.md). Decisions that apply to every project are there too.

| Number | Decision | Status |
|---|---|---|
| [0001](0001-handle-the-traffic-itself.md) | Handle the traffic itself | Accepted |
| [0002](0002-run-outside-the-cluster.md) | Run outside the cluster it serves | Accepted |
| [0003](0003-use-gateway-api-files.md) | Read Gateway API files, with or without a cluster | Accepted |
| [0004](0004-keep-encryption-at-home.md) | Use Blood's encryption only on the home network | Accepted |
| [0005](0005-undo-and-sudo.md) | Undo for agents, sudo for the owner | Accepted |
| [0006](0006-report-gateway-status.md) | Write the status of Gateways, and read no Secrets | Accepted |
| [0008](0008-reach-the-certificates-folder.md) | Let other programs reach only their own certificates folder | Accepted |
