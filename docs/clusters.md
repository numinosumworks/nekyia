# Clusters

Nekyia reads routes from a Kubernetes cluster with the Gateway API. It only reads them and writes their status.

## k3s on this server

`sudo nekyia connect` finds k3s by itself, makes the account and turns Traefik off. It shows first what will happen.

## Another cluster, such as Rubedo

1. **Make the account.** It is in [cluster-account.yaml](cluster-account.yaml): `kubectl apply --server-side --field-manager=nekyia -f cluster-account.yaml`
2. **Write a kubectl configuration** that only the owner can read, with the address of the cluster, the certificate of its authority and the token of that account:

   ```yaml
   apiVersion: v1
   kind: Config
   current-context: home
   contexts: [{name: home, context: {cluster: home, user: nekyia}}]
   clusters: [{name: home, cluster: {server: "https://192.168.1.9:6443", certificate-authority: /root/cluster-ca.crt}}]
   users: [{name: nekyia, user: {token: TOKEN}}]
   ```

3. **Connect:** `sudo nekyia connect --config FILE`, and then again with the `--confirm` value it shows. Afterwards the file can be deleted, because Nekyia keeps a copy that only its service can read.

- **Use the token of this account, never the one of an administrator.** Nekyia keeps the token and cannot check what it allows.
- **A token is needed.** Nekyia does not sign in with a client certificate or a password, and it refuses a configuration without the certificate of an authority.
- **This server must reach the pods,** as the nodes of the cluster do.
- **With `--config`, Nekyia changes nothing else:** it makes no account, does not touch Traefik, and `uninstall` leaves the account in the cluster.
- **The status of a `Gateway` has an address** only when the configuration names an address of this server that is not `127.0.0.1`.
