"""daemon — monletd's actual event loop: what runs once `on` has detached.

WHAT M5 DOES AND DOES NOT DO (say this out loud, docs/ROADMAP.md M5):
`on` still creates the virtual monitor EAGERLY, immediately on start, the
same way `first-light` (M4.5) does today -- create-on-connect (waiting for a
client, sizing to its aspect ratio) is M6's job, once a real client exists
to wait for. This module's serve() is barely more than first_light.run()
wrapped in a socket server instead of a SIGINT handler: real client
awareness and the connect/reconnect timeouts still need to be built.
`forget` now clears a real device token (auth.py), but nothing yet checks
that token on an incoming connection -- that wiring lives in capture/web.py,
still a TODO there. Treat this as a scaffold that gets substantially
rewritten in M6, not a finished daemon.

THE SHAPE:
serve() runs first_light.run() as a background asyncio task (reusing that
exact function -- same create-then-teardown ordering, same D7 warning, same
snapshot-before-mutate guarantee, nothing duplicated) and, in parallel,
accepts one IPC connection at a time on the already-bound socket. Each
connection is one command, one reply, then closed -- see ipc.py.

`status` reads whatever first_light.run() has recorded so far (not ready
yet / ready with a URL / failed with an error) without touching the display.
`off` sets the same stop_event first_light.run() is already waiting on, then
waits for it to actually finish tearing down before replying -- so a CLI
`monlet off` that gets a reply back is a promise the screen is really gone,
not just that a message was sent.
"""

from __future__ import annotations

import asyncio
import socket as socket_module

from . import auth, first_light, ipc, paths


class _State:
    """What `status` reports. Written only by the first_light.run() task and
    the connection handler below -- never touched by anything display-facing
    directly, so status can never itself mutate anything.
    """

    def __init__(self) -> None:
        self.ready = False
        self.url: str | None = None
        self.pin: str | None = None
        self.error: str | None = None

    def serving_stopped(self) -> None:
        """Serving has ended -- stop advertising a URL that no longer works.

        `ready` used to be set once and never cleared. Measured 2026-08-10:
        a daemon whose connect_timeout had fired 4 hours earlier still
        answered `status` with "monlet is running" and printed a QR code,
        while nothing was listening on the web port at all. Scanning that
        QR gives a browser error with no explanation.

        The URL and PIN go too: a stale URL is exactly as misleading as a
        stale flag. `error` is deliberately left alone -- whoever stopped
        us may have set it, and it is the only thing left to explain why.
        """
        self.ready = False
        self.url = None
        self.pin = None


async def serve(
    *,
    sock: socket_module.socket,
    backend,
    runner,
    bridge_module,
    width: int,
    height: int,
    web_port: int,
    bridge_port: int,
    vnc_port: int,
    CHANGEME_password: str,
    remember_device: bool,
    connect_timeout: int = 300,
    quality: int | None = None,
) -> None:
    """Run until an `off` command arrives, then tear down and return.

    `sock` is already bound by ipc.bind_or_detect_stale() -- serve() itself
    never binds, so the single-instance guard stays in exactly one place.
    """
    state = _State()
    stop_event = asyncio.Event()

    def on_ready(url: str, pin: str) -> None:
        state.ready = True
        state.url = url
        state.pin = pin

    async def run_first_light() -> None:
        try:
            await first_light.run(
                backend=backend,
                runner=runner,
                bridge_module=bridge_module,
                width=width,
                height=height,
                web_port=web_port,
                bridge_port=bridge_port,
                vnc_port=vnc_port,
                CHANGEME_password=CHANGEME_password,
                stop_event=stop_event,
                remember_device=remember_device,
                connect_timeout=connect_timeout,
                on_ready=on_ready,
                quality=quality,
            )
        except first_light.FirstLightError as exc:
            state.error = str(exc)
            # Deliberately does NOT set stop_event: nothing was created (the
            # check runs before any snapshot or spawn, docs/BRIEF.md §5.3),
            # so there is nothing to tear down, but a client still needs a
            # chance to connect and read the error via `status`. The daemon
            # waits for an explicit `off` like any other case.
        except TimeoutError:
            state.error = f"No client connected within {connect_timeout}s."
            # Same reasoning as FirstLightError: nothing was created, so
            # stop_event is deliberately NOT set. The daemon stays up so
            # `status` can report why, and waits for an explicit `off`.
        finally:
            # Whatever happened -- clean return, timeout, or failure -- the
            # web server first_light.run() owned is gone by the time we get
            # here, so `status` must stop advertising it. `finally` rather
            # than one call per branch: a future branch that forgets would
            # silently resurrect the stale-QR bug.
            state.serving_stopped()

    first_light_task = asyncio.ensure_future(run_first_light())

    async def handle_connection(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            command = await ipc.read_command(reader)
        except ipc.IPCError as exc:
            await ipc.write_reply(writer, {"ok": False, "error": str(exc)})
        else:
            reply = await _dispatch(command, state, stop_event)
            await ipc.write_reply(writer, reply)
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_unix_server(handle_connection, sock=sock)
    try:
        await stop_event.wait()
    finally:
        server.close()
        await server.wait_closed()
        await first_light_task
        _remove_socket_file()


async def _dispatch(command: dict, state: _State, stop_event: asyncio.Event) -> dict:
    cmd = command.get("cmd")

    if cmd == "status":
        return {
            "ok": True,
            "data": {
                "ready": state.ready,
                "url": state.url,
                "pin": state.pin,
                "error": state.error,
            },
        }

    if cmd == "off":
        stop_event.set()
        return {"ok": True, "data": {"stopping": True}}

    if cmd == "forget":
        # Clears the remembered device's token (auth.py). Safe to call even
        # if nothing was ever paired -- clear_token() is a no-op then, so
        # this always succeeds instead of needing a "nothing to forget"
        # special case.
        auth.clear_token()
        return {"ok": True, "data": {"forgotten": True}}

    return {"ok": False, "error": f"unknown command: {cmd!r}"}


def _remove_socket_file() -> None:
    """Clean shutdown removes the socket file, so the NEXT `on` binds fresh
    instead of walking the stale-file recovery path in ipc.py for no reason.
    Missing is fine -- nothing to clean up.
    """
    paths.socket_file().unlink(missing_ok=True)
