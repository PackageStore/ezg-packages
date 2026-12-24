#!/usr/bin/env python3
"""Check that created nodes exist and match expected type, name and child count (read-only).

  validate.py --file F --checks checks.json

checks.json: [{"nodeId": 12, "expectedType": "COMPONENT_SET", "expectedName": "Button", "expectedChildCount": 3}, ...]
Returns {passed: [ids], failed: [{nodeId, reason}]}. Run it right after a creation step, before the next phase.
For a component set's full checks use figcraft-components/scripts/validate.py; for variables,
figcraft-tokens/scripts/audit.py variables.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--checks", required=True)
    args = a.parse_args()
    checks = json.loads(Path(args.checks).read_text(encoding="utf-8"))
    got = fc.run([{"command": "node.get", "params": {"id": c["nodeId"], "fields": ["name", "type"]}} for c in checks], args.file)
    passed, failed = [], []
    for c, n in zip(checks, got):
        if n is None:
            failed.append({"nodeId": c["nodeId"], "reason": "Node not found. It may not have been created, or was deleted."})
            continue
        why = []
        if "expectedType" in c and n.get("type") != c["expectedType"]:
            why.append('type is "%s", expected "%s"' % (n.get("type"), c["expectedType"]))
        if "expectedName" in c and n.get("name") != c["expectedName"]:
            why.append('name is "%s", expected "%s"' % (n.get("name"), c["expectedName"]))
        if "expectedChildCount" in c:
            have = len(n.get("children") or [])
            if have != c["expectedChildCount"]:
                why.append("has %d children, expected %d" % (have, c["expectedChildCount"]))
        (failed.append({"nodeId": c["nodeId"], "reason": "; ".join(why)}) if why else passed.append(c["nodeId"]))
    fc.dump({"passed": passed, "failed": failed})


if __name__ == "__main__":
    main()
