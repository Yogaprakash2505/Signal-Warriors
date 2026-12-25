import { useEffect, useRef } from "react";

// A real 3D lattice tower drawn on a canvas (no 3D library needed).
// - 3 antenna panels: signal, delay and packet loss. Red = that KPI is bad now.
// - Waves come out of each panel. Gaps in the waves = packet loss.
// - Drag (or use the arrow keys) to turn it. It also turns slowly by itself and as you scroll.
// Colours come from CSS variables, so it follows the light / dark theme.

const H = 8.4; // height of the lattice part
const LEVELS = 7;
const half = (y) => 1.7 - (1.7 - 0.48) * (y / H);
const corners = (y) => { const w = half(y); return [[-w, y, -w], [w, y, -w], [w, y, w], [-w, y, w]]; };

function buildLattice() {
  const segs = [];
  for (let i = 0; i < LEVELS; i += 1) {
    const c0 = corners((i / LEVELS) * H);
    const c1 = corners(((i + 1) / LEVELS) * H);
    for (let k = 0; k < 4; k += 1) {
      const n = (k + 1) % 4;
      segs.push([c0[k], c1[k], 2.2]); // leg
      segs.push([c1[k], c1[n], 1.2]); // ring
      segs.push([c0[k], c1[n], 0.8]); // brace
      segs.push([c0[n], c1[k], 0.8]); // brace
      if (i === 0) segs.push([c0[k], c0[n], 1.6]);
    }
  }
  const P = 1.0;
  const plat = [[-P, H, -P], [P, H, -P], [P, H, P], [-P, H, P]];
  for (let k = 0; k < 4; k += 1) segs.push([plat[k], plat[(k + 1) % 4], 1.6]);
  segs.push([[0, H, 0], [0, H + 2.3, 0], 2]); // pole
  segs.push([[-0.25, H + 1.7, 0], [0.25, H + 1.7, 0], 1]);
  return segs;
}
const LATTICE = buildLattice();
const PANEL_ANGLES = [Math.PI / 6, Math.PI / 6 + (2 * Math.PI) / 3, Math.PI / 6 + (4 * Math.PI) / 3];
const DISH_ANGLE = Math.PI * 0.78;

function hash(n) { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); }

function readColors(el) {
  const css = getComputedStyle(el);
  const get = (name, fallback) => css.getPropertyValue(name).trim() || fallback;
  return {
    steel: get("--t-steel", "#33415c"),
    steel2: get("--t-steel-2", "#8a97ad"),
    good: get("--t-good", "#0b8a6c"),
    bad: get("--t-bad", "#c2311d"),
    beacon: get("--t-beacon", "#e11d48"),
    ground: get("--t-ground", "#2f5bd3"),
    panel: get("--t-panel", "#ffffff"),
  };
}

