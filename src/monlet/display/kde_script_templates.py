"""kde_script_templates — the one-shot KWin JS bodies for D38's bug #2 fix.

Split out of kde_windows.py purely to keep that file under the project's
250-line cap. Holds only the build_*_script functions (pure: take params,
return a string) and the JS templates themselves. No I/O, no qdbus, no
runner, trivially unit-testable directly.

string.Template, not str.format, so the JS body's {} (object literals,
for loops) survive intact — only the $NAME placeholders are substituted.
Each $NAME is filled with json.dumps(...) so a quote inside an output
name or id can never terminate the JS string and inject code.

THE QUUID GOTCHA (found live 2026-08-11, the silent failure that
made bug #2's first fix attempt look like a no-op):
  `KWin::EffectWindow::internalId()` returns a `QUuid` (verified in
  libkwin.so.6 symbols). KWin's script engine exposes it as a QUuid
  wrapper, NOT a JS string. So:
    IDS.indexOf(w.internalId)    // QUuid vs JS-string compare → never -1+1
    JSON.stringify({id: w.internalId})  // Qt coerces to "{…}" → looks fine
  Capture therefore logged ids as strings (Qt's JSON.stringify coerces
  during serialization), but restore's `indexOf` never matched, because
  the live value was a QUuid object, not a string.
  Fix: coerce both sides to JS strings explicitly. `String(QUuid)`
  yields the canonical "{xxxxxxxx-…}" form that capture emitted, so
  all comparisons are by-construction string-vs-string.
  Tests assert on the script text containing `String(`, because
  FakeRunner replays canned strings and cannot catch a Qt type
  mismatch inside the KWin JS engine — that is a real gap in what
  the fake can prove, stated out loud so the next session doesn't
  repeat the mistake.
"""

from __future__ import annotations

import json
from string import Template


def build_capture_script(*, output_name: str, tag: str) -> str:
    """Return the JS body that logs each moveable app window's internalId.

    `output_name`: kscreen-doctor output name (e.g. "Virtual-monlet");
    only windows whose `output.name === output_name` are captured.
    `tag`: unique string tagged onto every log line so capture_placement
    can read exactly this script's output back from a busy journal.

    The filter `w.moveableAcrossScreens && w.normalWindow` keeps
    plasmashell panels/desktop out of the captured set (spike v2:
    both are false for those, true for real app windows).
    """
    return _CAPTURE_TEMPLATE.substitute(
        TAG=json.dumps(tag), OUTPUT=json.dumps(output_name)
    )


def build_restore_script(*, output_name: str, internal_ids: list[str]) -> str:
    """Return the JS that moves the listed windows back to the output."""
    return _RESTORE_TEMPLATE.substitute(
        OUTPUT=json.dumps(output_name),
        IDS=json.dumps(internal_ids),
    )


def parse_internal_ids(journal_stdout: str, tag: str) -> list[str]:
    """Pull our tagged JSON lines out of the journal chunk.

    Journal lines look like:
      ago 11 00:44:30 host kwin_wayland[1013]: {"tag":"...","internalId":"{abc}"}
      ago 11 00:44:30 host kwin_wayland[1013]: {"tag":"...","error":"..."}
    We find the first "{" in each line that mentions our tag; lines without
    `tag in line` are other scripts / kwin noise and skipped.
    """
    ids = []
    for line in journal_stdout.splitlines():
        if tag not in line:
            continue
        idx = line.find("{")
        if idx < 0:
            continue
        try:
            obj = json.loads(line[idx:])
        except json.JSONDecodeError:
            continue
        iid = obj.get("internalId")
        if isinstance(iid, str):
            ids.append(iid)
    return ids


_CAPTURE_TEMPLATE = Template(
    "const TAG = $TAG;\n"
    "const OUTPUT = $OUTPUT;\n"
    "let captured = 0;\n"
    "let skipped = 0;\n"
    "try {\n"
    "  const wins = workspace.windowList();\n"
    "  for (let i = 0; i < wins.length; i++) {\n"
    "    const w = wins[i];\n"
    "    try {\n"
    "      if (!w.moveableAcrossScreens) { skipped++; continue; }\n"
    "      if (!w.normalWindow) { skipped++; continue; }\n"
    "      const out = w.output;\n"
    "      if (!out || out.name !== OUTPUT) { skipped++; continue; }\n"
    "      // String() coerces QUuid to canonical '{uuid}' form. See the\n"
    "      // module docstring's QUUID GOTCHA section: without it, the\n"
    "      // restore script's indexOf can never match.\n"
    "      const iid = String(w.internalId);\n"
    "      captured++;\n"
    "      console.info(JSON.stringify({tag: TAG, internalId: iid}));\n"
    "    } catch (e) {\n"
    "      console.info(JSON.stringify({tag: TAG, error: String(e)}));\n"
    "    }\n"
    "  }\n"
    "  console.info(JSON.stringify({tag: TAG, summary: true, "
    "captured: captured, skipped: skipped}));\n"
    "} catch (e) {\n"
    "  console.info(JSON.stringify({tag: TAG, error: 'outer:' + String(e)}));\n"
    "}\n"
)


_RESTORE_TEMPLATE = Template(
    "const OUTPUT = $OUTPUT;\n"
    "const IDS = $IDS;\n"
    "let matched = 0;\n"
    "let moved = 0;\n"
    "let alreadyThere = 0;\n"
    "let errors = 0;\n"
    "try {\n"
    "  const outputs = workspace.screenOrder || [];\n"
    "  let target = null;\n"
    "  for (let i = 0; i < outputs.length; i++) {\n"
    "    if (outputs[i] && outputs[i].name === OUTPUT) { target = outputs[i]; break; }\n"
    "  }\n"
    "  if (!target) {\n"
    "    console.info('monlet-restore: no output named ' + OUTPUT);\n"
    "  } else {\n"
    "    const wins = workspace.windowList();\n"
    "    for (let i = 0; i < wins.length; i++) {\n"
    "      const w = wins[i];\n"
    "      try {\n"
    "        if (!w.moveableAcrossScreens) continue;\n"
    "        if (!w.normalWindow) continue;\n"
    "        // String() on both sides: the QUUID GOTCHA (module docstring).\n"
    "        // Before this, indexOf(w.internalId) compared QUuid-vs-string\n"
    "        // and silently matched nothing — capture's JSON.stringify hid\n"
    "        // the type gap by coercing during serialization.\n"
    "        if (IDS.indexOf(String(w.internalId)) === -1) continue;\n"
    "        matched++;\n"
    "        if (w.output && w.output.name === OUTPUT) { alreadyThere++; continue; }\n"
    "        workspace.sendClientToScreen(w, target);\n"
    "        moved++;\n"
    "      } catch (e) {\n"
    "        errors++;\n"
    "        console.info('monlet-restore: per-window error: ' + String(e));\n"
    "      }\n"
    "    }\n"
    "    console.info('monlet-restore: summary matched=' + matched + "
    "' moved=' + moved + ' already=' + alreadyThere + ' errors=' + errors);\n"
    "  }\n"
    "} catch (e) {\n"
    "  console.info('monlet-restore: outer error: ' + String(e));\n"
    "}\n"
)
