import {test} from 'node:test';
import assert from 'node:assert/strict';
import {routeResult} from '../tools/route-result.mjs';

const trace = [
  'ROOM 0 R34', 'ROOM 209 R36', 'PORTAL R34 zxr342R36 R36',
  'ROOM 1112 R35', 'PORTAL R36 zxr362R35 R35', 'STABLE R35 60 1173',
  'ARRIVED ["R34", "R36", "R35"] (1, 2, 3)'
].join('\r\n');

test('distinguish arrival, audio diagnostics and blocked movement',()=>{
  assert.match(routeResult(0,trace),/^Godot arrived/);
  assert.match(routeResult(0,trace+'\nERROR: OpenAzrael Candidate 4 music: missing_music_binding_R36'),/Missing music/);
  assert.match(routeResult(4,'BLOCKED R36 (1, 2, 3)'),/blocked in R36/);
});
test('reject exit-only, missing transition, fallback and runtime errors',()=>{
  for (const log of ['', trace.replace('zxr342R36','other'),trace.replace('60 ','1 '),
    trace+'\nSCRIPT ERROR: bad',trace+'\nSPAWN {"continuity_fallback": true}'])
    assert.throws(()=>routeResult(0,log));
  assert.throws(()=>routeResult(1,trace));
});

test('require all three playing tracks and a clean mixer shutdown when audio is instrumented',()=>{
  const audio = [
    'MUSIC R34 INGAME.XMI playing', 'MUSIC R36 FIGHT2.XMI playing',
    'MUSIC R35 INGAME2.XMI playing', 'AUDIO_SHUTDOWN complete'
  ].join('\n');
  const log = trace+'\n'+audio;
  assert.match(routeResult(0,log),/Audio stopped cleanly/);
  for (const bad of [log.replace('INGAME2','INGAME'),log.replace('AUDIO_SHUTDOWN complete',''),
    log+'\nWARNING: 8 ObjectDB instances were leaked at exit',log+'\nERROR: 2 resources still in use at exit'])
    assert.throws(()=>routeResult(0,bad));
});
