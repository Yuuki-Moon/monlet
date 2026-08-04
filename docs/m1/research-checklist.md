# Pre-Flight Research Checklist

Run this **after** you've picked the app name, **before** you start the real
build session. Everything here is stuff the AI would otherwise have to
discover by trial and error across several sessions — doing it yourself up front
is faster, cheaper, and safer, because you're the one at the physical keyboard
if something goes wrong.

**How to use it:** work top to bottom. Paste each command, paste the output into
the results template at the bottom. When you're done, that filled-in template
becomes `RESEARCH.md` in the repo, and the AI starts with facts instead of
guesses.

**Time estimate:** Block 0, about 45 minutes. Blocks A and B, about 10 minutes.
Block C, about 20. Block D, about 20. Blocks E and F only if needed.

---

## ⚠️ Read before you start

**You can spin up a VM with KDE on other distros. That changes everything about
how to run these tests — read this part properly.**

### The two-lab strategy

Split the work by what each machine is good for:

| | **VM lab** | **Bare metal (your real machine)** |
|---|---|---|
| **Good for** | Anything destructive, anything unfamiliar, X11 testing, other distros, package names, recovery rehearsal, the "runs in a VM" requirement | Framerate, latency, video quality, the final Path A/B verdict |
| **Bad for** | Any performance number — a VM has no hardware video encoder and virtualized graphics, so its fps is meaningless for your real machine | Breaking things. It's your actual desktop. |

**The rule: break things in the VM, measure things on metal.**

**Recording results:** don't assume exactly one VM run and one bare-metal run.
`RESEARCH.md` uses a repeatable "Test Run" block — one per distro/VM
combination you actually test, each tagged with `Virtual Machine: true/false`.
If you spin up a second or third VM for cross-distro package-name checks, each
one gets its own block.

This is a genuine advantage most people building this wouldn't have. It means
you can run the risky parts (Block C, Block F) without any fear, learn exactly
what happens, and *then* repeat them on your real machine already knowing the
outcome.

It also lets you test X11 **without logging out of your own session** — just
pick the X11 session at the VM's login screen. Same for testing whether package
names differ on Fedora vs Arch: install a second VM instead of guessing.

### Recommended order

1. **Block 0** — existing tools. Bare metal (you want a real quality impression).
2. **Blocks A + B** — bare metal. Facts and your safety net.
3. **Set up the VM** — Block V below.
4. **Blocks C, D, F in the VM first.** Break things freely.
5. **Blocks C, D, F on bare metal**, now knowing what to expect.
6. **Block D.5 (framerate) counts only from bare metal.**
7. **Block E** only if the bare-metal framerate says Path B.

If setting up a VM feels like too much right now, skip Block V and run
everything on bare metal — Block B is still your safety net, and it works. The
VM is an accelerator, not a requirement.

---

## Safety notes

- **Block 0 is just installing and trying other people's software.** No risk.
- **Blocks A, B and V are completely safe.** They only read information or
  create a VM.
- **Blocks C onward can change your display configuration.** In the VM that
  doesn't matter. On bare metal, do them sitting at the machine, not over SSH,
  and not five minutes before you need the computer.
- **Do Block B before running Block C on bare metal. No exceptions.**
- If something goes wrong, jump to **§B.4 Emergency Reset**.
- **If a command errors out, that's still a result.** Write down the error.
  "This doesn't exist on my system" is useful information.

---

## Block V — Set up the VM lab

Do this once. It pays for itself immediately.

### V.1 Create it

Use whatever you're comfortable with — virt-manager/QEMU, VirtualBox, GNOME
Boxes. Give it 4 GB RAM and 2 CPUs minimum; KDE is heavy.

**Which distro:** pick one that isn't your daily driver, so you're testing
cross-distro behaviour at the same time. If you run Arch, install Fedora KDE. If
you run Fedora, install Kubuntu or a KDE spin of Debian.

*What to record:*
- VM software used: ______________
- Guest distro and version: ______________
- Plasma version in the guest: ______________

### V.2 Confirm it's usable

```bash
systemd-detect-virt          # should NOT say "none"
echo $XDG_SESSION_TYPE       # wayland or x11
lspci | grep -i vga          # will name QEMU / VMware / VirtualBox
vainfo 2>&1 | head -5        # expect this to fail — that's the point
```

*What to record:*
- `systemd-detect-virt` output: ______________
- Hardware video encoding available: **expected no** → actual: ______________

**A failing `vainfo` is a successful test.** It confirms the VM has no hardware
encoder, which is exactly the condition the software-encode fallback exists for.

### V.3 Snapshot it

