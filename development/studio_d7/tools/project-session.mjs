import {createHash} from 'node:crypto';
import {readFileSync, realpathSync, mkdtempSync, writeFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {join, resolve, sep} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {desktopSession} from './desktop-session.mjs';
import {routeResult} from './route-result.mjs';

const [snapshot, engine, engineHash, pack, packHash, output, mode, desktop] = process.argv.slice(2);
const native = mode === '--desktop' || mode === '--desktop-check';
if (!output || (native ? !desktop : (desktop || (mode && mode !== '--check')))) throw Error('Expected SNAPSHOT GODOT SHA256 PCK SHA256 OUTPUT [--check | --desktop STUDIO_EXE]');
const tools = fileURLToPath(new URL('.', import.meta.url));

const origin = 'http://studio.test';
const project = realpathSync(snapshot);
const godot = realpathSync(engine);
const pck = realpathSync(pack);
const work = mkdtempSync(join(realpathSync(output), 'session-'));
console.log(work);
function pinned(file, hash) {
  if (createHash('sha256').update(readFileSync(file)).digest('hex') !== hash.toLowerCase())
    throw Error('SHA256 mismatch');
}
const env = {HOME:work, USERPROFILE:work, TEMP:work, TMP:work, APPDATA:work, LOCALAPPDATA:work};
for (const key of ['SystemRoot','WINDIR','PATH','LANG']) if (process.env[key]) env[key]=process.env[key];
const options = {cwd:work, env, windowsHide:true, encoding:'utf8', timeout:60000, maxBuffer:4194304};
let reviewed = false;
let runs = 0;
function execute(task) {
  if (task === 'glca') {
    reviewed = false;
    const result = spawnSync(process.env.STUDIO_PYTHON || 'python',
      ['-I','-B',join(tools,'inspect_openazrael.py'),project], options);
    if (result.status !== 0) throw Error('GLCA failed');
    const report = JSON.parse(result.stdout);
    reviewed = report.glca.route.map(step=>step.after).join(',') === 'R36,R35';
    return result.stdout;
  }
  if (task !== 'godot' || !reviewed) throw Error('Run GLCA for R34 through R36 to R35 first');
  pinned(godot,engineHash);
  pinned(pck,packHash);
  const result = spawnSync(godot,['--headless','--main-pack',pck,'--fixed-fps','60',
    '--quit-after','3400','--script','res://verify_route.gd'],options);
  const log = [result.stdout,result.stderr].join('\n');
  writeFileSync(join(work,'route-'+(++runs)+'.log'),log,{flag:'wx'});
  if (result.error) throw result.error;
  return routeResult(result.status,log);
}

if (native) {
  await desktopSession(realpathSync(desktop), execute, mode === '--desktop-check');
} else {
  await browserSession();
}

async function browserSession() {
  const dist = realpathSync(join(tools, '../dist'));
  // Only the offline, top-level Projects page can request either fixed operation.
  const {chromium} = createRequire(import.meta.url)(process.env.STUDIO_PLAYWRIGHT || 'playwright');
  const browser = await chromium.launch({executablePath:process.env.STUDIO_BROWSER || undefined,
    headless:!!mode, chromiumSandbox:true, args:['--disable-background-networking']});
  try {
    const context = await browser.newContext({offline:true,serviceWorkers:'block'});
    await context.route('**/*',async route=>{
      const url = new URL(route.request().url());
      if (url.origin === origin && (url.pathname === '/' || /^\/assets\/[\w.-]+$/.test(url.pathname))) {
        const file = realpathSync(resolve(dist,'.'+(url.pathname==='/'?'/index.html':url.pathname)));
        if (file.startsWith(dist+sep)) return route.fulfill({path:file});
      }
      await route.abort();
    });
    const page = await context.newPage();
    const url = origin+'/#projects';
    await page.exposeBinding('studioProjectRun',({frame},task)=>{
      if (frame !== page.mainFrame() || frame.url() !== url) throw Error('Invalid caller');
      return execute(task);
    });
    await page.goto(url);
    if (mode) {
      const panel = page.locator('.project-review');
      await panel.getByRole('button',{name:'Run GLCA'}).click();
      await panel.getByText('R34 → R36 → R35',{exact:true}).waitFor();
      await panel.getByRole('button',{name:'Run Godot route'}).click();
      const status = panel.getByRole('status');
      await status.filter({hasText:/^Godot (blocked|arrived)/}).waitFor({timeout:65000});
      console.log(await status.innerText());
      await panel.screenshot({path:join(work,'studio.png')});
    } else {
      await page.waitForEvent('close',{timeout:0});
    }
  } finally {
    await browser.close();
  }
}