function Tower3D({ name, panels, loss = 0, paused = false, tone = 0 }) {
  const ref = useRef(null);
  const state = useRef({ yaw: tone * 0.9, pitch: 0.28, drag: null, t: tone * 3 });
  const live = useRef({ panels, loss, paused });
  live.current = { panels, loss, paused };

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!ctx) return undefined;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let w = 0; let h = 0; let raf = 0; let visible = false; let colors = readColors(canvas); let frame = 0;
    const s = state.current;

    const resize = () => {
      const box = canvas.getBoundingClientRect();
      w = box.width; h = box.height;
      canvas.width = Math.max(1, Math.round(w * dpr)); canvas.height = Math.max(1, Math.round(h * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    };

    function draw() {
      if (!w || !h) return;
      const { panels: pnl = [], loss: lossNow = 0 } = live.current;
      const box = canvas.getBoundingClientRect();
      const vh = window.innerHeight || 1;
      const p = Math.min(1, Math.max(0, (vh - box.top) / (vh + box.height)));
      const yaw = s.yaw + p * 2.2;
      const cy = Math.cos(yaw); const sy = Math.sin(yaw);
      const cp = Math.cos(s.pitch); const sp = Math.sin(s.pitch);
      const f = Math.min(h * 1.18, w * 1.75);
      const cx = w / 2; const cyy = h * 0.47;
      const proj = ([x, y, z]) => {
        const yy = y - 5.3;
        const x1 = x * cy - z * sy; const z1 = x * sy + z * cy;
        const y2 = yy * cp - z1 * sp; const z2 = yy * sp + z1 * cp;
        const d = 21 + z2;
        return [cx + (x1 * f) / d, cyy - (y2 * f) / d, z2];
      };
      ctx.clearRect(0, 0, w, h);
      ctx.lineCap = "round";

      // coverage rings on the ground, and one pulse ring
      const ringAt = (r, alpha, dash, color) => {
        ctx.beginPath();
        for (let i = 0; i <= 64; i += 1) {
          const a = (i / 64) * Math.PI * 2;
          const [px, py] = proj([Math.cos(a) * r, 0, Math.sin(a) * r]);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }
        ctx.setLineDash(dash); ctx.globalAlpha = alpha; ctx.strokeStyle = color; ctx.lineWidth = 1; ctx.stroke(); ctx.setLineDash([]);
      };
      [2.6, 4.2, 5.8].forEach((r, i) => ringAt(r, 0.28 - i * 0.06, [4, 5], colors.ground));
      const pulse = (s.t * 0.35) % 1;
      ringAt(1.8 + pulse * 4.6, (1 - pulse) * 0.5, [], colors.ground);

      const items = [];
      LATTICE.forEach(([a, b, weight]) => {
        const pa = proj(a); const pb = proj(b);
        items.push({ z: (pa[2] + pb[2]) / 2, draw: (depth) => {
          ctx.beginPath(); ctx.moveTo(pa[0], pa[1]); ctx.lineTo(pb[0], pb[1]);
          ctx.globalAlpha = 0.45 + depth * 0.55; ctx.strokeStyle = weight >= 1.6 ? colors.steel : colors.steel2; ctx.lineWidth = weight * (0.6 + depth * 0.5); ctx.stroke();
        } });
      });

      // antenna panels and their waves
      PANEL_ANGLES.forEach((ang, i) => {
        const info = pnl[i] || {};
        const color = info.bad ? colors.bad : colors.good;
        const c = [Math.cos(ang) * 1.05, H + 0.95, Math.sin(ang) * 1.05];
        const t = [-Math.sin(ang), 0, Math.cos(ang)];
        const quad = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => proj([c[0] + t[0] * 0.3 * u, c[1] + 0.72 * v, c[2] + t[2] * 0.3 * u]));
        const z = quad.reduce((sum, q) => sum + q[2], 0) / 4;
        items.push({ z, draw: (depth) => {
          ctx.beginPath(); quad.forEach(([x, y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath();
          ctx.globalAlpha = 1; ctx.fillStyle = colors.panel; ctx.fill();
          ctx.globalAlpha = 0.35 + depth * 0.5; ctx.fillStyle = color; ctx.fill();
          ctx.globalAlpha = 1; ctx.strokeStyle = color; ctx.lineWidth = 1.4; ctx.stroke();
        } });
        // waves: three arcs moving outwards
        for (let k = 0; k < 3; k += 1) {
          const frac = (s.t * 0.45 + k / 3) % 1;
          const r = 0.5 + frac * 4.2;
          const segsN = 14;
          for (let j = 0; j < segsN; j += 1) {
            if (hash(i * 97 + k * 13 + j + Math.floor(s.t * 0.45 + k / 3) * 7) < lossNow / 18) continue; // lost packets
            const a0 = ang - 0.55 + (j / segsN) * 1.1; const a1 = ang - 0.55 + ((j + 0.8) / segsN) * 1.1;
            const p0 = proj([c[0] + Math.cos(a0) * r, c[1], c[2] + Math.sin(a0) * r]);
            const p1 = proj([c[0] + Math.cos(a1) * r, c[1], c[2] + Math.sin(a1) * r]);
            items.push({ z: (p0[2] + p1[2]) / 2 - 0.01, draw: () => {
              ctx.beginPath(); ctx.moveTo(p0[0], p0[1]); ctx.lineTo(p1[0], p1[1]);
              ctx.globalAlpha = (1 - frac) * 0.9; ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.stroke();
            } });
          }
        }
      });

      // microwave dish
      const dc = [Math.cos(DISH_ANGLE) * (half(6.2) + 0.25), 6.2, Math.sin(DISH_ANGLE) * (half(6.2) + 0.25)];
      const dt = [-Math.sin(DISH_ANGLE), 0, Math.cos(DISH_ANGLE)];
      const disc = Array.from({ length: 20 }, (_, i) => {
        const a = (i / 20) * Math.PI * 2;
        return proj([dc[0] + dt[0] * Math.cos(a) * 0.42, dc[1] + Math.sin(a) * 0.42, dc[2] + dt[2] * Math.cos(a) * 0.42]);
      });
      items.push({ z: proj(dc)[2], draw: (depth) => {
        ctx.beginPath(); disc.forEach(([x, y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath();
        ctx.globalAlpha = 1; ctx.fillStyle = colors.panel; ctx.fill();
        ctx.globalAlpha = 0.5 + depth * 0.5; ctx.strokeStyle = colors.steel; ctx.lineWidth = 1.4; ctx.stroke();
      } });

      const zs = items.map((it) => it.z);
      const zmin = Math.min(...zs); const zmax = Math.max(...zs);
      items.sort((a, b) => b.z - a.z).forEach((it) => it.draw(1 - (it.z - zmin) / (zmax - zmin || 1)));

      // blinking beacon on top
      const [bx, by] = proj([0, H + 2.3, 0]);
      const blink = 0.5 + 0.5 * Math.sin(s.t * 4);
      ctx.globalAlpha = 0.25 * blink; ctx.fillStyle = colors.beacon;
      ctx.beginPath(); ctx.arc(bx, by, 11, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 0.6 + 0.4 * blink; ctx.beginPath(); ctx.arc(bx, by, 3.6, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 1;
    }

    const loop = () => {
      frame += 1;
      if (frame % 30 === 0) colors = readColors(canvas);
      if (!live.current.paused) {
        s.t += 1 / 60;
        if (!s.drag) s.yaw += 0.0035;
      }
      draw();
      raf = requestAnimationFrame(loop);
    };
    const start = () => { if (!raf && visible) raf = requestAnimationFrame(loop); };
    const stop = () => { cancelAnimationFrame(raf); raf = 0; };

    const onDown = (event) => { s.drag = { x: event.clientX, y: event.clientY }; canvas.setPointerCapture(event.pointerId); };
    const onMove = (event) => {
      if (!s.drag) return;
      s.yaw += (event.clientX - s.drag.x) * 0.012;
      s.pitch = Math.min(0.75, Math.max(-0.1, s.pitch + (event.clientY - s.drag.y) * 0.004));
      s.drag = { x: event.clientX, y: event.clientY };
      if (!raf) draw();
    };
    const onUp = () => { s.drag = null; };
    const onKey = (event) => {
      if (event.key === "ArrowLeft") s.yaw -= 0.2;
      else if (event.key === "ArrowRight") s.yaw += 0.2;
      else if (event.key === "ArrowUp") s.pitch = Math.max(-0.1, s.pitch - 0.08);
      else if (event.key === "ArrowDown") s.pitch = Math.min(0.75, s.pitch + 0.08);
      else return;
      event.preventDefault();
      if (!raf) draw();
    };
    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("pointercancel", onUp);
    canvas.addEventListener("keydown", onKey);
    const ro = new ResizeObserver(resize); ro.observe(canvas);
    const io = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) start(); else stop(); });
    io.observe(canvas);
    resize();
    return () => {
      stop(); ro.disconnect(); io.disconnect();
      canvas.removeEventListener("pointerdown", onDown); canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp); canvas.removeEventListener("pointercancel", onUp);
      canvas.removeEventListener("keydown", onKey);
    };
  }, []);

  const badList = (panels || []).filter((pn) => pn.bad).map((pn) => pn.label.toLowerCase());
  return (
    <canvas
      ref={ref}
      className="tower3d"
      tabIndex={0}
      role="img"
      aria-label={`${name} in 3D. ${badList.length ? `Red antennas: ${badList.join(", ")}.` : "All antennas green."} Drag or use the arrow keys to turn it.`}
    />
  );
}

export { Tower3D };
