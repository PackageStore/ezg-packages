export const DIRECTORS = [
  {
    title: "Mesh",
    director: "three-d-artist",
    brief: "mesh-craft",
    ledger: ".claude/mesh-ledger.md",
    paths: [/^assets\/models\//, /^tools\/blender\//, /^src\/mesh\//],
    commands: [/\bbake:meshes\b/, /\bblender\s+(-b|--background)\b/],
    tools: [],
  },
  {
    title: "Animation",
    director: "animator",
    brief: "animation",
    ledger: ".claude/anim-ledger.md",
    paths: [/^assets\/anims\//, /^src\/anim\//],
    commands: [/\bbuild:clips\b/],
    tools: [],
  },
];
