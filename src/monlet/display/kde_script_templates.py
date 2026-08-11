"""kde_script_templates — the one-shot KWin JS bodies for D38's bug #2 fix.

Split out of kde_windows.py purely to keep that file under the project's
250-line cap. Holds only the build_*_script functions (pure: take params,
return a string) and the JS templates themselves. No I/O, no qdbus, no
runner, trivially unit-testable directly.

string.Template, not str.format, so the JS body's {} (object literals,
for loops) survive intact — only the $NAME placeholders are substituted.
Each $NAME is filled with json.dumps(...) so a quote inside an output
name or id can never terminate the JS string and inject code.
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
    "try {\n"
    "  const wins = workspace.windowList();\n"
    "  for (let i = 0; i < wins.length; i++) {\n"
    "    const w = wins[i];\n"
    "    try {\n"
    "      if (!w.moveableAcrossScreens) continue;\n"
    "      if (!w.normalWindow) continue;\n"
    "      const out = w.output;\n"
    "      if (!out || out.name !== OUTPUT) continue;\n"
    "      console.info(JSON.stringify({tag: TAG, internalId: w.internalId}));\n"
    "    } catch (e) {\n"
    "      console.info(JSON.stringify({tag: TAG, error: String(e)}));\n"
    "    }\n"
    "  }\n"
    "} catch (e) {\n"
    "  console.info(JSON.stringify({tag: TAG, error: 'outer:' + String(e)}));\n"
    "}\n"
)


_RESTORE_TEMPLATE = Template(
    "const OUTPUT = $OUTPUT;\n"
    "const IDS = $IDS;\n"
    "try {\n"
    "  const outputs = workspace.screenOrder || [];\n"
    "  let target = null;\n"
    "  for (let i = 0; i < outputs.length; i++) {\n"
    "    if (outputs[i] && outputs[i].name === OUTPUT) { target = outputs[i]; break; }\n"
    "  }\n"
    "  if (!target) { console.info('monlet-restore: no output named ' + OUTPUT); }\n"
    "  else {\n"
    "    const wins = workspace.windowList();\n"
    "    for (let i = 0; i < wins.length; i++) {\n"
    "      const w = wins[i];\n"
    "      try {\n"
    "        if (!w.moveableAcrossScreens) continue;\n"
    "        if (!w.normalWindow) continue;\n"
    "        if (IDS.indexOf(w.internalId) === -1) continue;\n"
    "        if (w.output && w.output.name === OUTPUT) continue;\n"
    "        workspace.sendClientToScreen(w, target);\n"
    "      } catch (e) {\n"
    "        console.info('monlet-restore: per-window error: ' + String(e));\n"
    "      }\n"
    "    }\n"
    "  }\n"
    "} catch (e) {\n"
    "  console.info('monlet-restore: outer error: ' + String(e));\n"
    "}\n"
)
