// The explainer, frame by frame. node film.mjs OUT.mp4 films it and makes its sound, node film.mjs still 6.2 OUT.png draws one moment.
// What the terminal says is in story.json (made by story.py), and the times are in ../bench/speed.json.
import fs from 'node:fs'; import path from 'node:path'; import { spawn } from 'node:child_process'; import { Canvas } from 'skia-canvas';
import { W, H, FPS, C, at, ease, spring, lerp, clamp, rnd, text, width, wave, splash } from './draw.mjs';
const here = import.meta.dirname, read = f => JSON.parse(fs.readFileSync(path.join(here, f))), story = read('story.json'), speed = read('../bench/speed.json');
const ms = k => { const v = speed[k].median; return v < 1 ? v.toFixed(1) : v < 10 ? Math.round(v) : Math.round(v) }
const N = { simulated: ms('simulated: next command'), move: ms('from simulated to Linux, with 20 files, and run Python'), wake: ms('Linux: asleep, and awake + first command'), hundred: (speed['100 at once, Linux: until the last'].toSorted((a, b) => a - b)[1] / 1000).toFixed(2) }
/** The race comes first, and then the story of 24 seconds. */
export const INTRO = 4.4, LENGTH = INTRO + 24;
const LIGHT = { page: C.page, ink: C.ink, soft: C.soft, prompt: C.blood }, DARK = { page: C.velvet, ink: '#f4ecfa', soft: '#b8a3ca', prompt: '#ff8fa3' };
const MONO = 'Menlo', SIZE = 50, LINE = 78, LEFT = 120, FLOOR = 830;

/** When each command is typed, and when its answer is there. */
const LINES = [[.35, .2, .75], [1.35, .85, 2.35], [4.5, .75, 6.05], [9.1, 1.05, 10.45]];
const RISE = [5.35, 6.35];

/** A hut on the floor at (x, y), `s` wide. A drawing while it's simulated, and solid when it's real. */
const hut = (c, x, y, s, { real = 0, drawn = 1, lit = 1, ink = C.ink, body = C.blood } = {}) => {
  const p = () => { c.beginPath(); c.moveTo(x - s * .4, y); c.lineTo(x - s * .4, y - s * .46); c.lineTo(x - s * .56, y - s * .46); c.lineTo(x, y - s * .98); c.lineTo(x + s * .56, y - s * .46); c.lineTo(x + s * .4, y - s * .46); c.lineTo(x + s * .4, y); };
  const door = g => { c.beginPath(); c.roundRect(x - s * .12 - g, y - s * .34 - g, s * .24 + 2 * g, s * .34 + g, [s * .12 + g, s * .12 + g, 0, 0]); };
  c.save(); c.lineJoin = 'round'; c.lineCap = 'round';
  if (real > 0) {
    c.globalAlpha *= real; p(); c.closePath(); c.fillStyle = body; c.fill(); c.strokeStyle = body; c.lineWidth = s * .07; c.stroke();
    door(0); c.fillStyle = lit > .5 ? '#ffd9a8' : C.velvet; c.fill();
    if (lit > 0) { c.globalAlpha *= lit; door(0); c.fillStyle = '#ffd9a8'; c.fill(); }
  } else {
    const long = s * 4.3; c.strokeStyle = ink; c.lineWidth = s * .018; c.setLineDash([s * .045, s * .04]);
    c.beginPath(); c.rect(x - s, y - s * 1.2 , s * 2 * drawn, s * 1.4); c.clip(); p(); c.closePath(); c.stroke(); door(0); c.stroke();
  }
  c.restore();
};

const caption = (c, t, from, to, words, k) => {
  if (t < from || t > to + .2) return; const a = spring(t - from, 1.6, 9), gone = at(t, to, to + .18);
  text(c, words, LEFT, 985 + (1 - a) * 46 - gone * 24, 78, { fill: k.ink, alpha: clamp((t - from) / .12) * (1 - gone) });
};

const terminal = (c, t, k, fade) => {
  if (fade <= 0) return; c.save(); c.globalAlpha *= fade; let y = 170;
  LINES.forEach(([from, long, done], i) => {
    const s = story[i], typed = s.cmd.slice(0, Math.round(s.cmd.length * at(t, from, from + long)));
    if (t < from - .15) return;
    text(c, '$', LEFT, y, SIZE, { font: MONO, fill: k.prompt, track: 0 }); text(c, typed, LEFT + SIZE * 1.25, y, SIZE, { font: MONO, fill: k.ink, track: 0 });
    if (t < done) { const w = width(c, typed || ' ', SIZE, { font: MONO, track: 0 }) * (typed ? 1 : 0); c.fillStyle = k.ink; c.globalAlpha *= .75; c.fillRect(LEFT + SIZE * 1.25 + w + 6, y - SIZE * .78, SIZE * .55, SIZE); c.globalAlpha /= .75; }
    y += LINE;
    if (t >= done) for (const l of s.out.replace('\n', '   ').split('\n')) { text(c, l, LEFT + SIZE * 1.25, y, SIZE, { font: MONO, fill: k.soft, track: 0 }); y += LINE; } else y += LINE;
    y += 14;
  });
  c.restore();
};