**Before installing anything else, take a VM snapshot.** Every VM tool has this.
It means a broken display in the VM costs you fifteen seconds instead of a
reinstall, and you can break it as many times as you like.

*What to record:* snapshot taken: yes / no

### V.4 Package names on this distro

Repeat step A.5 inside the VM. This is how you get *real* package names for a
second distro rather than guessing.

*What to record:*
- `krfb-virtualmonitor` comes from package: ______________
- `kscreen-doctor` comes from package: ______________
- noVNC / websockify packages: ______________

### V.5 The X11 question, answered for free

In the VM, log out and pick a **Plasma (X11)** session at the login screen.
Repeat Block C.

*What to record:*
- Does `krfb-virtualmonitor` work on X11 at all: yes / no
- Error, if any: ______________

This is the X11 answer without you ever logging out of your own desktop. If it's
"no," that's a strong argument for dropping X11 support from v1.0 entirely — and
you'll have found it in ten minutes rather than three weeks.

### V.6 The VM requirement, answered directly

Once Blocks C and D pass in the VM, the "must run in a VM" requirement is
verified. Record the result plainly:

- Virtual monitor creation works in a VM: yes / no
- Browser can view it from another device: yes / no
- Anything that behaved differently from bare metal: ______________

---

## Block 0 — Try what already exists (do this FIRST, ~45 minutes)

**Do not skip this.** Two tools already occupy this space. You need to know
exactly how they fail before you build a third — either you'll discover one is
good enough and save yourself 30 sessions, or you'll learn precisely what your
version has to do differently.

### 0.1 Deskreen

Install it (AppImage, or .deb/.rpm from deskreen.com). Run it, scan the QR with
your tablet.

*What to record:*
- Does **mirroring** work well? What's the video quality like?
- Try to **extend** rather than mirror. Deskreen's documented requirement is a
  physical HDMI/DisplayPort dummy plug for extend mode. **Confirm that for
  yourself** — is there any software-only extend option in the current version?
- How's the latency and framerate compared to your 15/30 fps bar?

### 0.2 KDE Connect's Virtual Display

You may already have KDE Connect installed. Pair your phone/tablet, then look
for a "Virtual Display" or "Virtual Monitor" option in the device menu.

*What to record:*
- Does the option appear at all?
- Does it work, or error out?
- **What does it need on the tablet** — a browser, or a separate VNC app?
- If it works, how does the quality compare to your bar?

### 0.3 The honest verdict

Answer this in one sentence before proceeding:

> **"I'm building this because the existing tools do not satisfy my requirements."**

---

## Block A — Environment facts (safe, read-only)

### A.1 Desktop and session

```bash
echo "Session type: $XDG_SESSION_TYPE"
echo "Desktop: $XDG_CURRENT_DESKTOP"
plasmashell --version
kwin_wayland --version 2>/dev/null || kwin_x11 --version 2>/dev/null
```

*What matters:* whether you're on `wayland` or `x11` right now, and your Plasma
version. This decides which of the two code paths we build.

### A.2 Distro and package manager

```bash
cat /etc/os-release | head -3
which apt dnf pacman zypper 2>/dev/null
```

### A.2b Are you in a VM right now?

```bash
systemd-detect-virt
lspci | grep -i vga
```

*What matters:* `none` means bare metal. Anything else (kvm, qemu, oracle,
vmware) means you're in a guest, and so does a VGA line naming QEMU, VMware, or
VirtualBox. The app has to work in both, so it's worth knowing which one you're
testing on — results from a VM and from bare metal are not interchangeable.

**If you have a VM handy, run Blocks C and D inside it too, later.** Not now,
and not a blocker. The prediction is that creating the virtual monitor works
fine in a VM (it happens at the compositor level, not the GPU level) but that
hardware video encoding is unavailable. Confirming that is worth one evening
eventually — just not this one.

### A.3 GPU and driver

```bash
lspci -k | grep -A3 -i vga
glxinfo -B 2>/dev/null | grep -E "OpenGL renderer|OpenGL version"
```

*If `glxinfo` is missing:* it's in `mesa-utils` (Debian) / `glx-utils` (Fedora) /
`mesa-utils` (Arch). Not critical — skip it if you'd rather not install anything.

### A.4 What's already installed

```bash
for cmd in krfb-virtualmonitor kscreen-doctor websockify qrencode \
           gst-launch-1.0 xrandr x11vnc python3 pkexec systemctl ffmpeg; do
  printf "%-22s %s\n" "$cmd" "$(command -v $cmd || echo 'MISSING')"
done
python3 --version
```

