// split_glb_zones.mjs
// What it does: splits one baked scene glb into zones and compresses each with meshopt.
//   Run after every bake and before the web build.
//   - Zone Z0 (node extras.zone == "Z0" or no zone) stays in scene_baked.glb, so the game first loads
//     only the zone near the player.
//   - Every other zone goes to scene_<Zk>.glb. Materials whose name also exists in Z0 lose their images
//     (the web code reuses the Z0 material and images); materials only that zone has keep their images.
//     zones.json is updated: split zone = { glb: 'scene_<Zk>.glb', inBase: false, colliders: null }.
//   - Compression: EXT_meshopt_compression with quantisation (position 16 bit, UV 14, normal 10,
//     generic 8, colour 8). This replaced a compression step inside Blender that failed silently
//     (exit code 0xC0000142) and left a glb of about 100 MB.
//   - The unsplit original is copied to <web>/.cache/scene_baked_full.glb (outside dist).
// Inputs:  node split_glb_zones.mjs [models_dir=public/models]   (dir holds scene_baked.glb + zones.json)
// Outputs: rewritten scene_baked.glb, scene_<Zk>.glb files, updated zones.json, printed sizes.
// Tool:    Node 18+; npm packages @gltf-transform/core, /extensions, /functions (v4) and meshoptimizer.
// Origin:  an artist-built tool, redacted.
// Note:    the file and key names (scene_baked.glb, zones.json, extras.zone) are this pipeline's
//          convention; change them to yours.
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { cloneDocument, meshopt, prune } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DIR = path.resolve(WEB, process.argv[2] || 'public/models');
const SRC = path.join(DIR, 'scene_baked.glb');
await MeshoptDecoder.ready; await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const zj = JSON.parse(fs.readFileSync(path.join(DIR, 'zones.json'), 'utf8'));
if ((zj.zones || []).some((z) => z.inBase === false)) { console.log('[split] already split - skipped'); process.exit(0); }

const t0 = Date.now();
const raw = fs.statSync(SRC).size;
fs.mkdirSync(path.join(WEB, '.cache'), { recursive: true });
fs.copyFileSync(SRC, path.join(WEB, '.cache', 'scene_baked_full.glb'));
const doc = await io.read(SRC);
const zoneOf = (n) => String(n.getExtras()?.zone || 'Z0');
const roots = doc.getRoot().listScenes().flatMap((s) => s.listChildren());
const ids = [...new Set(roots.map(zoneOf))].filter((z) => z !== 'Z0').sort();
const PRUNE = { keepAttributes: true, keepExtras: true, keepLeaves: false, keepSolidTextures: true };
const MOPT = { encoder: MeshoptEncoder, level: 'medium', quantizePosition: 16, quantizeTexcoord: 14, quantizeGeneric: 8, quantizeNormal: 10, quantizeColor: 8 };

async function keepOnly(d, want) {
  for (const s of d.getRoot().listScenes()) for (const n of s.listChildren()) if (want(zoneOf(n)) === false) n.dispose();
  await d.transform(prune(PRUNE));
}
// base zone
const base = cloneDocument(doc);
await keepOnly(base, (z) => z === 'Z0');
// materials REALLY used by base-zone meshes (prune can leave unused materials; trusting those once
// stripped the images of a floor in another zone and it rendered white)
const baseMats = new Set(base.getRoot().listMeshes().flatMap((me) => me.listPrimitives().map((p) => p.getMaterial()?.getName())).filter(Boolean));
const sizes = {};
for (const id of ids) {
  const d = cloneDocument(doc);
  await keepOnly(d, (z) => z === id);
  for (const m of d.getRoot().listMaterials()) {
    const nm = m.getName();
    if (baseMats.has(nm) || baseMats.has(nm.split('@')[0])) {
      m.setBaseColorTexture(null); m.setNormalTexture(null); m.setEmissiveTexture(null); m.setOcclusionTexture(null); m.setMetallicRoughnessTexture(null);
    }
  }
  await d.transform(prune(PRUNE), meshopt(MOPT));
  const p = path.join(DIR, `scene_${id}.glb`);
  await io.write(p, d);
  sizes[id] = fs.statSync(p).size;
}
await base.transform(meshopt(MOPT));
await io.write(SRC, base);
sizes.Z0 = fs.statSync(SRC).size;
for (const z of zj.zones || []) {
  if (z.id !== 'Z0' && ids.includes(z.id)) { z.glb = `scene_${z.id}.glb`; z.inBase = false; z.colliders = null; }
}
zj.split = { at: new Date().toISOString(), note: 'split_glb_zones.mjs' };
fs.writeFileSync(path.join(DIR, 'zones.json'), JSON.stringify(zj, null, 1));
const mb = (b) => (b / 1e6).toFixed(1);
console.log(`[split] ${mb(raw)} MB -> base ${mb(sizes.Z0)} MB + ${ids.map((i) => `${i} ${mb(sizes[i])}`).join(', ')} MB (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