/** One world: the same things in the same places, as a drawing on paper or for real in the dark. */
const world = (c, t, k, real) => {
  c.fillStyle = k.page; c.fillRect(0, 0, W, H);
  const back = ease.io(at(t, 11.75, 12.75)), x = lerp(1545, 960, back), size = lerp(490, 74, back), y = lerp(FLOOR, 512, back);
  if (back < 1) { c.save(); c.globalAlpha = 1 - at(back, 0, .5); c.strokeStyle = k.soft; c.lineWidth = 4; c.setLineDash(real ? [] : [16, 14]); c.beginPath(); c.moveTo(1225, FLOOR + 8); c.lineTo(1865, FLOOR + 8); c.stroke(); c.restore(); }
  if (t < 12.75) hut(c, x, y, size, { real: real ? 1 : 0, drawn: ease.out(at(t, 0, .7)), ink: k.ink });
  terminal(c, t, k, 1 - at(t, 11.6, 12));
};

/** A hundred huts, in rows. Number 45 is the one that was there. */
const PLACES = Array.from({ length: 100 }, (_, i) => [960 + (i % 20 - 9.5) * 88, 300 + Math.floor(i / 20) * 118]), HOME = 50;
const FIRST = 13.35;
const crowd = (c, t) => {
  if (t < 12.75) return; const quick = +N.hundred;
  PLACES.forEach(([px, py], i) => {
    const me = i === HOME, far = Math.hypot(px - PLACES[HOME][0], py - PLACES[HOME][1]) / 1100, born = me ? 0 : FIRST + quick * (.35 + .65 * rnd(i, 3)), a = me ? 1 : spring(t - born, 3, 11);
    if (a <= 0) return;
    const settle = ease.io(at(t, 12.75, 13.15)), x = me ? lerp(960, px, settle) : px, y = me ? lerp(512, py + 74, settle) : py + 74;
    const off = at(t, 16.3 + far * .7, 16.45 + far * .7), on = t > 18.75 ? at(t, me ? 18.75 : 19.35 + far * .35, me ? 18.76 : 19.36 + far * .35) : 0, lit = 1 - off * (1 - on);
    hut(c, x, y, 74 * Math.max(.01, a), { real: 1, lit, body: lit > .5 ? C.blood : '#5a2c62' });
  });
};

const end = (c, t) => {
  const k = at(t, 20.75, 21.35); if (k <= 0) return; const s = t - 20.95;
  c.save(); c.beginPath(); c.rect(0, 0, W, H); for (let x = 0; x <= W; x += 8) { const y = lerp(H + 60, -90, ease.io(k)) + wave(x, t, 18, 14); x ? c.lineTo(x, y) : (c.beginPath(), c.moveTo(0, y)); } c.lineTo(W, H); c.lineTo(0, H); c.closePath(); c.fillStyle = C.blood; c.fill(); c.restore();
  if (s <= .1) return; const a = spring(s - .1, 1.7, 8);
  hut(c, 420, 560 + (1 - a) * 80, 330 * Math.max(.01, a), { real: 1, body: '#fff', lit: 1 });
  text(c, 'Bloodhut', 680, 545 + (1 - a) * 60, 236, { fill: '#fff', alpha: clamp(s / .15), track: -.035 });
  text(c, 'Sandboxes for agents. Open source, in Blood.', 176, 760, 74, { fill: '#fff', font: 'Bold', alpha: at(s, .45, .7) });
  text(c, 'github.com/ogentoai/bloodhut', 176, 860, 60, { fill: '#ffd3da', font: 'Mid', alpha: at(s, .7, .95), track: 0 });
};

/** From asking for a computer until its first command answered, in seconds. Boat and Agent37: https://aisandboxbench.com,
 * cold start, all with 4 processors and 8 GB, read on 31 December 2026. */
const RACE = [['Agent37', 2.07], ['Boat', 1.13], ['Bloodhut', speed['from simulated to Linux, with 20 files, and run Python'].median / 1000]], GO = 1.55;
const race = (c, t) => {
  c.fillStyle = C.page; c.fillRect(0, 0, W, H);
  const leave = ease.in(at(t, INTRO - .3, INTRO)); c.save(); c.globalAlpha = 1 - leave; c.translate(-leave * 160, 0);
  text(c, 'Starting a computer for your agent', 120, 190, 84, { font: 'Bold', fill: C.ink });
  RACE.forEach(([name, time], i) => {
    const y = 330 + i * 200, ours = i === 2, left = 600, full = 760 * time / RACE[0][1];
    // First the result, then back to nothing, and then once more as it goes in real life.
    const back = ease.io(at(t, 1.12, 1.42)), s = t - GO, part = s < 0 ? 1 - back : clamp(s / time), done = s < 0 ? 1 - at(t, 1.12, 1.24) : s >= time ? 1 : 0, pop = s < 0 ? 1 : spring(s - time, 2.4, 9);
    text(c, name, 120, y + 108, 96, { fill: ours ? C.blood : C.ink });
    c.fillStyle = ours ? C.blood : C.velvet; c.beginPath(); c.roundRect(left, y, Math.max(part > 0 ? 10 : 4, full * part), 150, [0, 10, 10, 0]); c.fill();
    const x = left + Math.max(10, full * part) + 34, said = ours ? time.toFixed(3) : (s >= 0 && s < time ? s : time).toFixed(1);
    if (done) { c.save(); c.translate(x, y + 126); c.scale(.8 + .2 * pop, .8 + .2 * pop); text(c, `${said} s`, 0, 0, ours ? 168 : 132, { fill: ours ? C.blood : C.ink, alpha: done, track: -.035 }); c.restore(); }
    else if (s >= 0) text(c, `${said} s`, x, y + 126, 132, { fill: '#a89ab8', track: -.035 });
  });
  text(c, 'Time to the first command. Boat and Agent37 over the internet, Bloodhut on a Mac.', 120, 1000, 40, { font: 'Mid', fill: C.soft, track: 0 });
  c.restore();
};