*This is the dependency list.* Whatever says MISSING is what the bootstrapper
will need to install.

### A.5 Package names for the missing pieces

For each MISSING item above, find its package name **without installing
anything**:

```bash
# Arch
pacman -F krfb-virtualmonitor
# Fedora
dnf provides */krfb-virtualmonitor
# Debian/Ubuntu
apt-file search krfb-virtualmonitor    # needs apt-file installed
```

*What matters:* package names differ across distros, and the AI will
otherwise guess. `krfb-virtualmonitor` comes from the `krfb` package;
`kscreen-doctor` comes from `kscreen` — but confirm the exact names **on your
distro** rather than trusting that.

### A.6 Network

```bash
ip -4 addr show | grep -oP '(?<=inet\s)\d+(\.\d+){3}' | grep -v 127.0.0.1
sudo firewall-cmd --state 2>/dev/null || sudo ufw status 2>/dev/null || echo "no firewalld/ufw"
```

*What matters:* your LAN IP (the phone will connect to this), and whether a
firewall will silently block the port. This is the single most common reason
"it doesn't work" on the first try.

### A.7 Terminal emulator and systemd

```bash
for t in konsole alacritty kitty gnome-terminal xterm foot; do
  command -v $t >/dev/null && echo "found: $t"
done
systemctl --user is-system-running
```

*What matters:* the tray icon's "Configure" button has to launch a terminal —
we need to know which ones exist. And whether `systemd --user` works decides
whether the daemon can be a user service instead of a hand-rolled fork.

---

## Block B — Safety net (do this before touching anything)

### B.1 Snapshot your current display config

```bash
mkdir -p ~/display-backup
kscreen-doctor -o > ~/display-backup/before.txt
kscreen-doctor -o -j > ~/display-backup/before.json
cp -r ~/.local/share/kscreen ~/display-backup/kscreen-config-backup
cat ~/display-backup/before.txt
```

*What matters:* this is the "known good" state. Keep the terminal window open.

### B.2 Note your monitor names

From the output above, write down the name of each **real** monitor (something
like `DP-1`, `HDMI-A-1`, `eDP-1`) and which one is primary. You'll need these if
you have to fix things by hand.

### B.3 Test that you can SSH in

From your phone or another computer, **before** you break anything:

```bash
ssh yourusername@<your-lan-ip>
```

*Why:* if the display goes sideways, SSH is how you fix it. Confirming it works
now, while everything is fine, is much better than discovering it doesn't while
staring at a black screen. If you don't have an SSH server running, a local TTY
(Ctrl+Alt+F3) works too — try switching to one and back now so you know it works.

### B.4 Emergency reset — memorize this

If anything goes wrong at any point in Block C or later:

```bash
pkill -f krfb-virtualmonitor
pkill -f websockify
kscreen-doctor -o          # check what state you're in
```

If the display config is still wrong after that:

```bash
systemctl --user restart plasma-kwin_wayland.service   # Wayland
# or just log out and back in — this fixes almost everything
```

Nuclear option (restores the config files from your B.1 backup):

```bash
rm -rf ~/.local/share/kscreen
cp -r ~/display-backup/kscreen-config-backup ~/.local/share/kscreen
# then log out and back in
```

---

## Block C — The critical spike: does `krfb-virtualmonitor` actually work?

**This is the block that decides the whole architecture.** Take your time.

### C.1 Install it if missing

```bash
# use the package name you found in A.5
sudo pacman -S krfb kscreen      # Arch
sudo dnf install krfb kscreen    # Fedora
sudo apt install krfb            # Debian/Ubuntu
```

### C.2 Create a virtual monitor

```bash
krfb-virtualmonitor --resolution 1920x1080 --name testscreen --password CHANGEME --port 5905
```

Leave this running. Open a **second terminal** for everything below.

*What to record:* did it start, or did it error? Paste any output.

### C.3 Did an output appear?

```bash
kscreen-doctor -o | grep -i -A5 -E "virtual|testscreen"
```

Also open **System Settings → Display & Monitor** and look for a new display.

*What to record:* what is the output actually called? (It may not be
`testscreen`.) Does it show up in System Settings?

### C.4 Can you control it?

Using the real output name from C.3 in place of `testscreen`:

```bash
kscreen-doctor output.testscreen.mode.1920x1080@60
kscreen-doctor output.testscreen.position.1920,0
kscreen-doctor -o | grep -i -A5 testscreen
```

*What to record:* did the resize work? Did the position change? Any errors?

### C.5 Does it behave like a real monitor?

Drag a window onto it (it should be to the right of your main screen after
C.4). Move your mouse off the right edge of your primary display.

