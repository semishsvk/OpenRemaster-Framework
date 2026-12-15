// An exit code alone is insufficient. Debug templates can skip --script.
export function routeResult(status, log) {
  const lines = log.split(/\r?\n/);
  const errors = lines.filter(line=>/^(SCRIPT )?ERROR:/.test(line));
  const audio = errors.filter(line=>/^ERROR: OpenAzrael Candidate 4 music: missing_music_binding_R(34|35|36)$/.test(line));
  const warning = audio.length ? ' Missing music bindings: '+audio.length+'.' : '';
  if (errors.length !== audio.length || lines.some(line=>/^FAIL |"continuity_fallback": true/.test(line)))
    throw Error('Runtime failure');
  if (lines.some(line=>/ObjectDB instances were leaked|Leaked instance:|Resource still in use:/.test(line)))
    throw Error('Runtime resources leaked');
  const blocked = lines.find(line=>/^BLOCKED R(34|35|36) /.test(line));
  if (status===4 && blocked) return 'Godot blocked in '+blocked.split(' ')[1]+'.'+warning;
  const markers = lines.filter(line=>/^(ROOM|PORTAL|STABLE|ARRIVED|BLOCKED) /.test(line)).join('\n');
  if (status!==0 || !/^ROOM 0 R34\nROOM \d+ R36\nPORTAL R34 zxr342R36 R36\nROOM \d+ R35\nPORTAL R36 zxr362R35 R35\nSTABLE R35 60 \d+\nARRIVED \["R34", "R36", "R35"\] \(.+\)$/.test(markers))
    throw Error('Incomplete route evidence');
  const music = lines.filter(line=>line.startsWith('MUSIC '));
  if (music.length) {
    if (audio.length || music.join('|') !== 'MUSIC R34 INGAME.XMI playing|MUSIC R36 FIGHT2.XMI playing|MUSIC R35 INGAME2.XMI playing' ||
        lines.filter(line=>line==='AUDIO_SHUTDOWN complete').length !== 1)
      throw Error('Incomplete audio verification');
  }
  const sound = music.length ? ' Music verified in all three rooms. Audio stopped cleanly.' : '';
  return 'Godot arrived in R35 through both portals. Grounded for 60 physics frames.'+warning+sound;
}
