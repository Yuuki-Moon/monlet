"""ipc — the wire protocol the daemon and CLI speak over a Unix socket.

WHY THIS EXISTS:
cli.py is a thin client (its own docstring says so): it must never do real
work itself. Everything it wants done -- start, stop, report status -- has
to be asked of monletd, the daemon, over paths.socket_file(). This module is
the one place that protocol is defined, so daemon.py and cli.py can't drift
apart on what a message looks like.

THE PROTOCOL, DELIBERATELY THE SIMPLEST THING THAT WORKS:
One JSON object per message, newline-terminated, one command per connection.
Not framed, not versioned, no keep-alive -- there is exactly one daemon and
one CLI process talking at a time, so none of that complexity earns its
keep yet (BRIEF §5.11 rule 1: don't abstract until there's a second case).

A command looks like {"cmd": "status"}. A reply looks like
{"ok": true, "data": {...}} or {"ok": false, "error": "..."}. ipc.py does
not interpret "ok" itself -- that is cli.py's job on the sending side and
daemon.py's job on the receiving side. This module only moves bytes.
"""

from __future__ import annotations

import asyncio
import json
import socket
from pathlib import Path

# How long send_command() waits for a connection and a reply before giving
# up. The daemon is on the same machine and answers instantly in practice --
# this is a safety ceiling against a wedged daemon, not a normal-case delay.
DEFAULT_TIMEOUT = 5.0


class IPCError(Exception):
    """Raised for anything that stops a command reaching the daemon and
    a reply coming back -- no socket file, nothing listening, a stale
    socket, a timeout, or a reply that isn't valid JSON.

    One type, not several: cli.py reacts to all of these the same way --
    print a clear message and exit non-zero -- so there is no value in
    forcing it to distinguish "socket missing" from "daemon didn't answer
    in time".
    """


async def read_command(reader: asyncio.StreamReader) -> dict:
    """Read one newline-terminated JSON command. Raises IPCError if it
    isn't valid JSON -- used by daemon.py's connection handler."""
    line = await reader.readline()
    try:
        return json.loads(line)
    except json.JSONDecodeError as exc:
        raise IPCError(f"could not parse command: {exc}") from exc


async def write_reply(writer: asyncio.StreamWriter, reply: dict) -> None:
    """Write one newline-terminated JSON reply and flush it."""
    writer.write(json.dumps(reply).encode() + b"\n")
    await writer.drain()


def send_command(
    socket_path: Path, command: dict, *, timeout: float = DEFAULT_TIMEOUT
) -> dict:
    """Send `command` to the daemon at socket_path and return its reply.

    Synchronous on purpose: cli.py is plain argparse-and-dispatch with no
    asyncio of its own (same reasoning as first_light_cli.cmd_first_light()
    being the one place asyncio.run() is called). A short-lived event loop
    is created here and torn down before returning.

    Raises IPCError for every failure mode -- missing socket file, nothing
    listening (including the classic stale-socket-file case, where the file
    exists but no process has it bound), a timeout, or an unparseable
    reply. cli.py needs exactly one exception type to catch.
    """
    if not socket_path.exists():
        raise IPCError(f"{socket_path} does not exist -- is the daemon running?")

    async def scenario() -> dict:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_unix_connection(path=str(socket_path)), timeout=timeout
            )
        except (ConnectionRefusedError, FileNotFoundError, OSError) as exc:
            # ConnectionRefusedError is the stale-socket-file case: the file
            # exists but nothing is bound to it any more.
            raise IPCError(f"could not reach the daemon: {exc}") from exc
        except TimeoutError as exc:
            raise IPCError("timed out connecting to the daemon") from exc

        try:
            writer.write(json.dumps(command).encode() + b"\n")
            await writer.drain()
            line = await asyncio.wait_for(reader.readline(), timeout=timeout)
        except TimeoutError as exc:
            raise IPCError("timed out waiting for the daemon's reply") from exc
        finally:
            writer.close()
            await writer.wait_closed()

        try:
            return json.loads(line)
        except json.JSONDecodeError as exc:
            raise IPCError(f"daemon sent an unparseable reply: {exc}") from exc

    try:
        return asyncio.run(scenario())
    except IPCError:
        raise
    except OSError as exc:
        raise IPCError(f"could not reach the daemon: {exc}") from exc


def bind_or_detect_stale(socket_path: Path) -> socket.socket:
    """Bind the Unix socket at socket_path -- the single-instance guard.

    binding IS the guard: if another daemon already holds this socket,
    bind() fails with "address in use" and we know to refuse to start.

    THE GOTCHA THIS HANDLES: a Unix socket is a real file on disk. If a
    previous daemon died without closing it cleanly (SIGKILL, a crash),
    the file is still there and bind() fails on it too -- even though
    nothing is listening any more. So a failed bind is not proof of a live
    daemon; it has to be checked by trying to CONNECT first. A successful
    connect means something real is listening (raise). A failed connect
    means the file is stale (delete it and bind for real).

    Returns a bound, listening socket.socket for asyncio to wrap. Raises
    IPCError if another daemon is genuinely already running.
    """
    socket_path.parent.mkdir(parents=True, exist_ok=True)

    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.bind(str(socket_path))
    except OSError as exc:
        sock.close()
        if _something_is_listening(socket_path):
            raise IPCError(
                f"monlet is already running (socket: {socket_path})"
            ) from exc
        # Stale file, nothing listening -- clear it and bind for real.
        socket_path.unlink()
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.bind(str(socket_path))

    sock.listen()
    return sock


def _something_is_listening(socket_path: Path) -> bool:
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        probe.connect(str(socket_path))
        return True
    except OSError:
        return False
    finally:
        probe.close()
