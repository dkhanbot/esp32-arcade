'use strict';
// Procedural asteroid art for Asteroid Flight. Rocks.make() paints one random asteroid into its
// own canvas, lit from the top-left, and reports how much of its circle it really fills (hitK),
// so collisions match the drawn shape.
window.Rocks = (() => {
  const TAU = Math.PI * 2;
  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];

  // [highlight, base, shadow]
  const PALETTES = [
    ['#bdb3a8', '#857a70', '#3a332e'], // grey stone
    ['#c49c7a', '#86664c', '#3b2a1e'], // warm brown
    ['#c98d6c', '#8e5440', '#40211a'], // rusty iron
    ['#adb8ca', '#6e7a90', '#2c3242'], // cold blue-grey
    ['#99949a', '#5a5659', '#232023'], // dark basalt
    ['#d6c39a', '#9a8762', '#463a26'], // sandy
  ];

  // Craggy outline: a few slow bulges, strong per-point jitter, and chipped-out notches.
  function outline() {
    const n = 22 + Math.floor(Math.random() * 10);
    const waves = [[2, rand(0.04, 0.1)], [3, rand(0.03, 0.07)], [5, rand(0.02, 0.04)]]
      .map(([f, amp]) => [f, amp, rand(0, TAU)]);
    const raw = [];
    for (let i = 0; i < n; i++) {
      const a = ((i + rand(-0.3, 0.3)) / n) * TAU;
      let r = 1 - rand(0, 0.11);
      for (const [f, amp, ph] of waves) r -= amp * (1 + Math.sin(f * a + ph));
      if (Math.random() < 0.18) r -= rand(0.06, 0.16);
      raw.push([a, r]);
    }
    const max = Math.max(...raw.map((p) => p[1]));
    return {
      pts: raw.map(([a, r]) => [Math.cos(a) * r / max, Math.sin(a) * r / max]),
      mean: raw.reduce((s, p) => s + p[1], 0) / n / max,
    };
  }

  function crack(g, R, lava, k) {
    g.beginPath();
    let x = rand(-0.5, 0.5) * R, y = rand(-0.5, 0.5) * R, dir = rand(0, TAU);
    g.moveTo(x, y);
    const steps = 3 + Math.floor(Math.random() * 4);
    for (let i = 0; i < steps; i++) {
      dir += rand(-0.7, 0.7);
      const len = rand(0.1, 0.2) * R;
      x += Math.cos(dir) * len;
      y += Math.sin(dir) * len;
      g.lineTo(x, y);
    }
    if (lava) {
      g.save();
      g.shadowColor = '#ffb347';
      g.shadowBlur = 6 * k; // shadowBlur ignores the canvas transform
      g.strokeStyle = '#ff7a1a';
      g.lineWidth = 2;
      g.stroke();
      g.restore();
    } else {
      g.strokeStyle = 'rgba(0,0,0,.45)';
      g.lineWidth = 1.4;
      g.stroke();
      g.save();
      g.translate(0.9, 0.9); // lit lip on the far side of the crack
      g.strokeStyle = 'rgba(255,255,255,.14)';
      g.lineWidth = 1;
      g.stroke();
      g.restore();
    }
  }

  function crater(g, R) {
    const big = Math.random() < 0.25;
    const cr = big ? rand(0.18, 0.28) * R : rand(0.05, 0.13) * R;
    const d = rand(0, 0.62) * R, a = rand(0, TAU);
    const cx = Math.cos(a) * d, cy = Math.sin(a) * d;
    // Bowl: lit on the lower right (light comes from the upper left), dark under the upper-left rim.
    const bowl = g.createRadialGradient(cx + cr * 0.35, cy + cr * 0.35, 0, cx, cy, cr);
    bowl.addColorStop(0, 'rgba(255,255,255,.10)');
    bowl.addColorStop(0.6, 'rgba(0,0,0,.18)');
    bowl.addColorStop(1, 'rgba(0,0,0,.42)');
    g.fillStyle = bowl;
    g.beginPath(); g.arc(cx, cy, cr, 0, TAU); g.fill();
    g.strokeStyle = 'rgba(255,255,255,.22)';
    g.lineWidth = Math.max(0.8, cr * 0.18);
    g.beginPath(); g.arc(cx, cy, cr, -0.15 * Math.PI, 0.65 * Math.PI); g.stroke();
  }

  function make(pxPerUnit, R) {
    const box = R * 2.2; // room for the outline stroke
    const px = Math.ceil(box * pxPerUnit);
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = px;
    const g = canvas.getContext('2d');
    const k = px / box;
    g.translate(px / 2, px / 2);
    g.scale(k, k);

    const [hi, base, lo] = pick(PALETTES);
    const lava = Math.random() < 0.12;
    const { pts, mean } = outline();
    const path = new Path2D();
    pts.forEach(([x, y], i) => (i ? path.lineTo(x * R, y * R) : path.moveTo(x * R, y * R)));
    path.closePath();

    const fill = g.createRadialGradient(-R * 0.4, -R * 0.45, R * 0.1, -R * 0.1, -R * 0.1, R * 1.25);
    fill.addColorStop(0, hi);
    fill.addColorStop(0.5, base);
    fill.addColorStop(1, lo);
    g.fillStyle = fill;
    g.fill(path);

    g.save();
    g.clip(path);

    // Facets: chunky planes along the edge (two outline points and one point inside), shaded by
    // which way they face, so the rock reads as broken stone rather than a smooth ball.
    for (let i = 0; i < pts.length;) {
      const step = 1 + Math.floor(Math.random() * 2);
      const a = pts[i], b = pts[(i + step) % pts.length];
      const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
      const depth = rand(0.35, 0.7);
      const qx = (mx * depth + rand(-0.12, 0.12)) * R, qy = (my * depth + rand(-0.12, 0.12)) * R;
      const facing = -(mx + my) / (Math.hypot(mx, my) * Math.SQRT2 || 1) + rand(-0.35, 0.35); // +1 faces the light
      g.fillStyle = facing > 0 ? `rgba(255,255,255,${Math.min(0.16, 0.12 * facing)})`
        : `rgba(0,0,0,${Math.min(0.28, -0.2 * facing)})`;
      g.beginPath();
      g.moveTo(a[0] * R, a[1] * R); g.lineTo(b[0] * R, b[1] * R); g.lineTo(qx, qy);
      g.closePath();
      g.fill();
      i += step;
    }

    const craters = 3 + Math.floor(Math.random() * 5);
    for (let i = 0; i < craters; i++) crater(g, R);
    const cracks = 1 + Math.floor(Math.random() * (lava ? 4 : 3));
    for (let i = 0; i < cracks; i++) crack(g, R, lava, k);

    // Grit
    for (let i = 0; i < 220; i++) {
      const a = rand(0, TAU), d = Math.sqrt(Math.random()) * R, s = rand(0.6, 1.4);
      g.fillStyle = Math.random() < 0.5 ? `rgba(255,255,255,${rand(0.05, 0.14)})` : `rgba(0,0,0,${rand(0.08, 0.2)})`;
      g.fillRect(Math.cos(a) * d, Math.sin(a) * d, s, s);
    }

    // Round it off: shadow toward the lower right, a thin rim of light on the upper left.
    const shade = g.createRadialGradient(-R * 0.45, -R * 0.45, R * 0.3, -R * 0.45, -R * 0.45, R * 1.9);
    shade.addColorStop(0, 'rgba(0,0,0,0)');
    shade.addColorStop(1, 'rgba(0,0,0,.68)');
    g.fillStyle = shade;
    g.fillRect(-R * 1.1, -R * 1.1, R * 2.2, R * 2.2);
    const rim = g.createLinearGradient(-R, -R, 0, 0);
    rim.addColorStop(0, 'rgba(255,255,255,.4)');
    rim.addColorStop(1, 'rgba(255,255,255,0)');
    g.strokeStyle = rim;
    g.lineWidth = 3;
    g.stroke(path);
    g.restore();

    g.lineJoin = 'round';
    g.lineWidth = 2.6;
    g.strokeStyle = 'rgba(10,8,14,.85)';
    g.stroke(path);

    return { canvas, hitK: mean * 0.96 };
  }

  return { make };
})();
