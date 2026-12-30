/**
 * Package Cargo workspace crates (`crates/*`) and publish new versions + catalog to Cloudflare R2
 * under `cargo/` for the Easygoing private Cargo sparse HTTP registry (`upm-registry-worker`).
 *
 * R2 layout:
 *   cargo/crates/<name>/<name>-<ver>.crate   packaged `.crate` tarball (application/gzip)
 *   cargo/index/<prefix>/<lower-name>        newline-delimited Cargo sparse index JSON
 *   cargo/catalog.json                       summary read by ezg-mcp Feature Hub (`kind = "cargo"`)
 */
import semver from "semver";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { execFileSync, spawn, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { BUCKET, REGISTRY_URL, REPO_ROOT, makeClient, putObject } from "./registry-lib.mjs";

const args = new Set(process.argv.slice(2));
const DRY_RUN = args.has("--dry-run");
const ALLOW_DIRTY = args.has("--allow-dirty");
const FORCE = args.has("--force");
const CARGO_PREFIX = (process.env.CARGO_PREFIX || "cargo/").replace(/\/*$/, "/");
const PROD_INDEX_URL = `sparse+${REGISTRY_URL}/cargo/index/`;
const CRATES_IO_INDEX = "https://github.com/rust-lang/crates.io-index";

function hasS3Creds() {
  const vals = [process.env.R2_ACCOUNT_ID, process.env.R2_ACCESS_KEY_ID, process.env.R2_SECRET_ACCESS_KEY];
  return vals.every((v) => v && !v.trim().startsWith("<") && !v.includes("your-"));
}

function resolveWrangler() {
  if (process.env.WRANGLER_BIN && existsSync(process.env.WRANGLER_BIN)) {
    return [process.execPath, [process.env.WRANGLER_BIN]];
  }
  const sibling = join(REPO_ROOT, "..", "ezg-platform", "worker", "node_modules", "wrangler", "bin", "wrangler.js");
  if (existsSync(sibling)) return [process.execPath, [sibling]];
  return ["npx", ["wrangler"]];
}

async function createStore() {
  if (DRY_RUN) {
    return { mode: "dry-run", async getText() { return null; }, async putFile() {} };
  }
  if (hasS3Creds()) {
    const client = await makeClient();
    const { GetObjectCommand } = await import("@aws-sdk/client-s3");
    return {
      mode: "s3",
      async getText(key) {
        try {
          const res = await client.send(new GetObjectCommand({ Bucket: BUCKET, Key: key }));
          return await res.Body.transformToString("utf-8");
        } catch (err) {
          if (err?.name === "NoSuchKey" || err?.$metadata?.httpStatusCode === 404) return null;
          throw err;
        }
      },
      async putFile(key, filePath, contentType) {
        await putObject(client, key, readFileSync(filePath), contentType);
      },
    };
  }
  const [cmd, baseArgs] = resolveWrangler();
  const env = { ...process.env, WRANGLER_SEND_METRICS: "false" };
  return {
    mode: "wrangler",
    async getText(key) {
      const r = spawnSync(cmd, [...baseArgs, "r2", "object", "get", `${BUCKET}/${key}`, "--pipe", "--remote"], {
        cwd: REPO_ROOT, encoding: "utf8", env,
      });
      if (r.status === 0) return r.stdout;
      const combined = `${r.stdout || ""}\n${r.stderr || ""}`;
      if (combined.includes("The specified key does not exist") || combined.includes("NoSuchKey")) return null;
      throw new Error(`wrangler r2 get ${key} failed: ${combined.trim()}`);
    },
    async putFile(key, filePath, contentType) {
      const r = spawnSync(
        cmd,
        [...baseArgs, "r2", "object", "put", `${BUCKET}/${key}`, "--file", filePath, "--content-type", contentType, "--remote"],
        { cwd: REPO_ROOT, encoding: "utf8", env }
      );
      if (r.status !== 0) throw new Error(`wrangler r2 put ${key} failed: ${(r.stderr || r.stdout || "").trim()}`);
    },
  };
}

export function sparseIndexSubpath(name) {
  const lower = name.toLowerCase();
  if (lower.length === 1) return `1/${lower}`;
  if (lower.length === 2) return `2/${lower}`;
  if (lower.length === 3) return `3/${lower[0]}/${lower}`;
  return `${lower.slice(0, 2)}/${lower.slice(2, 4)}/${lower}`;
}

function topoSortPackages(packages) {
  const byName = new Map(packages.map((p) => [p.name, p]));
  const visited = new Set();
  const ordered = [];
  function visit(pkg) {
    if (visited.has(pkg.name)) return;
    visited.add(pkg.name);
    for (const dep of pkg.dependencies || []) {
      if ((dep.kind || "normal") === "dev") continue;
      const internal = byName.get(dep.name);
      if (internal) visit(internal);
    }
    ordered.push(pkg);
  }
  for (const pkg of packages) visit(pkg);
  return ordered;
}

function buildIndexEntry(pkg, cksum) {
  const deps = (pkg.dependencies || [])
    .filter((d) => !((d.kind || "normal") === "dev" && d.req === "*" && d.path))
    .map((d) => ({
      name: d.rename || d.name,
      req: d.req,
      features: d.features || [],
      optional: Boolean(d.optional),
      default_features: Boolean(d.uses_default_features),
      target: d.target || null,
      kind: d.kind || "normal",
      registry: !d.registry ? CRATES_IO_INDEX : d.registry === PROD_INDEX_URL ? null : d.registry,
      package: d.rename ? d.name : null,
    }));
  return {
    name: pkg.name,
    vers: pkg.version,
    deps,
    cksum,
    features: pkg.features || {},
    yanked: false,
    links: pkg.links || null,
    v: 2,
    ...(pkg.rust_version ? { rust_version: pkg.rust_version } : {}),
  };
}

function parseIndexLines(raw) {
  if (!raw) return [];
  return raw.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => JSON.parse(l));
}

/**
 * Ephemeral localhost sparse index mirror used via Cargo `[source]` replacement during `cargo package`,
 * so CI runners (which hold R2 keys rather than a user SSO session) and `--dry-run` resolve intra-workspace
 * `registry = "ezg"` crates while emitting the production `registry-index` URL inside `.crate` manifests.
 */
async function startStageIndexServer(stageIndexMap) {
  const server = createServer((req, res) => {
    const url = (req.url || "").split("?")[0];
    if (url === "/cargo/index/config.json") {
      const addr = server.address();
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ dl: `http://127.0.0.1:${addr.port}/cargo/crates/{crate}/{crate}-{version}.crate` }));
      return;
    }
    const prefix = "/cargo/index/";
    if (url.startsWith(prefix) && stageIndexMap.has(url.slice(prefix.length))) {
      res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
      res.end(stageIndexMap.get(url.slice(prefix.length)));
      return;
    }
    res.writeHead(404);
    res.end("not found");
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  return server;
}

function packageCrate(name, targetDir, stagePort) {
  const stageUrl = `sparse+http://127.0.0.1:${stagePort}/cargo/index/`;
  const cargoArgs = [
    "package", "--no-verify", "-p", name, "--target-dir", targetDir,
    "--config", `source.ezg.registry="${PROD_INDEX_URL}"`,
    "--config", 'source.ezg.replace-with="ezg-stage"',
    "--config", `source.ezg-stage.registry="${stageUrl}"`,
  ];
  if (ALLOW_DIRTY || DRY_RUN) cargoArgs.push("--allow-dirty");
  return new Promise((resolve, reject) => {
    const child = spawn("cargo", cargoArgs, { cwd: REPO_ROOT, stdio: "inherit" });
    child.on("error", reject);
    child.on("exit", (code) => (code === 0 ? resolve() : reject(new Error(`cargo package ${name} exited ${code}`))));
  });
}

async function main() {
  const rawMeta = execFileSync("cargo", ["metadata", "--no-deps", "--format-version", "1"], {
    cwd: REPO_ROOT, encoding: "utf8",
  });
  const meta = JSON.parse(rawMeta);
  const memberIds = new Set(meta.workspace_members || []);
  const publishable = (meta.packages || []).filter(
    (p) => memberIds.has(p.id) && (p.publish === null || (Array.isArray(p.publish) && p.publish.includes("ezg")))
  );
  const ordered = topoSortPackages(publishable);
  const wsToolchain = meta.metadata?.toolchain || null;
  const store = await createStore();
  const scratch = mkdtempSync(join(tmpdir(), "ezg-cargo-pub-"));
  const targetDir = join(REPO_ROOT, "target", "cargo-publish");
  const stageIndexMap = new Map();
  const server = await startStageIndexServer(stageIndexMap);

  console.log(`Publishing ${ordered.length} Cargo crate(s) via ${store.mode} -> s3://${BUCKET}/${CARGO_PREFIX}`);
  const catalogByCrate = new Map();
  const existingCatalogRaw = await store.getText(`${CARGO_PREFIX}catalog.json`);
  if (existingCatalogRaw) {
    for (const c of JSON.parse(existingCatalogRaw).crates || []) catalogByCrate.set(c.name, c);
  }

  try {
    for (const pkg of ordered) {
      const label = `${pkg.name}@${pkg.version}`;
      const subpath = sparseIndexSubpath(pkg.name);
      const indexKey = `${CARGO_PREFIX}index/${subpath}`;
      const crateKey = `${CARGO_PREFIX}crates/${pkg.name}/${pkg.name}-${pkg.version}.crate`;
      const rawExisting = await store.getText(indexKey);
      if (rawExisting) stageIndexMap.set(subpath, rawExisting);
      const existingLines = parseIndexLines(rawExisting);
      const already = existingLines.find((e) => e.vers === pkg.version);

      if (already && !FORCE) {
        console.log(`= skip ${label} (already in ${indexKey})`);
      } else {
        await packageCrate(pkg.name, targetDir, server.address().port);
        const crateFile = join(targetDir, "package", `${pkg.name}-${pkg.version}.crate`);
        const cksum = createHash("sha256").update(readFileSync(crateFile)).digest("hex");
        const entry = buildIndexEntry(pkg, cksum);
        const merged = existingLines.filter((e) => e.vers !== pkg.version);
        merged.push(entry);
        merged.sort((a, b) => semver.compare(a.vers, b.vers));
        const indexBody = merged.map((e) => JSON.stringify(e)).join("\n") + "\n";
        stageIndexMap.set(subpath, indexBody);

        if (DRY_RUN) {
          console.log(`~ dry-run ${label} cksum=${cksum.slice(0, 16)}… -> ${crateKey} & ${indexKey}`);
        } else {
          const indexTmp = join(scratch, `${pkg.name}.index`);
          writeFileSync(indexTmp, indexBody, "utf8");
          await store.putFile(crateKey, crateFile, "application/gzip");
          await store.putFile(indexKey, indexTmp, "text/plain; charset=utf-8");
          console.log(`+ published ${label}`);
        }
        existingLines.splice(0, existingLines.length, ...merged);
      }

      const versions = existingLines.filter((e) => !e.yanked && semver.valid(e.vers)).map((e) => e.vers).sort(semver.compare);
      if (versions.length === 0) versions.push(pkg.version);
      const toolchain = pkg.metadata?.toolchain || wsToolchain;
      catalogByCrate.set(pkg.name, {
        name: pkg.name,
        latest: versions[versions.length - 1],
        description: pkg.description || "",
        versions,
        ...(toolchain ? { toolchain } : {}),
      });
    }

    const catalog = {
      updatedAt: new Date().toISOString(),
      crates: [...catalogByCrate.values()].sort((a, b) => a.name.localeCompare(b.name)),
    };
    const catalogKey = `${CARGO_PREFIX}catalog.json`;
    if (DRY_RUN) {
      console.log(`~ dry-run ${catalogKey}:\n${JSON.stringify(catalog, null, 2)}`);
    } else {
      const catTmp = join(scratch, "catalog.json");
      writeFileSync(catTmp, JSON.stringify(catalog, null, 2) + "\n", "utf8");
      await store.putFile(catalogKey, catTmp, "application/json");
      console.log(`+ updated ${catalogKey} (${catalog.crates.length} crates)`);
    }
  } finally {
    await new Promise((resolve) => server.close(resolve));
    rmSync(scratch, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
