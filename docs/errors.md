# Error codes

Every answer that is not `ok` has a fixed code, a plain cause and what to do next.

| Code | Meaning | What to do |
|---|---|---|
| `WRONG_USE` | The command or its options are not as expected | Use the form that `cause` shows |
| `NO_ROUTE` | No route has this name and path | Look at `routes`, or make one with `expose` |
| `OUTSIDE_BOUNDARY` | The owner has not allowed this name on this port | The owner runs `sudo nekyia allow NAME` |
| `SERVICE_UNREACHABLE` | The service does not exist, does not take connections, or gave an answer that is not HTTP | Check that the service runs, and that its address and port in the route are right |
| `BAD_REQUEST` | The visitor sent a request that is broken or can be read in two ways | Nothing. If a good program sends it, use `report` |
| `ROUTE_REFUSED` | A route cannot be used. The cause is in the log | Repair the route |
| `ROUTE_FILE_DAMAGED` | A route file cannot be used. Its last working version stays in use | Repair the file at the place that the log names |
| `BOUNDARY_DAMAGED` | The file with the boundary cannot be used. The last boundary since the start stays in use | The owner repairs `gateway.yaml` in the data folder |
| `STORE_FAILED` | Something could not be written to the disk | Check that the disk is not full |
| `DATA_UNREADABLE` | The data folder cannot be read or changed | The owner checks the folder and its rights |
| `TRAFFIC_STOPPED` | The network gave an error that Nekyia cannot handle, so it stopped | The system starts it again. If it repeats, use `report` |
| `CERTIFICATE_INVALID` | A certificate is damaged, expired, or does not fit its key or its names. The one before it stays in use | Repair the certificate in the folder, or check the program that makes it |
| `HTTPS_NOT_SAFE` | This server has a public address. Blood's encryption is not audited, so Nekyia opens no HTTPS there | Use Nekyia on a server at home, or let the service do its own encryption |
