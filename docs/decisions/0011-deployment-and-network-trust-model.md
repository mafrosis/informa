# 11. Deployment and network trust model

Date: 2026-12-22

## Status

Accepted

## Context

The checked-in deployment runs scheduler and API together and delegates public TLS to an external
reverse proxy. Its security boundary is network reachability rather than application identity, and
its mounts do not all have the same read/write or persistence behaviour.

This retrospective record uses `docker-compose.yml`, `Dockerfile`, `informa.main.start`,
`Informa.__init__`, the admin router, generated plugin and CLI routes, and `_get_app_config_path`.
History shows Caddy deployment in `cd9433b` and bridge/Tailscale binding in `aa7adc8`; no separate
threat model or contemporary rationale for unauthenticated routes is recorded.

## Decision

- Compose defines one Informa service, running `start --host 0.0.0.0 --port 3000` with scheduler and
  API in that container. It joins the default network and an external `caddy` network and publishes
  no host `ports` entry.
- Caddy is not a service in this compose file. Labels configure an external instance for
  `informa.mafro.net`, gzip/zstd encoding, reverse proxying to port 3000, and binding to
  `172.16.2.2` and `tailscale/trevor-caddy`.
- TLS uses the configured internal ACME directory `https://ca.mafro.net:4433/acme/acme/directory`
  and CA root `/root/step_ca.crt` on the Caddy side. The container also mounts the Step CA for its
  own outbound TLS verification.
- The named `informa-data` volume is read/write at `/state`. `./config`, `./templates`,
  `./statements`, the Google OAuth JSON file, and the music directory are mounted read-only.
- The SSH private-key mount at `/jorg.pky` and CA certificate mount at `/step_ca.crt` have no `:ro`
  suffix and are therefore read/write bind mounts.
- Compose sets `STATE_DIR=/state`, `CONFIG_DIR=/config`, and `TEMPLATE_DIR=/templates`, but no
  `XDG_CONFIG_HOME` or mount for the app disabled-list file. That file's default `~/.config/informa`
  location is not on the named state volume.
- Uvicorn listens on all container interfaces and is configured with `proxy_headers=True` and
  `forwarded_allow_ips='*'`.
- No FastAPI authentication dependency or middleware protects the root and health endpoints,
  generated OpenAPI/documentation routes, enabled plugin routes, admin list/enable/disable routes,
  or generated CLI POST routes. Caddy supplies TLS and binding restrictions, not user
  authentication. Network reachability is the access-control boundary for whichever routes are
  currently registered.

### Reconstructed alternatives

Separate scheduler and API containers, application or proxy authentication, direct host-port
publication, and a dedicated persistent XDG volume would create different trust and failure
boundaries. None describes the checked-in deployment. These alternatives are retrospective; no
reason for the current single-container, unauthenticated model is recorded.

## Consequences

- Any client that can reach the HTTP surface can invoke the same admin and CLI capabilities as the
  intended operator; disabled-route lifecycle limitations do not provide authentication.
- Caddy's bind rules reduce the declared external exposure, while containers with direct network
  access to port 3000 bypass that reverse-proxy path.
- Trusting forwarded headers from every address assumes the network prevents untrusted direct
  clients from supplying them.
- The named state volume preserves plugin state, but not necessarily the persisted disabled list
  across container replacement.
- Most data and credential mounts are read-only; the SSH key and CA certificate are exceptions and
  can be written through the container mount.
- No test suite verifies compose topology, mount modes, Caddy labels, or the unauthenticated network
  boundary. These claims come from the named deployment and application configuration.
