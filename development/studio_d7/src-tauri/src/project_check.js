// Compiled only into debug builds. Exercise React controls through WebView2.
(async () => {
  const panel = () => document.querySelector('.project-review');
  const button = name => [...document.querySelectorAll('.project-review button:enabled')]
    .find(el => el.textContent === name);
  const wait = async predicate => {
    const end = Date.now()+12000;
    while (!predicate()) {
      if (Date.now() > end) throw Error('Desktop control timeout');
      await new Promise(resolve=>setTimeout(resolve,100));
    }
  };
  let task = 'check-failed';
  try {
    await wait(()=>document.querySelector('main') || panel());
    await wait(()=>button('Run GLCA'));
    if (button('Run Godot route')) throw Error('Route enabled before GLCA');
    button('Run GLCA').click();
    await wait(()=>panel()?.textContent.includes('R34 → R36 → R35') && button('Run Godot route'));
    button('Run Godot route').click();
    await wait(()=>panel()?.querySelector('[role=status]')?.textContent.includes('Music verified in all three rooms. Audio stopped cleanly.'));
    task = 'check-ok';
  } finally {
    await window.__TAURI_INTERNALS__.invoke('project_session',{task});
  }
})();
