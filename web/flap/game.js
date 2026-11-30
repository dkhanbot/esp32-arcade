'use strict';
// Asteroid Flight: tap to fly through gaps in columns of asteroids.
// World units: the play area is 340-400 wide and at least 640 tall, so it plays the same everywhere.
// Taller phones see a taller world; on wider screens the play area is an upright column in the
// middle, with the starfield continuing on both sides.
(() => {
  const $ = (id) => document.getElementById(id);
  const canvas = $('canvas');
  const ctx = canvas.getContext('2d');
  const game = $('game');

  // ---------- Tuning ----------
  const T = {
    gravity: 1500, flap: -440, maxFall: 720,
    playerR: 16, spriteSize: 60,
    speed0: 170, speedMax: 245, speedPerPoint: 2,
    gap0: 190, gapMin: 148, gapPerPoint: 1.2,
    spacing: 280, groundH: 44, edge: 60, maxShift: 230,
    bobFrom: 12, bobAmp: 26,
    maxAspect: 0.625, // play area is at most 400 x 640: an upright column on wide screens
  };
  const STEP = 1 / 120; // fixed physics step: same feel on 60, 120 and 144 Hz screens
  const ROCK_BASE_R = 40;
  // Hitbox circles and engine position in sprite units (x points to the nose); they turn with the
  // player. The ship's fins are left out on purpose, so near misses feel fair.
  const SHAPES = {
    placeholder: { hit: [{ x: 0, y: 0, r: 16 }], tail: { x: -14, y: 8 } },
    ship: { hit: [{ x: -9.1, y: 2.7, r: 9.4 }, { x: 5.7, y: 2.7, r: 10.3 }, { x: 19.8, y: 2.1, r: 7.4 }],
            tail: { x: -25.5, y: 2.1 } },
  };
  const ROCK_VARIANTS = 18;

  // ---------- Storage (may be unavailable in private mode / sign-in windows) ----------
  const store = {
    get(k) { try { return localStorage.getItem('asteroid-flight.' + k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem('asteroid-flight.' + k, String(v)); } catch { /* ignore */ } },
  };

  // ---------- State ----------
  let W = 400, H = 640, groundY = 596, scale = 1, dpr = 1;
  let fullW = 400, offX = 0; // whole screen width in world units; device-pixel offset of the play area
  let state = 'menu'; // menu | play | dead | over | paused
  let clock = 0, deadAt = 0, overAt = 0, distance = 0, shake = 0;
  let score = 0, best = Number(store.get('best')) || 0;
  let muted = store.get('muted') === '1';
  const player = { x: 120, y: 300, vy: 0, angle: 0, wing: 0 };
  let columns = [], particles = [], stars = [], rockSprites = [], bgGradient = null;

  const sprite = new Image();
  let spriteReady = false;
  sprite.onload = () => { spriteReady = sprite.naturalWidth > 0; };
  sprite.src = 'player.png'; // optional: drop your own artwork in web/flap/player.png

  const rand = (a, b) => a + Math.random() * (b - a);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const speed = () => Math.min(T.speedMax, T.speed0 + score * T.speedPerPoint);
  const gapSize = () => Math.max(T.gapMin, T.gap0 - score * T.gapPerPoint);
  const playerX = () => clamp(W * 0.3, 90, 240);
  const shape = () => (spriteReady ? SHAPES.ship : SHAPES.placeholder);
  // A point on the player (sprite units) in world coordinates, following its rotation.
  const onPlayer = (p) => {
    const c = Math.cos(player.angle), s = Math.sin(player.angle);
    return { x: player.x + p.x * c - p.y * s, y: player.y + p.x * s + p.y * c };
  };

  // ---------- Layout ----------
  function resize() {
    const cw = game.clientWidth || window.innerWidth;
    const ch = game.clientHeight || window.innerHeight;
    dpr = Math.min(window.devicePixelRatio || 1, 2.5);
    canvas.width = Math.round(cw * dpr);
    canvas.height = Math.round(ch * dpr);
    const aspect = cw / ch;
    if (aspect < 340 / 640) { W = 340; H = 340 / aspect; } // tall phones: a taller world
    else { H = 640; W = Math.min(640 * aspect, 640 * T.maxAspect); }
    groundY = H - T.groundH;
    scale = canvas.height / H;
    fullW = canvas.width / scale;
    offX = (canvas.width - W * scale) / 2; // 0 when the play area fills the screen
    player.x = playerX();
    makeStars();
    makeRockSprites();
    bgGradient = ctx.createLinearGradient(0, 0, 0, canvas.height);
    bgGradient.addColorStop(0, '#050816');
    bgGradient.addColorStop(0.6, '#0b1236');
    bgGradient.addColorStop(1, '#1a1440');
    if (state === 'play') pause();
  }

  function makeStars() {
    stars = [];
    const count = Math.round(fullW * H / 2600);
    for (let i = 0; i < count; i++) {
      const layer = i % 3;
      stars.push({
        x: Math.random() * fullW, y: Math.random() * H, layer,
        size: [0.9, 1.4, 2.1][layer], alpha: [0.45, 0.7, 0.95][layer], tw: Math.random() * 6,
      });
    }
  }

  // Pre-render the asteroid looks once per resize (see rocks.js); drawing a bitmap is much
  // cheaper than painting every rock each frame.
  function makeRockSprites() {
    rockSprites = Array.from({ length: ROCK_VARIANTS }, () => Rocks.make(scale, ROCK_BASE_R));
  }

  // ---------- World ----------
  function newColumn(x) {
    const gap = gapSize();
    const lo = T.edge + gap / 2, hi = groundY - T.edge - gap / 2;
    const prev = columns.length ? columns[columns.length - 1].gapY : (lo + hi) / 2;
    const gapY = clamp(rand(lo, hi), prev - T.maxShift, prev + T.maxShift);
    const bob = score >= T.bobFrom && Math.random() < 0.5 ? T.bobAmp * rand(0.6, 1) : 0;
    const rocks = [];
    const gapTop = gapY - gap / 2, gapBottom = gapY + gap / 2;
    const add = (dx, cy, r) => rocks.push({
      dx, dy: cy, r, rot: rand(0, Math.PI * 2), spin: rand(-1.2, 1.2) * (26 / r), // small ones spin faster
      sprite: Math.floor(Math.random() * rockSprites.length),
    });
    // Stack asteroids away from the gap: dir -1 builds up from its top edge, +1 down from its bottom.
    const stack = (dir) => {
      const limit = dir < 0 ? -bob - 10 : groundY + bob + 10;
      let r = rand(18, 32), cy = (dir < 0 ? gapTop : gapBottom) + dir * r;
      while (dir < 0 ? cy + r > limit : cy - r < limit) {
        const dx = rand(-8, 8);
        add(dx, cy, r);
        if (Math.random() < 0.3) { // a smaller chunk off to one side, never poking into the gap
          const sr = rand(7, 13), sy = cy + rand(-0.5, 0.5) * r;
          if (dir < 0 ? sy + sr <= gapTop - 2 : sy - sr >= gapBottom + 2) {
            add(dx + (Math.random() < 0.5 ? -1 : 1) * (r * 0.8 + sr * 0.5), sy, sr);
          }
        }
        const nr = rand(16, 38);
        cy += dir * (r + nr - rand(4, 10));
        r = nr;
      }
    };
    stack(-1);
    stack(1);
    return { x, gapY, bob, phase: rand(0, Math.PI * 2), rocks, scored: false };
  }

  function startRun() {
    score = 0;
    columns = [];
    particles = [];
    player.x = playerX();
    player.y = groundY * 0.45;
    player.vy = 0;
    player.angle = 0;
    columns.push(newColumn(W + 120));
    state = 'play';
    show('menu', false); show('over', false); show('paused', false);
    show('score', true); show('pauseBtn', true);
    $('score').textContent = '0';
  }

  function flap() {
    player.vy = T.flap;
    player.wing = 0.25;
    const tail = onPlayer(shape().tail);
    for (let i = 0; i < 5; i++) {
      particles.push({
        x: tail.x, y: tail.y, vx: rand(-160, -60), vy: rand(40, 140),
        life: 0, max: rand(0.25, 0.4), size: rand(2, 4), color: Math.random() < 0.5 ? '#ffcc33' : '#ff8a3d',
      });
    }
    sfx.flap();
  }

  function crash() {
    state = 'dead';
    deadAt = clock;
    shake = 12;
    player.vy = Math.min(player.vy, -200);
    for (let i = 0; i < 34; i++) {
      const a = rand(0, Math.PI * 2), s = rand(80, 420);
      particles.push({
        x: player.x, y: player.y, vx: Math.cos(a) * s, vy: Math.sin(a) * s,
        life: 0, max: rand(0.5, 1.2), size: rand(2, 5),
        color: ['#ffcc33', '#ff8a3d', '#ff5a3d', '#ffffff', '#9a8f84'][i % 5],
      });
    }
    show('pauseBtn', false);
    sfx.crash();
  }

  function showOver() {
    state = 'over';
    overAt = clock;
    const isBest = score > best;
    if (isBest) { best = score; store.set('best', best); }
    $('overScore').textContent = score;
    $('overBest').textContent = best;
    show('newBest', isBest && score > 0);
    show('score', false);
    show('over', true);
  }

  function hitsRock(col, bobY) {
    const circles = shape().hit.map((h) => ({ ...onPlayer(h), r: h.r }));
    for (const rock of col.rocks) {
      for (const c of circles) {
        const dx = col.x + rock.dx - c.x, dy = rock.dy + bobY - c.y;
        const rr = rock.r * rockSprites[rock.sprite].hitK + c.r;
        if (dx * dx + dy * dy < rr * rr) return true;
      }
    }
    return false;
  }

  function update(dt) {
    clock += dt;
    const scroll = state === 'play' ? speed() : 45;
    distance += scroll * dt;
    shake = Math.max(0, shake - dt * 40);
    player.wing = Math.max(0, player.wing - dt);

    if (state === 'menu') {
      player.y = groundY * 0.45 + Math.sin(clock * 3) * 10;
      player.angle = 0;
      if (Math.sin(clock * 3) > 0.98) player.wing = 0.2;
    } else if (state === 'play' || state === 'dead') {
      player.vy = Math.min(T.maxFall, player.vy + T.gravity * dt);
      player.y += player.vy * dt;
      if (state === 'play') {
        const target = player.vy < 0 ? -0.42 : Math.min(1.25, -0.42 + player.vy / 480);
        player.angle += (target - player.angle) * Math.min(1, dt * 14);
      } else {
        player.angle += dt * 7;
      }
      if (player.y < T.playerR) { player.y = T.playerR; player.vy = Math.max(0, player.vy); }
      if (player.y > groundY - T.playerR) {
        player.y = groundY - T.playerR;
        player.vy = 0;
        if (state === 'play') crash();
      }
    }

    if (state === 'play') {
      const v = speed();
      for (const col of columns) {
        col.x -= v * dt;
        col.phase += dt * 1.6;
        const bobY = col.bob * Math.sin(col.phase);
        for (const rock of col.rocks) rock.rot += rock.spin * dt;
        if (Math.abs(col.x - player.x) < 110 && hitsRock(col, bobY)) { crash(); break; }
        if (!col.scored && col.x < player.x) {
          col.scored = true;
          score++;
          $('score').textContent = score;
          sfx.point();
        }
      }
      if (columns.length && columns[0].x < -140) columns.shift();
      const lastX = columns.length ? columns[columns.length - 1].x : W;
      if (lastX < W + T.spacing) columns.push(newColumn(lastX + T.spacing));
    }

    if (state === 'dead' && clock - deadAt > 0.9) showOver();

    for (const p of particles) {
      p.life += dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vy += 300 * dt;
    }
    particles = particles.filter((p) => p.life < p.max);
  }

  // ---------- Drawing ----------
  function render() {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = bgGradient;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const sx = shake ? rand(-shake, shake) * scale : 0, sy = shake ? rand(-shake, shake) * scale : 0;
    ctx.setTransform(scale, 0, 0, scale, sx, sy);

    // Stars, three parallax layers, across the whole screen
    ctx.fillStyle = '#fff';
    for (const s of stars) {
      const f = [0.08, 0.18, 0.35][s.layer];
      const x = ((s.x - distance * f) % fullW + fullW) % fullW;
      ctx.globalAlpha = s.alpha * (0.75 + 0.25 * Math.sin(clock * 2 + s.tw));
      ctx.fillRect(x, s.y, s.size, s.size);
    }
    ctx.globalAlpha = 1;

    // Wide screens: dim the starfield beside the play area, and keep the game inside it.
    const playW = W * scale;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (offX > 1) {
      ctx.fillStyle = 'rgba(2, 4, 14, .55)';
      ctx.fillRect(0, 0, offX, canvas.height);
      ctx.fillRect(offX + playW, 0, canvas.width - offX - playW, canvas.height);
      ctx.fillStyle = 'rgba(120, 150, 255, .25)';
      ctx.fillRect(offX - dpr, 0, dpr, canvas.height);
      ctx.fillRect(offX + playW, 0, dpr, canvas.height);
    }
    ctx.save();
    ctx.beginPath();
    ctx.rect(offX, 0, playW, canvas.height);
    ctx.clip();

    // Asteroid columns
    for (const col of columns) {
      const bobY = col.bob * Math.sin(col.phase);
      for (const rock of col.rocks) {
        const img = rockSprites[rock.sprite].canvas;
        const k = rock.r / ROCK_BASE_R, c = Math.cos(rock.rot) * k * scale, s = Math.sin(rock.rot) * k * scale;
        ctx.setTransform(c, s, -s, c, (col.x + rock.dx) * scale + offX + sx, (rock.dy + bobY) * scale + sy);
        const half = ROCK_BASE_R * 1.1;
        ctx.drawImage(img, -half, -half, half * 2, half * 2);
      }
    }
    ctx.setTransform(scale, 0, 0, scale, offX + sx, sy);

    drawGround();

    for (const p of particles) {
      ctx.globalAlpha = 1 - p.life / p.max;
      ctx.fillStyle = p.color;
      ctx.fillRect(p.x - p.size / 2, p.y - p.size / 2, p.size, p.size);
    }
    ctx.globalAlpha = 1;

    if (!(state === 'over' || (state === 'dead' && clock - deadAt > 0.15))) drawPlayer();
    ctx.restore();
  }

  function drawGround() {
    const off = distance;
    ctx.beginPath();
    ctx.moveTo(0, H);
    for (let x = 0; x <= W + 8; x += 8) {
      const t = x + off;
      ctx.lineTo(x, groundY + 4 * Math.sin(t / 37) + 2.5 * Math.sin(t / 13));
    }
    ctx.lineTo(W, H);
    ctx.closePath();
    const g = ctx.createLinearGradient(0, groundY, 0, H);
    g.addColorStop(0, '#8a86a0');
    g.addColorStop(1, '#3b3852');
    ctx.fillStyle = g;
    ctx.fill();
    ctx.fillStyle = 'rgba(0,0,0,.18)';
    for (let i = 0; i < 12; i++) {
      const span = W + 200;
      const x = ((i * 173 - off) % span + span) % span - 100;
      ctx.beginPath();
      ctx.ellipse(x, groundY + 16 + (i % 3) * 7, 14 + (i % 4) * 5, 3 + (i % 3), 0, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function drawPlayer() {
    ctx.translate(player.x, player.y);
    ctx.rotate(player.angle);
    if (spriteReady) {
      const k = T.spriteSize / Math.max(sprite.naturalWidth, sprite.naturalHeight);
      const w = sprite.naturalWidth * k, h = sprite.naturalHeight * k;
      ctx.drawImage(sprite, -w / 2, -h / 2, w, h);
    } else {
      drawPlaceholderPlayer();
    }
    ctx.setTransform(scale, 0, 0, scale, offX, 0);
  }

  // A little round space bird in a helmet, used until real artwork is added.
  function drawPlaceholderPlayer() {
    ctx.fillStyle = '#ffcc33';
    ctx.beginPath(); ctx.arc(0, 0, 17, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff1b8';
    ctx.beginPath(); ctx.ellipse(-2, 7, 10, 7, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#ff8a3d';
    ctx.beginPath(); ctx.moveTo(13, -2); ctx.lineTo(25, 3); ctx.lineTo(13, 8); ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#fff';
    ctx.beginPath(); ctx.arc(7, -6, 6, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#111';
    ctx.beginPath(); ctx.arc(9, -6, 2.8, 0, Math.PI * 2); ctx.fill();
    const wingUp = player.wing > 0 ? -0.9 : 0.25;
    ctx.save();
    ctx.translate(-6, 2);
    ctx.rotate(wingUp);
    ctx.fillStyle = '#f0a800';
    ctx.beginPath(); ctx.ellipse(-6, 0, 11, 6, 0, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
    ctx.strokeStyle = 'rgba(140, 220, 255, .7)';
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(0, 0, 23, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeStyle = 'rgba(255,255,255,.5)';
    ctx.beginPath(); ctx.arc(0, 0, 19, -2.4, -1.6); ctx.stroke();
  }

  // ---------- Sound (synthesized, no files to download) ----------
  let actx = null;
  function audio() {
    if (muted) return null;
    if (!actx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      actx = new AC();
    }
    if (actx.state !== 'running') actx.resume();
    return actx;
  }
  function tone(f1, f2, dur, type, vol, delay = 0) {
    const a = audio();
    if (!a) return;
    const t = a.currentTime + delay;
    const o = a.createOscillator(), g = a.createGain();
    o.type = type;
    o.frequency.setValueAtTime(f1, t);
    o.frequency.exponentialRampToValueAtTime(f2, t + dur);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    o.connect(g).connect(a.destination);
    o.start(t);
    o.stop(t + dur + 0.02);
  }
  function noise(dur, vol) {
    const a = audio();
    if (!a) return;
    const buf = a.createBuffer(1, Math.floor(a.sampleRate * dur), a.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length) ** 2;
    const src = a.createBufferSource(), f = a.createBiquadFilter(), g = a.createGain();
    src.buffer = buf;
    f.type = 'lowpass';
    f.frequency.value = 900;
    g.gain.value = vol;
    src.connect(f).connect(g).connect(a.destination);
    src.start();
  }
  const sfx = {
    flap: () => tone(320, 620, 0.09, 'square', 0.05),
    point: () => { tone(880, 880, 0.08, 'triangle', 0.09); tone(1320, 1320, 0.12, 'triangle', 0.09, 0.08); },
    crash: () => { noise(0.6, 0.5); tone(200, 50, 0.5, 'sawtooth', 0.08); },
  };

  // ---------- UI ----------
  function show(id, on) { $(id).classList.toggle('hidden', !on); }

  function updateMenuBest() {
    $('menuBest').textContent = best > 0 ? `Best: ${best}` : '';
  }

  function setMuted(m) {
    muted = m;
    store.set('muted', m ? '1' : '0');
    $('muteBtn').textContent = m ? '🔇' : '🔊';
    if (!m) audio();
  }

  function pause() {
    if (state !== 'play') return;
    state = 'paused';
    show('paused', true);
  }

  function resume() {
    if (state !== 'paused') return;
    state = 'play';
    show('paused', false);
  }

  function press() {
    audio(); // browsers only allow sound to start from a tap or key press
    if (state === 'menu') { startRun(); flap(); }
    else if (state === 'play') flap();
    else if (state === 'paused') resume();
    else if (state === 'over' && clock - overAt > 0.4) { startRun(); flap(); }
  }

  game.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button, a')) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    e.preventDefault();
    press();
  });
  document.querySelector('#menu button').addEventListener('click', press);
  $('againBtn').addEventListener('click', () => { if (clock - overAt > 0.4) { audio(); startRun(); flap(); } });
  $('resumeBtn').addEventListener('click', resume);
  $('pauseBtn').addEventListener('click', () => (state === 'paused' ? resume() : pause()));
  $('muteBtn').addEventListener('click', () => setMuted(!muted));

  window.addEventListener('keydown', (e) => {
    if (['Space', 'ArrowUp', 'KeyW', 'Enter'].includes(e.code)) {
      e.preventDefault();
      if (!e.repeat) press();
    } else if (e.code === 'KeyP' || e.code === 'Escape') {
      state === 'paused' ? resume() : pause();
    } else if (e.code === 'KeyM') {
      setMuted(!muted);
    }
  });

  // Pause when the tab is hidden or the phone is locked.
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
  window.addEventListener('blur', pause);

  // Stop iOS Safari from zooming or scrolling the page during frantic tapping.
  document.addEventListener('touchmove', (e) => e.preventDefault(), { passive: false });
  document.addEventListener('gesturestart', (e) => e.preventDefault());
  document.addEventListener('dblclick', (e) => e.preventDefault());

  window.addEventListener('resize', resize);
  window.addEventListener('orientationchange', () => setTimeout(resize, 200));

  // ---------- Main loop ----------
  let last = performance.now(), acc = 0;
  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (state !== 'paused') {
      acc += dt;
      while (acc >= STEP) { update(STEP); acc -= STEP; }
    }
    render();
    requestAnimationFrame(frame);
  }

  resize();
  $('muteBtn').textContent = muted ? '🔇' : '🔊';
  updateMenuBest();
  requestAnimationFrame(frame);
})();
