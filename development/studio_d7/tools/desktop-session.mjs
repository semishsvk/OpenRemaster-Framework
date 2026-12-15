import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {once} from 'node:events';

// The operator chooses the desktop binary. Only two literal messages from
// that process can reach the same synchronous runner used by browser mode.
export async function desktopSession(executable, execute, check) {
  const args = check ? ['--project-session','--check'] : ['--project-session'];
  const child = spawn(executable, args, {stdio:['pipe','pipe','inherit']});
  let verified = false;
  const timer = check && setTimeout(()=>child.kill(),100000);
  const closed = once(child, 'close');
  child.stdin.on('error', error => {
    if (error.code !== 'EPIPE') console.error(error.message);
  });
  const reader = createInterface({input:child.stdout, crlfDelay:Infinity});
  reader.on('line', line=>{
    if (check && line.startsWith('STUDIO_TEST ')) console.log(line);
    if (line === 'STUDIO_TEST check-ok') verified = true;
    if (!/^STUDIO_REQUEST (glca|godot)$/.test(line)) return;
    const task = line.slice('STUDIO_REQUEST '.length);
    let response = null;
    try {
      response = execute(task);
      console.log(task, task==='glca' ? 'completed' : response);
    } catch (error) {
      console.error(task, error.message);
    }
    child.stdin.write(JSON.stringify(response)+'\n');
  });
  console.log('Studio PID', child.pid);
  const [code] = await closed.finally(()=>{ if (timer) clearTimeout(timer); });
  if (code !== 0 || (check && !verified)) throw Error('Desktop session failed');
}