export const draw = (c, t) => t < INTRO ? race(c, t) : tale(c, t - INTRO);

const tale = (c, t) => {
  const line = lerp(H + 70, -110, ease.io(at(t, ...RISE))), dark = t >= RISE[1];
  if (!dark) world(c, t, LIGHT, false);
  if (t > RISE[0]) {
    c.save(); if (!dark) { c.beginPath(); c.moveTo(0, H); for (let x = 0; x <= W; x += 8) c.lineTo(x, line + wave(x, t, 20, 16)); c.lineTo(W, H); c.closePath(); c.clip(); }
    world(c, t, DARK, true); c.restore();
    if (!dark) splash(c, 1545, line + 10, t - RISE[0] - .25, { n: 26, power: 700, r: 11, seed: 4, fill: C.velvet });
  }
  crowd(c, t);
  const k = t > (RISE[0] + RISE[1]) / 2 - .1 ? DARK : LIGHT;
  caption(c, t, 0, 2.3, 'Your agent gets a hut.', k); caption(c, t, 2.5, 4.35, `It's only a simulation. ${N.simulated} ms.`, k); caption(c, t, 4.5, 5.55, 'Now it wants Python.', k);
  caption(c, t, 6.2, 8.85, `So the hut becomes real Linux. ${N.move} ms.`, k); caption(c, t, 9.05, 11.5, 'Same files, and Docker works too.', k);
  caption(c, t, 12.3, 13.3, 'A hundred at once?', k); caption(c, t, 13.5 + +N.hundred, 16, `100 real machines in ${N.hundred} seconds.`, k);
  caption(c, t, 16.3, 18.55, 'Asleep, they use no memory.', k); caption(c, t, 18.75, 20.8, `Awake in ${N.wake} ms, programs still running.`, k);
  end(c, t);
};

const [,, out, a2, a3] = process.argv;
if (out === 'still') { const c = new Canvas(W, H); draw(c.getContext('2d'), +a2); await c.toFile(a3); }
else if (out) {
  const part = a2 === undefined ? null : +a2, n = 4, total = LENGTH * FPS;
  if (part === null) {
    const dir = fs.mkdtempSync('/tmp/bloodhut-film-'), t0 = Date.now(), wait = p => new Promise((ok, no) => p.on('exit', x => x ? no(Error('stopped with ' + x)) : ok()));
    await Promise.all(Array.from({ length: n }, (_, i) => wait(spawn(process.execPath, [process.argv[1], `${dir}/${i}.mp4`, String(i)], { stdio: 'inherit' }))));
    fs.writeFileSync(`${dir}/list.txt`, Array.from({ length: n }, (_, i) => `file '${dir}/${i}.mp4'`).join('\n'));
    await wait(spawn('python3', [path.join(here, 'sound.py'), `${dir}/sound.wav`], { stdio: 'inherit' }));
    await wait(spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', `${dir}/list.txt`, '-i', `${dir}/sound.wav`, '-c:a', 'aac', '-b:a', '192k', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', out], { stdio: 'inherit' }));
    fs.rmSync(dir, { recursive: true }); console.log(out, (fs.statSync(out).size / 1e6).toFixed(1), 'MB in', Math.round((Date.now() - t0) / 1000), 's');
  } else {
    const from = Math.floor(total * part / n), to = Math.floor(total * (part + 1) / n), blur = 4, sheet = new Canvas(W, H), s = sheet.getContext('2d');
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-r', String(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '8', '-pix_fmt', 'yuv444p', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = from; f < to; f++) {
      // The shutter is open for half of the time, as in a film camera.
      for (let j = 0; j < blur; j++) { const c = new Canvas(W, H); draw(c.getContext('2d'), (f + j / blur * .5) / FPS); s.globalAlpha = 1 / (j + 1); s.drawImage(c, 0, 0); }
      if (!ff.stdin.write(sheet.toBufferSync('raw'))) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end(); await new Promise(r => ff.on('exit', r));
  }
}
