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
| `CERTIFICATE_INVALID` | A certificate is damaged, expired, made for a certificate authority, or does not fit its key or its names. The one before it stays in use | Repair the certificate in the folder, or check the program that makes it |
| `HTTPS_NOT_SAFE` | This server has a public address. Blood's encryption is not audited, so Nekyia opens no HTTPS there | Use Nekyia on a server at home, or let the service do its own encryption |
| `CLUSTER_UNREACHABLE` | The cluster cannot be read, so its routes cannot be updated. The saved ones are still served | Check that the cluster runs. If it was installed again, the owner runs `sudo nekyia connect` |
| `TOO_MANY_CALLS` | One user has too many programs that ask Nekyia at the same time | Try again in a few seconds |
| `CLUSTER_NOT_SUITABLE` | Nekyia cannot use this cluster: there is no k3s on this server, its Gateway API is missing or too old, or the file given to `connect --config` cannot be used | Do what `next` says |
| `TRAEFIK_STILL_ON` | k3s did not turn Traefik off, so ports 80 and 443 are still in use | Look at the state of k3s with the command in `next`, and then run `sudo nekyia connect` again |
| `TRAEFIK_STILL_OFF` | k3s did not turn Traefik on again | Look at the state of k3s with the command in `next` |
| `INSTALL_FAILED` | Nekyia could not be installed, and what was begun was removed again | Look at `cause`, and at the log with the command in `next` |
| `NOT_INSTALLED` | Nekyia is not a service on this server | The owner installs it |
| `RELEASE_INVALID` | The file is not a release for this server, is older, or was changed | Download it again. Never install a file that this code refuses |
| `UPGRADE_FAILED` | The new version was not healthy, and the version before runs again | Use `report`, and stay on the version that works |
| `NO_VERSION_BEFORE` | There is no earlier version to go back to | Nothing. An upgrade keeps the version before it |
| `UNINSTALL_FAILED` | A part could not be removed | Repair what `cause` says, and run the command again |
| `CHANGE_CUT_OFF` | An upgrade, rollback or restore has not ended, for example because the power failed. `doctor` can also show this for a moment while one runs | If names or routes are missing, the owner runs the command that `doctor` shows. It names the folder with the good copy |
| `BACKUP_FAILED` | The backup could not be made or put back | Look at `cause`. After a failed `restore`, everything is as before |
| `APPROVAL_NEEDED` | Only the owner can do this | Give the owner the exact command in `next`. An agent never runs it itself |
| `CHANGES_PAUSED` | The emergency stop is on | The owner runs `sudo nekyia resume` |
| `CHANGE_LIMIT_REACHED` | There were too many changes in the last hour | Wait until the time in `until`, or the owner runs `sudo nekyia limit NUMBER` |
| `CHANGE_LIMIT_DAMAGED` | The file with the change limit cannot be read, so the usual limit counts | The owner runs `sudo nekyia limit NUMBER` |
| `CHANGES_NOT_SAFE` | The log of changes or the earlier routes cannot be read or written | Check the data folder and the free space |
| `PREVIEW_OUTDATED` | The change would do something else than the preview that was confirmed | Read the new preview, and confirm that one |
| `ROUTE_CONFLICT` | Another route already uses this name and path | Look at that route, and remove it or take another name |
| `ROUTE_NOT_FOUND` | No route has this name | Look at `routes` |
| `ROUTE_NOT_CLEAR` | More than one route has this name | Give the whole name of the route, such as `nekyia/photos-home-example` |
| `ROUTE_NOT_OWN` | Nekyia did not make this route, so it does not remove it | Remove it where it was made: in its file or in the cluster |
| `TARGET_NOT_POSSIBLE` | This address leads back to Nekyia, or is not the address of one service | Use the address of the service |
| `CHANGE_NOT_FOUND` | This change cannot be undone, because its number is unknown or too old | Look at `undo` without a number |
| `NAME_NOT_ALLOWED` | The owner's command needs a name that is allowed, and there is none like it | Look at `status` |
| `BOUNDARY_BY_HAND` | `gateway.yaml` has settings that the command would lose | The owner changes the file by hand |
| `FAULT_NOT_FOUND` | No fault has this number. Nekyia keeps the last 200 since it started | Use `explain` with the name |
| `REPAIR_STOPPED` | The same file was damaged again after two repairs in an hour | Find out what damages it, then use `doctor --repair` |
| `PORT_IN_USE` | Another program uses a port that Nekyia needs | Stop that program, or give it another port |
| `CANNOT_LISTEN` | The system does not let Nekyia open a port or its socket | The owner checks that Nekyia runs as its system service |
| `CERTIFICATE_EXPIRES_SOON` | A certificate expires in less than two weeks | The owner checks the program that renews it |
| `DNS_MISSING` | A served name has no address on this network | Add a record for the name in the router or DNS server |
| `DNS_ELSEWHERE` | A served name points to another server | Change the record, unless something between them passes requests on |
| `SERVER_NOT_RUNNING` | Nothing answers on the socket | The owner starts Nekyia |
| `NOT_ALLOWED` | This user may not open the socket | The owner adds the user to the group `nekyia` |
| `STORE_IN_USE` | Another Nekyia uses the same data folder | The owner stops the other one |
| `REPORT_NOT_SAVED` | The report cannot be written into the current folder | Run `report` in a folder where this user can write |
| `UNKNOWN_COMMAND` | This command or tool does not exist | Look at `cause` for the ones that do |
