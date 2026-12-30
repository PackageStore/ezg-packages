#!/usr/bin/env node
/**
 * Publish npm packages (npm/<dir>, scope @ezg) for the web / Capacitor games to the same R2 registry as the UPM packages.
 *
 * Kept apart from publish.mjs on purpose: these are not UPM packages (no Unity signature, not in unity-template.json, not in
 * Feature Hub). Versions are immutable: an existing tarball is skipped.
 *
 *   metadata -> key `@ezg/<name>`                          (application/json)
 *   tarball  -> key `@ezg/<name>/-/<name>-<version>.tgz`   (application/octet-stream)
 *
 * Run:  node publish-npm.mjs --dry-run                 pack (build + test) and print the metadata, no R2
 *       node --env-file=.env publish-npm.mjs           real publish; needs R2_* creds
 */
import { execSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import semver from "semver";
import { REGISTRY_URL, REPO_ROOT, getJson, hasFlag, makeClient, objectExists, putObject, recomputeLatest } from "./registry-lib.mjs";

const DRY_RUN = hasFlag("--dry-run");
const NPM_DIR = join(REPO_ROOT, "npm");

const dirs = existsSync(NPM_DIR)
  ? readdirSync(NPM_DIR).map((d) => join(NPM_DIR, d)).filter((d) => existsSync(join(d, "package.json")))
  : [];
const client = DRY_RUN || !dirs.length ? null : await makeClient();
let failures = 0;

for (const dir of dirs) {
  const pkg = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
  const label = `${pkg.name}@${pkg.version}`;
  try {
    if (!/^@ezg\/[a-z0-9][a-z0-9._-]*$/.test(pkg.name)) throw new Error("name must be @ezg/<name>");
    if (!semver.valid(pkg.version)) throw new Error(`invalid semver version: ${pkg.version}`);

    const file = `${pkg.name.split("/")[1]}-${pkg.version}.tgz`;
    const key = `${pkg.name}/-/${file}`;
    if (!DRY_RUN && (await objectExists(client, key))) {
      console.log(`= skip ${label} (already published, immutable)`);
      continue;
    }

    // prepack builds dist/ and runs the tests, so a red package never leaves this machine.
    execSync("npm ci --no-audit --no-fund --silent", { cwd: dir, stdio: "inherit" });
    const dest = mkdtempSync(join(tmpdir(), "ezg-npm-"));
    const out = execSync(`npm pack --json --pack-destination "${dest}"`, { cwd: dir, encoding: "utf8", stdio: ["ignore", "pipe", "inherit"] });
    const packed = JSON.parse(out.slice(out.lastIndexOf("\n[") + 1))[0];
    const tarball = `${REGISTRY_URL}/${key}`;
    const { devDependencies, scripts, ...manifest } = pkg;
    const entry = {
      ...manifest, _id: label,
      dist: { tarball, integrity: packed.integrity, shasum: packed.shasum, unpackedSize: packed.unpackedSize, fileCount: packed.entryCount },
    };

    const meta = (DRY_RUN ? null : await getJson(client, pkg.name)) || { name: pkg.name, "dist-tags": {}, versions: {}, time: {} };
    const now = new Date().toISOString();
    meta.versions[pkg.version] = entry;
    meta.time = { created: now, ...meta.time, [pkg.version]: now, modified: now };
    meta.description = pkg.description || "";
    recomputeLatest(meta);

    if (DRY_RUN) {
      console.log(`~ dry-run ${label}\n    ${tarball}\n    ${packed.integrity}\n    ${packed.entryCount} files, ${packed.unpackedSize} bytes`);
      continue;
    }
    await putObject(client, key, readFileSync(join(dest, readdirSync(dest)[0])), "application/octet-stream");
    await putObject(client, pkg.name, JSON.stringify(meta, null, 2), "application/json");
    console.log(`+ published ${label}`);
  } catch (err) {
    failures++;
    console.error(`! failed ${label}: ${err.message}`);
  }
}
process.exit(failures ? 1 : 0);
