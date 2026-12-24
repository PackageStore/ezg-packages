#!/usr/bin/env python3
"""Create or update variable collections, modes and tokens in a .figcraft file from a token spec.

  tokens.py --spec tokens.json --file F [--dry-run]     apply headless and save (idempotent by name)
  tokens.py --spec tokens.json --emit-batch            print the steps for the MCP `batch` tool (new file only)

Spec:
{"collections": [
  {"name": "Primitives", "modes": ["Value"], "tokens": [
     {"name": "blue/500", "type": "COLOR", "values": {"Value": "#3B82F6"}, "scopes": []}]},
  {"name": "Color", "modes": ["Light", "Dark"], "tokens": [
     {"name": "color/bg/primary", "type": "COLOR",
      "values": {"Light": {"alias": "blue/500"}, "Dark": "#111827"},
      "scopes": ["FRAME_FILL", "SHAPE_FILL"], "codeSyntax": {"WEB": "var(--color-bg-primary)"},
      "description": "Page background"}]}]}

Types: COLOR, FLOAT, STRING, BOOLEAN (FigCraft has no TIMING or EASING variables). `scopes` omitted = []
(hidden, for primitives). An alias names a variable created earlier in the spec or already in the file.
An existing collection or variable (same name) is updated, never duplicated; a missing mode is added.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402

TYPES = {"COLOR": "color", "FLOAT": "number", "STRING": "string", "BOOLEAN": "boolean"}


def value(v, refs):
    if isinstance(v, dict) and "alias" in v:
        return {"alias": refs.get(v["alias"], v["alias"])}
    return v


def build_steps(spec, existing):
    cols = {c["name"]: c for c in existing.get("collections", [])}
    vars_ = {(v["collection"], v["name"]): v for v in existing.get("variables", [])}
    steps, refs, made = [], {}, []
    for ci, col in enumerate(spec["collections"]):
        if col["name"] in cols:
            cref = cols[col["name"]]["id"]
            have = {m["name"] for m in cols[col["name"]]["modes"]}
            for m in col["modes"]:
                if m not in have:
                    steps.append({"command": "variable.addMode", "params": {"collection": cref, "name": m}})
        else:
            cref = {"$ref": "c%d" % ci}
            steps.append({"command": "variable.createCollection", "as": "c%d" % ci,
                          "params": {"name": col["name"], "modes": col["modes"]}})
            made.append(("collection", col["name"]))
        for ti, t in enumerate(col["tokens"]):
            typ = TYPES.get(t["type"].upper())
            if not typ:
                raise SystemExit("tokens: %s: type %s does not exist in FigCraft (color, number, string, boolean only)"
                                 % (t["name"], t["type"]))
            old = vars_.get((cref, t["name"])) if isinstance(cref, str) else None
            if old:
                vref = old["id"]
                for mode, v in t["values"].items():
                    steps.append({"command": "variable.set", "params": {"variable": vref, "mode": mode, "value": value(v, refs)}})
            else:
                vref = {"$ref": "v%d_%d" % (ci, ti)}
                steps.append({"command": "variable.create", "as": "v%d_%d" % (ci, ti), "params": {
                    "collection": cref, "name": t["name"], "type": typ,
                    "values": {m: value(v, refs) for m, v in t["values"].items()}}})
                made.append(("variable", t["name"]))
            upd = {"variable": vref, "scopes": t.get("scopes", [])}
            if t.get("codeSyntax"):
                upd["codeSyntax"] = t["codeSyntax"]
            if t.get("description"):
                upd["description"] = t["description"]
            steps.append({"command": "variable.update", "params": upd})
            refs[t["name"]] = vref
    return steps, made


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--spec", required=True)
    a.add_argument("--file")
    a.add_argument("--dry-run", action="store_true")
    a.add_argument("--emit-batch", action="store_true")
    args = a.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    if args.emit_batch:
        print(json.dumps(build_steps(spec, {})[0], indent=1))
        return
    if not args.file:
        raise SystemExit("tokens: --file or --emit-batch is required")
    existing = fc.run([{"command": "variable.list", "params": {}}], args.file)[0] if Path(args.file).exists() else {}
    steps, made = build_steps(spec, existing)
    if args.dry_run:
        fc.dump({"steps": len(steps), "new": made})
        return
    fc.run(steps, args.file, save=True)
    after = fc.run([{"command": "variable.list", "params": {}}], args.file)[0]
    names = {t["name"] for c in spec["collections"] for t in c["tokens"]}
    fc.dump({"new": made, "collections": {c["name"]: c["id"] for c in after["collections"]},
             "variables": {v["name"]: v["id"] for v in after["variables"] if v["name"] in names}})


if __name__ == "__main__":
    main()