*What to record:* can you actually put windows there? Does the mouse travel onto
it? Does the panel/taskbar behave sanely?

**And the one that matters most: is the mouse cursor visible in the stream?**
Test this in Block D once the browser is connected. A user of a competing tool
had a working extended screen but couldn't see their cursor on it — for a
view-only second monitor that's close to unusable, so find out now whether the
capture path includes it.

### C.6 Does it clean up?

```bash
# in the first terminal, press Ctrl+C, then:
kscreen-doctor -o
```

*What to record:* **does the virtual output disappear on its own?** This is
important — it tells us how much cleanup work `off` and `--recover` have to do.
If it lingers, note exactly what's left behind.

### C.7 Does KDE remember where you put it?

This one decides how much position-management code we need.

1. With the virtual monitor running, open **System Settings → Display & Monitor**.
2. **Drag the virtual display somewhere unusual** — below your main screen, or
   to the left. Apply.
3. Confirm the mouse actually travels that way now.
4. Stop `krfb-virtualmonitor` (Ctrl+C), then start it again with the exact same
   `--name`.
5. Check where it landed.

*What to record:* **did KDE put it back where you dragged it, or did it reset?**
If KDE remembers, the app should set a position only on first creation and
otherwise leave it alone. If KDE forgets, the app has to store and reapply your
position itself.

Also record: could you configure it in System Settings like a normal monitor at
all — resolution dropdown, scale, orientation? Or is it a second-class citizen
with options greyed out?

### C.8 Try it on X11 (optional but useful)

Log out, pick "Plasma (X11)" at the login screen, log back in, and repeat
C.2–C.6.

*What to record:* does `krfb-virtualmonitor` work at all on X11? Most likely
answer is no or badly — in which case the X11 path would need the completely
different `xrandr` + `x11vnc` approach, and that's worth knowing before we
commit to supporting X11.

---

## Block D — Does it reach a browser, and is it fast enough?

### D.1 Start it up again

```bash
krfb-virtualmonitor --resolution 1920x1080 --name testscreen --password CHANGEME --port 5905
```

### D.2 Test with a normal VNC client first

Before involving browsers, confirm the stream itself works. Install `krdc` or
`tigervnc` and connect to `localhost:5905` (password `CHANGEME`).

*What to record:* do you see the virtual desktop? This isolates "is the stream
working" from "is the browser working."

### D.3 Bridge it to a browser

```bash
# install if needed: novnc + websockify (package names vary)
websockify --web=/usr/share/novnc 6080 localhost:5905
```

Then on your desktop browser: `http://localhost:6080/vnc.html`

*What to record:* does it connect? If `/usr/share/novnc` doesn't exist, find it
with `ls /usr/share | grep -i novnc` and note the real path.

### D.4 Test from the actual phone or tablet

On the phone, go to `http://<your-lan-ip>:6080/vnc.html`

*What to record:* does it connect at all? If not, it's almost certainly the
firewall (A.6). Note whether you had to open the port.

### D.5 ⭐ The framerate question — the one that decides everything

There's a known report that `krfb-virtualmonitor`'s VNC output may be locked to
a low framerate regardless of settings. **We need to know if that's true on your
machine.** You don't need a precise number — you need to answer three yes/no
questions.

With the phone connected, on the virtual screen:

**Test 1 — Text scrolling.** Open a text editor or code file on the virtual
screen and scroll fast.
> Is reading code comfortable, or does it lag/tear badly? → ______

**Test 2 — Window dragging.** Drag a window in circles on the virtual screen.
> Does it look continuous, or like a slideshow of a few frames per second? → ______

**Test 3 — Video.** Play a YouTube video on the virtual screen.
> Watchable, or a stuttery mess? → ______

**Optional, if you want a rough number:** open `https://www.testufo.com` on the
virtual screen. It shows a moving object with the browser's refresh rate. Count
roughly how many distinct positions you see per second on the *phone*. Under
about 10 means the low-framerate report is confirmed. Over 25 means we're fine.

**Rough latency check:** run a millisecond stopwatch on the virtual screen, hold
the phone next to the screen, take a photo of both. The difference is your
end-to-end latency. Under ~150 ms is fine for code; over ~400 ms will feel bad.

**Test 4 — cursor.** Move your mouse onto the virtual screen. *Can you see the
cursor on the tablet?* → ______

**Test 5 — background workspace.** Play a video on the virtual screen, then
switch your primary display to a different activity or workspace. *Does the
tablet keep updating, or does it drop to about one frame per second?* → ______

