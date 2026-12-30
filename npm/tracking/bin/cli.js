#!/usr/bin/env node
// ezg-tracking init | sync | doctor — chạy ở thư mục có capacitor.config.*
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { dirname, extname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const PKG_ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const VERSION = JSON.parse(readFileSync(join(PKG_ROOT, 'package.json'), 'utf8')).version;
const RUNTIME = 'ezg-tracking.js', CONFIG = 'ezg-tracking.config.js';
const HOOK = 'capacitor:copy:before', HOOK_COMMAND = 'npx --no-install ezg-tracking sync';
const ATT_KEY = 'NSUserTrackingUsageDescription';
const ATT_TEXT = 'Cho phép để quảng cáo phù hợp với bạn hơn và giúp chúng tôi cải thiện game.';
const MIN_CAPACITOR = 8;   // appsflyer-capacitor-plugin 7.x cần Capacitor 8 trở lên

const root = process.cwd();
const [command = 'help', ...args] = process.argv.slice(2);
const flag = name => args.includes(name);
const option = name => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const at = (...p) => join(root, ...p);
const read = path => readFileSync(path, 'utf8');
const show = path => relative(root, path) || '.';
const say = text => console.log(text);
function die(message) { console.error(`✗ ${message}`); process.exit(1); }

const readPkg = () => { if (!existsSync(at('package.json'))) die('không có package.json ở thư mục này'); return JSON.parse(read(at('package.json'))); };
const deps = pkg => ({ ...pkg.devDependencies, ...pkg.dependencies });
const capacitorConfig = () => ['capacitor.config.ts', 'capacitor.config.js', 'capacitor.config.json'].map(f => at(f)).find(existsSync);

function capacitorMajor(pkg) {
  const installed = at('node_modules/@capacitor/core/package.json');
  const version = existsSync(installed) ? JSON.parse(read(installed)).version : deps(pkg)['@capacitor/core'];
  return Number((String(version || '').match(/\d+/) || [0])[0]);
}

/** index.html nguồn + thư mục chứa file tĩnh: --web, lần init trước, bundler (index.html ở gốc + public/), hoặc webDir. */
function layout(pkg) {
  const web = option('--web');
  if (web) {
    if (!existsSync(resolve(root, web, 'index.html'))) die(`không thấy ${join(web, 'index.html')}`);
    return { html: join(web, 'index.html'), assets: web };
  }
  if (pkg.ezgTracking) return pkg.ezgTracking;
  if (existsSync(at('index.html'))) return { html: 'index.html', assets: existsSync(at('public')) || deps(pkg).vite ? 'public' : '.' };
  const config = capacitorConfig(), match = config && read(config).match(/webDir["']?\s*:\s*["']([^"']+)["']/);
  if (match && existsSync(at(match[1], 'index.html'))) return { html: join(match[1], 'index.html'), assets: match[1] };
  die('không tìm thấy index.html của game, chạy lại với: ezg-tracking init --web <thư mục có index.html>');
}

function copyRuntime(dir) {
  mkdirSync(dir, { recursive: true });
  const source = join(PKG_ROOT, 'dist', RUNTIME), target = join(dir, RUNTIME);
  const content = `/* @ezg/tracking ${VERSION} — file sinh ra, đừng sửa */\n${read(source)}`;
  if (existsSync(target) && read(target) === content) return false;
  writeFileSync(target, content);
  return true;
}

function injectTags(htmlPath) {
  const html = read(htmlPath);
  if (html.includes(RUNTIME)) return false;
  const head = html.match(/<head[^>]*>/i);
  if (!head) die(`${show(htmlPath)} không có thẻ <head>`);
  const end = head.index + head[0].length;
  // Đứng đầu <head>: AppsFlyer phải khởi động trước mọi thứ khác thì lượt cài mới được tính đủ.
  writeFileSync(htmlPath, `${html.slice(0, end)}\n  <script src="${CONFIG}"></script>\n  <script src="${RUNTIME}"></script>${html.slice(end)}`);
  return true;
}

function install(pkg, major) {
  const have = deps(pkg), wanted = [];
  if (!have['@capacitor-firebase/analytics']) wanted.push(`@capacitor-firebase/analytics@^${major}`);
  if (!have['appsflyer-capacitor-plugin']) wanted.push('appsflyer-capacitor-plugin@^7.0.4');
  if (have['@capacitor/ios'] && !have['capacitor-plugin-app-tracking-transparency']) wanted.push('capacitor-plugin-app-tracking-transparency@^3');
  if (!wanted.length) return;
  if (flag('--no-install')) { say(`• chưa cài: ${wanted.join(' ')}`); return; }
  const manager = existsSync(at('pnpm-lock.yaml')) ? ['pnpm', 'add'] : existsSync(at('yarn.lock')) ? ['yarn', 'add']
    : existsSync(at('bun.lockb')) || existsSync(at('bun.lock')) ? ['bun', 'add'] : ['npm', 'install'];
  say(`• ${manager.join(' ')} ${wanted.join(' ')}`);
  const run = spawnSync(manager[0], [manager[1], ...wanted], { cwd: root, stdio: 'inherit', shell: process.platform === 'win32' });
  if (run.status !== 0) die('cài plugin không thành công');
}

const plistPath = () => at('ios/App/App/Info.plist');
function addAttText() {
  if (!existsSync(plistPath())) return;
  const plist = read(plistPath());
  if (plist.includes(ATT_KEY)) return;
  const end = plist.lastIndexOf('</dict>');
  if (end < 0) return;
  writeFileSync(plistPath(), `${plist.slice(0, end)}\t<key>${ATT_KEY}</key>\n\t<string>${ATT_TEXT}</string>\n${plist.slice(end)}`);
  say(`✓ thêm ${ATT_KEY} vào ${show(plistPath())} (sửa lại câu chữ theo game)`);
}

function init() {
  let pkg = readPkg();
  if (!capacitorConfig()) die('không thấy capacitor.config.*: chạy ở thư mục dự án Capacitor');
  const major = capacitorMajor(pkg);
  if (major < MIN_CAPACITOR) die(`cần Capacitor ${MIN_CAPACITOR} trở lên (đang là ${major || 'không rõ'})`);
  const place = layout(pkg);

  install(pkg, major);
  pkg = readPkg();   // trình quản lý gói vừa ghi lại file

  copyRuntime(at(place.assets));
  say(`✓ ${join(place.assets, RUNTIME)}`);
  const configPath = at(place.assets, CONFIG);
  if (!existsSync(configPath)) {
    writeFileSync(configPath, `// Cấu hình tracking của game (@ezg/tracking). Key lấy ở tài liệu tracking của ĐÚNG game này, không chép từ game khác.
window.EZG_TRACKING = {
  appsFlyer: {
    devKey: '',
    iosAppId: '',        // dãy số App Store ID; game chưa có bản iOS thì để trống
  },
  resumesRun: false,     // true khi game khôi phục được màn đang chơi dở sau khi mở lại app
  // screenName: el => 'shop',   // tên màn cho button_click khi nút không nằm trong thẻ có data-screen
};
`);
    say(`✓ ${join(place.assets, CONFIG)} (điền key vào đây)`);
  }
  if (injectTags(at(place.html))) say(`✓ thêm thẻ script vào ${place.html}`);

  pkg.ezgTracking = place;
  pkg.scripts = pkg.scripts || {};
  const hook = pkg.scripts[HOOK];
  if (!hook) pkg.scripts[HOOK] = HOOK_COMMAND;
  else if (!hook.includes(HOOK_COMMAND)) pkg.scripts[HOOK] = `${hook} && ${HOOK_COMMAND}`;
  writeFileSync(at('package.json'), `${JSON.stringify(pkg, null, 2)}\n`);
  say(`✓ mỗi lần cap sync / copy tự cập nhật ${RUNTIME}`);

  addAttText();
  report();
}

/** Chạy trước mỗi lần cap copy: runtime trong web khớp bản package đang cài. Không bao giờ làm hỏng lượt build. */
function sync() {
  const pkg = readPkg();
  if (!pkg.ezgTracking) { say('ezg-tracking: chưa init, bỏ qua'); return; }
  if (copyRuntime(at(pkg.ezgTracking.assets))) say(`ezg-tracking: cập nhật ${RUNTIME} → ${VERSION}`);
  const config = capacitorConfig(), webDir = ((config && read(config).match(/webDir["']?\s*:\s*["']([^"']+)["']/)) || [])[1];
  if (webDir && existsSync(at(webDir, RUNTIME))) copyRuntime(at(webDir));   // bản đã build
  report();
}

function loadConfig(path) {
  const sandbox = { window: {} };
  vm.runInNewContext(read(path), sandbox, { timeout: 1000 });
  return sandbox.window.EZG_TRACKING || {};
}

const SOURCE = new Set(['.js', '.mjs', '.ts', '.jsx', '.tsx', '.vue', '.svelte', '.html']);
function sourceContains(dirs, needles) {
  const found = new Set();
  const walk = dir => {
    for (const name of readdirSync(dir)) {
      if (/^(node_modules|android|ios|dist|build|www|\..*)$/.test(name) || name === RUNTIME) continue;
      const path = join(dir, name), info = statSync(path);
      if (info.isDirectory()) walk(path);
      else if (SOURCE.has(extname(name)) && info.size < 5e6) {
        const code = read(path);
        needles.forEach(n => { if (code.includes(n)) found.add(n); });
      }
    }
  };
  [...new Set(dirs)].forEach(dir => { if (existsSync(dir)) walk(dir); });
  return found;
}

function check() {
  const pkg = readPkg(), have = deps(pkg), errors = [], warnings = [];
  const place = pkg.ezgTracking;
  if (!place) return { errors: ['chưa chạy: npx ezg-tracking init'], warnings };

  for (const name of ['@capacitor-firebase/analytics', 'appsflyer-capacitor-plugin']) if (!have[name]) errors.push(`chưa cài ${name}`);
  if (!existsSync(at(place.html)) || !read(at(place.html)).includes(RUNTIME)) errors.push(`${place.html} chưa nạp ${RUNTIME}`);

  const hasIos = existsSync(at('ios')), hasAndroid = existsSync(at('android'));
  let config = {};
  try { config = loadConfig(at(place.assets, CONFIG)); } catch (e) { errors.push(`${CONFIG} lỗi: ${e.message}`); }
  const af = config.appsFlyer || {};
  if (!af.devKey) errors.push(`${CONFIG}: thiếu appsFlyer.devKey — AppsFlyer không chạy, không đếm lượt cài`);
  if (hasIos && !/^\d+$/.test(af.iosAppId || '')) errors.push(`${CONFIG}: thiếu appsFlyer.iosAppId (dãy số App Store ID)`);

  if (hasAndroid && !existsSync(at('android/app/google-services.json')))
    errors.push('thiếu android/app/google-services.json — Firebase không gửi được event nào');
  if (hasIos) {
    if (!existsSync(at('ios/App/App/GoogleService-Info.plist')))
      errors.push('thiếu ios/App/App/GoogleService-Info.plist — app iOS sẽ CRASH lúc mở');
    else {
      const project = at('ios/App/App.xcodeproj/project.pbxproj');
      if (existsSync(project) && !read(project).includes('GoogleService-Info.plist'))
        errors.push('GoogleService-Info.plist chưa được thêm vào project Xcode (kéo vào nhóm App) — app iOS sẽ CRASH lúc mở');
    }
    if (existsSync(plistPath()) && !read(plistPath()).includes(ATT_KEY) && have['capacitor-plugin-app-tracking-transparency'])
      errors.push(`Info.plist thiếu ${ATT_KEY} — app iOS sẽ CRASH khi hỏi quyền theo dõi`);
  }

  const calls = sourceContains([at(place.assets), dirname(at(place.html))],
    ['progressionStart(', 'progressionEnd(', 'tutorialStart(', 'resourceEarn(', 'resourceSpend(']);
  if (!calls.has('progressionStart(') || !calls.has('progressionEnd('))
    warnings.push('game chưa gọi progressionStart / progressionEnd: event CORE progression sẽ không có');
  if (!calls.has('tutorialStart(')) warnings.push('game chưa gọi tutorialStart / tutorialEnd: event CORE tutorial sẽ không có');
  if (!calls.has('resourceEarn(') || !calls.has('resourceSpend('))
    warnings.push('game chưa gọi resourceEarn / resourceSpend: event CORE resource_* sẽ thiếu');
  return { errors, warnings };
}

function report() {
  const { errors, warnings } = check();
  errors.forEach(e => say(`✗ ${e}`));
  warnings.forEach(w => say(`! ${w}`));
  if (!errors.length && !warnings.length) say('✓ ezg-tracking: đủ cấu hình');
  return errors.length;
}

if (command === 'init') init();
else if (command === 'sync') sync();
else if (command === 'doctor') process.exit(report() ? 1 : 0);
else say(`ezg-tracking ${VERSION}
  init [--web <thư mục>] [--no-install]   cài plugin, tạo file cấu hình, gắn vào index.html
  sync                                    cập nhật runtime (tự chạy trước cap sync / copy)
  doctor                                  soát thiếu gì, thoát 1 khi còn lỗi`);
