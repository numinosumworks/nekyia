# Step 2: routes and boundary, without a network

**Goal:** read Gateway API files, and decide for every request where it goes or why it is refused.

## Decisions

- **One reader** for files and the cluster. JSON is also valid YAML, so both go through Blood's `yaml` package.
- **One table.** All routes become one sorted list of entries. The first entry that fits a request wins. The order is the one of the Gateway API: exact name, longer name, exact path, longer path, method, number of headers, number of query parameters, older route, name.
- **One boundary function,** `allowed_names` in `src/boundary.blood`. Building the table is the only code that calls it, for routes from files, tools and the cluster. A name outside the boundary never becomes an entry.
- **The boundary is always the owner's file,** also with a cluster. A `Gateway` in the cluster can only narrow it, because an agent with rights in the cluster could otherwise widen it. A `Gateway` in a route file is refused.
- **What Nekyia does not support is refused,** not ignored: unknown filters, regular expressions, other kinds of services. A route that would do something else than it says is worse than no route.
- **Paths are compared in one form:** `%61` counts as `a`, and `//` as `/`. A path with `.` or `..` as a part is refused, also when written as `%2e` or behind `%2f` or `\`, because the service could read another path than Nekyia.
- **A damaged file changes nothing.** The reader names the file, the object and the field.

## Checked facts

- Gateway API 1.7.1 is the newest stable release. `HTTPRoute`, `TLSRoute`, `Gateway` and `ReferenceGrant` are served as `v1`.
- The core of `HTTPRoute` needs: names, path (exact and prefix), headers, weights, `ReferenceGrant`, changing request headers, and redirects with a name and status.

## Tasks

1. Names: valid names, wildcards, the overlap of two names, the boundary
2. The reader for `Gateway`, `HTTPRoute`, `TLSRoute`, `Service`, `EndpointSlice`, `ReferenceGrant`, `Namespace`
3. The table, with the reason for each route that is not served
4. The decision for a request, and for the name of an encrypted connection

## End check

`blood test` passes. Tests cover the order of routes, a route outside the boundary from a file and from the cluster, hidden instructions in names and labels, and paths written in two ways.