Test 5 catches a trap reported against a similar tool on Wayland: when the
shared content wasn't rendered on the visible workspace, updates collapsed to
roughly one frame per second. If that happens here, it's a compositor-level
problem worth knowing about before you build around it.

**Test 6 — reconnect.** Close the browser tab, wait ten seconds, reopen the URL.
*Does it come back, or is it stuck?* → ______

This is the top open complaint against the closest competitor, so it's worth
knowing whether the VNC path handles it for free.

### D.6 The verdict

**Your acceptance bar: 15 fps acceptable, 30 fps preferred, more is unnecessary.**

That makes this decision concrete instead of subjective:

| What you saw | Verdict |
|---|---|
| Roughly 30 fps or better | **Path A.** Done deciding, don't optimize further. |
| Roughly 15–30 fps | **Path A.** Meets the bar. Ship it. |
| Under ~15 fps | **Path B.** The extra complexity is now justified — do Block E. |

**Rough fps without special tools:** open a stopwatch or a smoothly moving
animation on the virtual screen. If motion looks continuous, you're comfortably
above 15. If you can count individual jumps, you're below it. That's precise
enough for a binary decision — don't spend an hour chasing an exact number.

Latency: under ~150 ms is fine, over ~400 ms feels broken.

### D.7 Clean up

```bash
# Ctrl+C both terminals, then:
pkill -f krfb-virtualmonitor
pkill -f websockify
kscreen-doctor -o          # confirm you're back to normal
```

---

## Block E — Only if Path B (skip this if Path A worked)

### E.1 Is the KDE screencast portal there?

```bash
busctl --user introspect org.freedesktop.portal.Desktop \
  /org/freedesktop/portal/desktop | grep -i screencast
rpm -q xdg-desktop-portal-kde 2>/dev/null || \
  pacman -Q xdg-desktop-portal-kde 2>/dev/null || \
  dpkg -l | grep xdg-desktop-portal-kde
```

### E.2 Can GStreamer see a PipeWire screen stream?

```bash
gst-inspect-1.0 pipewiresrc
gst-launch-1.0 pipewiresrc ! videoconvert ! autovideosink
```

*What to record:* does a permission dialog pop up? Does a window appear showing
your screen? Does the dialog appear **every single time** you run it, or does it
remember? (That last one matters a lot for a "zero-friction" tool.)

### E.3 Hardware encoding available?

```bash
gst-inspect-1.0 | grep -i -E "vaapi|vah264|x264"
vainfo 2>/dev/null | head -20
```

*What to record:* is VAAPI working on your AMD card? Software encoding will eat
CPU; hardware won't.

---

## Block F — Recovery rehearsal (do this last, it's the most valuable)

The whole point of `--recover` is that it works when things are broken. So
break something on purpose, now, while you're calm and prepared.

### F.1 Make a mess

```bash
krfb-virtualmonitor --resolution 1920x1080 --name testscreen --password CHANGEME --port 5905 &
sleep 5
kscreen-doctor output.testscreen.position.1920,0
```

### F.2 Simulate the failure

Kill the terminal it's running in (close the window, don't Ctrl+C).

### F.3 Recover from SSH

From your phone or another machine, SSH in and run the Block B.4 commands.

*What to record:* **did it work?** How long did it take? What was left over?
Anything you had to do by hand that the tool should automate?

This one answer shapes the entire `--recover` implementation, so be thorough
here.

---

## Results template

Use `RESEARCH.md` in the repo root as the results template — don't retype it
here. It has one repeatable **"Test Run" block per distro/VM you test**, each
tagged `Virtual Machine: true/false`, plus one-time sections for Block 0,
Block F, and surprises. Duplicate the Test Run block for every additional
distro or VM combination you run through Blocks A–D. Fill it in as you go,
then commit the finished `RESEARCH.md` and point the AI at it (never paste it).

> ### ⚠️ Scrub before committing
>
> This checklist and `pre-flight-research.sh` both collect
> **machine-identifying information**: your LAN IP, your hostname, and `$HOME`
> paths containing your username. It happened on the first run — a real IP,
> hostname and `/home/<user>` went into `RESEARCH.md` and had to be scrubbed by
> hand before the first commit (`docs/DECISIONS.md` D15).
>
> **Git history is permanent.** Use the conventions already in `RESEARCH.md`:
>
> | Real value | Commit this instead |
> |---|---|
> | LAN IP | `192.168.X.X` |
> | hostname | `<distro>-desktop` |
> | `/home/you` | `~` |
> | any password | `CHANGEME` |
>
> Keep distro, Plasma version, GPU model and package names — those are
> load-bearing technical facts with no privacy value.
