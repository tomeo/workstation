# Remote access over Tailscale

Tailscale is installed by the normal workstation setup on macOS and Windows.
Remote Login is deliberately not enabled automatically because it is a system
service and native macOS SSH listens on all network interfaces.

## macOS

From a checked-out workstation repository, run:

```bash
bash macos/scripts/configure-remote-access.sh
```

The script enables macOS Remote Login, verifies the state, and prints the
Mac's Tailscale IPv4 address when the Tailscale client is available. It is safe
to run again; an already-enabled Remote Login service is left unchanged.

From an iPhone SSH client, connect with the Mac account name and Tailscale
address:

```text
ssh <mac-username>@100.x.x.x
```

Use the same macOS account password or configured SSH key. Tailscale must be
connected on both devices, and the iPhone SSH client must be allowed to use
the Tailscale network.

## Herdr on iPhone

The workstation repository does not assume a Herdr mobile endpoint, port or
authentication method. If the iPhone Herdr app accepts a server address, use
the Mac's Tailscale address and the port documented by that app, for example
`http://100.x.x.x:<port>`. The Herdr service must listen on the Tailscale
interface or on all local interfaces; a service bound only to `127.0.0.1`
cannot be reached from the iPhone.

Do not put passwords, tokens or private endpoints in this public repository.
