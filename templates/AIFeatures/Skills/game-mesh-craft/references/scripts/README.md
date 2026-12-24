# Scripts

Generic tools for mesh work. Each file starts with a header: what it does, inputs, tool version. Blender scripts run headless only (`--background --factory-startup`, inside the watchdog of `SKILL.md` §Blender 5.2 LTS). All `.py` files below ran headless on Blender 5.3.0 on 2026-11-19 against a test mesh; the `.cs` and `.mjs` files were not run here.

| file | what it does |
| --- | --- |
| `qa_mesh.py` | read-only mesh QA of a glb / gltf / fbx / obj / blend after modifiers: tris, n-gons, non-manifold, holes, winding, scale, UV, texel density, influences; `--unity` adds naming, root, pivot and collider checks; CSV with PASS / WARN / FAIL |
| `qa_weights.py` | read-only skin weight and bone QA: root, names, groups, unweighted verts, sums, influences, leaks, weight islands; JSON |
| `inspect_mesh.py` | read-only report: transforms, counts, boundary edges, loose islands, height slices to find joints before rigging |
| `optimize_mesh.py` | cuts tris and keeps form (form edges locked, coplanar faces merged, collinear verts dropped); prints surface deviation, volume and size |
| `normalize_ai_glb.py` | image-to-3D glb → one object, transforms applied, facing −Y, feet at z 0, target height; saves a .blend |
| `measure_ref.py` | plain Python: silhouette IoU and band widths between a reference image and a render, with an overlay |
| `compare_ref.py` | renders the model from the reference view and writes a reference / model side-by-side sheet |
| `ai_texture.py` | `guide`: UV guide image for an image generator; `apply`: cut the generated image back by UV, lock large colours, bleed edges |
| `fix_face_normals_in_box.py` | resets custom normals of faces in a box to the surrounding surface, against toon rim artefacts in creases |
| `uv_cell_snap.py` | snaps faces whose UVs span two palette cells back into one cell |
| `revolve_loops.py` | revolved props as one all-quad edge-loop mesh (`RevolveMesh.rev`), with a fold check and `verify()`; `example_A()` builds a sample |
| `export_fbx_static.py` | static FBX export with the Unity preset (scale all, -Z forward, Y up, triangles, tangents, no leaf bones) |
| `unity_SmoothedNormalOutlineBaker.cs` | Unity editor import step: averaged normals into tangents, so an inverted-hull outline stays closed on flat-shaded and skinned meshes |
| `unity_ModelClipSync.cs` | Unity editor: copies clips out of a model file into `.anim` assets in place, so GUIDs and Animator links survive a re-export |
| `threejs_split_glb_zones.mjs` | Node + glTF-Transform: splits a baked scene glb by zone with meshopt compression |
