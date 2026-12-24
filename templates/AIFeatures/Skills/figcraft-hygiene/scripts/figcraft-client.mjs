// A minimal MCP client for `figcraft-cli mcp`: newline-delimited JSON-RPC over stdio.
// Headless (`figcraft-cli mcp`) runs its own engine session; `--attach <port>` drives the
// running FigCraft app, so changes show in its window.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';

export const DEFAULT_CLI = process.env.FIGCRAFT_CLI || join(homedir(), '.local', 'bin', 'figcraft-cli');
const CALL_TIMEOUT_MS = 120000;

export class FigcraftError extends Error {}

export async function connect({ cli = DEFAULT_CLI, attach = null } = {}) {
  const args = ['mcp'];
  if (attach !== null && attach !== undefined && attach !== false) args.push('--attach', String(attach === true ? 7980 : attach));
  else {
    // figcraft-cli ≥ 0.19: a headless session needs automation roots; the working dir holds the files, tmp the exports.
    const roots = (process.env.FIGCRAFT_AUTOMATION_ROOTS || '').split(delimiter).filter(Boolean);
    args.push('--headless');
    for (const r of new Set([process.cwd(), tmpdir(), ...roots])) {
      if (existsSync(r)) args.push('--automation-read-root', r, '--automation-write-root', r);
    }
  }
  const child = spawn(cli, args, { stdio: ['pipe', 'pipe', 'pipe'] });
  const pending = new Map();
  let nextId = 1;
  let buffer = '';
  let stderr = '';
  let closed = null;

  child.stdout.setEncoding('utf8');
  child.stdout.on('data', (chunk) => {
    buffer += chunk;
    let nl;
    while ((nl = buffer.indexOf('\n')) >= 0) {
      const line = buffer.slice(0, nl).trim();
      buffer = buffer.slice(nl + 1);
      if (!line) continue;
      let msg;
      try { msg = JSON.parse(line); } catch { continue; }
      const p = pending.get(msg.id);
      if (!p) continue;
      pending.delete(msg.id);
      clearTimeout(p.timer);
      if (msg.error) p.reject(new FigcraftError(msg.error.message ?? JSON.stringify(msg.error)));
      else p.resolve(msg.result);
    }
  });
  child.stderr.on('data', (d) => { stderr += d; });
  const fail = (why) => {
    closed = why;
    for (const p of pending.values()) { clearTimeout(p.timer); p.reject(new FigcraftError(why)); }
    pending.clear();
  };
  child.on('error', (e) => fail(`cannot start ${cli}: ${e.message}`));
  child.on('exit', (code) => fail(`figcraft-cli mcp exited (${code})${stderr ? `: ${stderr.trim().slice(-400)}` : ''}`));

  function request(method, params, timeoutMs = CALL_TIMEOUT_MS) {
    if (closed) return Promise.reject(new FigcraftError(closed));
    const id = nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => { pending.delete(id); reject(new FigcraftError(`${method} timed out`)); }, timeoutMs);
      pending.set(id, { resolve, reject, timer });
      child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
    });
  }

  await request('initialize', { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'figcraft-hygiene', version: '1' } });
  child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');

  return {
    /** Calls an MCP tool and returns its first text content parsed as JSON (or the raw text). */
    async call(tool, args = {}, timeoutMs) {
      const result = await request('tools/call', { name: tool, arguments: args }, timeoutMs);
      const text = (result?.content ?? []).filter((c) => c.type === 'text').map((c) => c.text).join('\n');
      if (result?.isError) throw new FigcraftError(`${tool}: ${text}`);
      try { return JSON.parse(text); } catch { return text; }
    },
    close() {
      try { child.stdin.end(); } catch { /* already closed */ }
      setTimeout(() => { if (!closed) child.kill(); }, 2000).unref();
    },
  };
}
