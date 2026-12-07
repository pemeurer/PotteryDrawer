/* Geometrie-Helfer für PotteryDrawer: Bézierpfade, Vereinfachung, Flächenerkennung.
   Pfadpunkt: {x, y, ix, iy, ox, oy} – ix/iy = eingehender Griff (relativ), ox/oy = ausgehender Griff (relativ). */
(function () {
  var root = typeof window !== 'undefined' ? window : globalThis;
  root.PD = root.PD || {};
  var G = {};

  function r(n) { return Math.round(n * 1000) / 1000; }
  G.round = r;

  G.pt = function (x, y) { return { x: x, y: y, ix: 0, iy: 0, ox: 0, oy: 0 }; };

  /* Segmente eines Pfades als Liste von [p0, c1, c2, p1] */
  G.segments = function (path) {
    var pts = path.pts, n = pts.length, segs = [];
    var cnt = path.closed ? n : n - 1;
    for (var i = 0; i < cnt; i++) {
      var a = pts[i], b = pts[(i + 1) % n];
      segs.push([
        { x: a.x, y: a.y },
        { x: a.x + a.ox, y: a.y + a.oy },
        { x: b.x + b.ix, y: b.y + b.iy },
        { x: b.x, y: b.y }
      ]);
    }
    return segs;
  };

  G.pathD = function (path) {
    var pts = path.pts, n = pts.length;
    if (!n) return '';
    var d = 'M' + r(pts[0].x) + ' ' + r(pts[0].y);
    var cnt = path.closed ? n : n - 1;
    for (var i = 0; i < cnt; i++) {
      var a = pts[i], b = pts[(i + 1) % n];
      if (!a.ox && !a.oy && !b.ix && !b.iy) d += 'L' + r(b.x) + ' ' + r(b.y);
      else d += 'C' + r(a.x + a.ox) + ' ' + r(a.y + a.oy) + ' ' + r(b.x + b.ix) + ' ' + r(b.y + b.iy) + ' ' + r(b.x) + ' ' + r(b.y);
    }
    if (path.closed) d += 'Z';
    return d;
  };

  G.bez = function (s, t) {
    var u = 1 - t, a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t;
    return { x: a * s[0].x + b * s[1].x + c * s[2].x + d * s[3].x, y: a * s[0].y + b * s[1].y + c * s[2].y + d * s[3].y };
  };

  function isLine(s) {
    return s[0].x === s[1].x && s[0].y === s[1].y && s[2].x === s[3].x && s[2].y === s[3].y;
  }

  /* Pfad als Polylinie */
  G.flatten = function (path, steps) {
    steps = steps || 16;
    var pts = path.pts, out = [];
    if (!pts.length) return out;
    out.push({ x: pts[0].x, y: pts[0].y });
    var segs = G.segments(path);
    for (var i = 0; i < segs.length; i++) {
      var s = segs[i];
      if (isLine(s)) { out.push({ x: s[3].x, y: s[3].y }); continue; }
      for (var k = 1; k <= steps; k++) out.push(G.bez(s, k / steps));
    }
    return out;
  };

  G.polyBBox = function (poly) {
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (var i = 0; i < poly.length; i++) {
      var p = poly[i];
      if (p.x < x0) x0 = p.x; if (p.x > x1) x1 = p.x;
      if (p.y < y0) y0 = p.y; if (p.y > y1) y1 = p.y;
    }
    return { x0: x0, y0: y0, x1: x1, y1: y1 };
  };

  G.unionBBox = function (a, b) {
    if (!a) return b; if (!b) return a;
    return { x0: Math.min(a.x0, b.x0), y0: Math.min(a.y0, b.y0), x1: Math.max(a.x1, b.x1), y1: Math.max(a.y1, b.y1) };
  };

  G.distSeg = function (p, a, b) {
    var dx = b.x - a.x, dy = b.y - a.y, l2 = dx * dx + dy * dy;
    var t = l2 ? ((p.x - a.x) * dx + (p.y - a.y) * dy) / l2 : 0;
    t = Math.max(0, Math.min(1, t));
    var qx = a.x + t * dx, qy = a.y + t * dy;
    return Math.hypot(p.x - qx, p.y - qy);
  };

  /* Nächster Punkt auf dem Pfad: {seg, t, dist, x, y} */
  G.nearest = function (path, p) {
    var segs = G.segments(path), best = { dist: Infinity, seg: -1, t: 0, x: 0, y: 0 };
    for (var i = 0; i < segs.length; i++) {
      var s = segs[i], N = isLine(s) ? 1 : 24, prev = s[0];
      for (var k = 1; k <= N; k++) {
        var q = G.bez(s, k / N);
        var dx = q.x - prev.x, dy = q.y - prev.y, l2 = dx * dx + dy * dy;
        var u = l2 ? ((p.x - prev.x) * dx + (p.y - prev.y) * dy) / l2 : 0;
        u = Math.max(0, Math.min(1, u));
        var x = prev.x + u * dx, y = prev.y + u * dy, d = Math.hypot(p.x - x, p.y - y);
        if (d < best.dist) best = { dist: d, seg: i, t: (k - 1 + u) / N, x: x, y: y };
        prev = q;
      }
    }
    /* Gerade Segmente (entartete Griffe): Position(t) = lerp(a, b, t²(3−2t)). Der gefundene Anteil ist linear,
       insertPoint/bez erwarten aber den Kurvenparameter – Umkehrung der Glättungsfunktion. */
    if (best.seg >= 0 && isLine(segs[best.seg])) best.t = 0.5 - Math.sin(Math.asin(1 - 2 * Math.max(0, Math.min(1, best.t))) / 3);
    return best;
  };

  G.pointInPoly = function (p, poly) {
    var inside = false;
    for (var i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      var a = poly[i], b = poly[j];
      if ((a.y > p.y) !== (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) inside = !inside;
    }
    return inside;
  };

  /* Ankerpunkt in Segment seg bei Parameter t einfügen (de Casteljau) */
  G.insertPoint = function (path, seg, t) {
    var pts = path.pts, n = pts.length, a = pts[seg], b = pts[(seg + 1) % n];
    var p0 = { x: a.x, y: a.y }, p1 = { x: a.x + a.ox, y: a.y + a.oy }, p2 = { x: b.x + b.ix, y: b.y + b.iy }, p3 = { x: b.x, y: b.y };
    function L(u, v) { return { x: u.x + (v.x - u.x) * t, y: u.y + (v.y - u.y) * t }; }
    var q0 = L(p0, p1), q1 = L(p1, p2), q2 = L(p2, p3), r0 = L(q0, q1), r1 = L(q1, q2), m = L(r0, r1);
    var straight = !a.ox && !a.oy && !b.ix && !b.iy;
    var np = G.pt(m.x, m.y);
    if (!straight) {
      a.ox = q0.x - a.x; a.oy = q0.y - a.y;
      b.ix = q2.x - b.x; b.iy = q2.y - b.y;
      np.ix = r0.x - m.x; np.iy = r0.y - m.y; np.ox = r1.x - m.x; np.oy = r1.y - m.y;
    }
    pts.splice(seg + 1, 0, np);
    return seg + 1;
  };

  /* Ramer-Douglas-Peucker */
  G.rdp = function (pts, eps) {
    if (pts.length < 3) return pts.slice();
    var keep = new Uint8Array(pts.length), stack = [[0, pts.length - 1]];
    keep[0] = keep[pts.length - 1] = 1;
    while (stack.length) {
      var se = stack.pop(), s = se[0], e = se[1], md = 0, mi = -1;
      for (var i = s + 1; i < e; i++) {
        var d = G.distSeg(pts[i], pts[s], pts[e]);
        if (d > md) { md = d; mi = i; }
      }
      if (md > eps && mi > 0) { keep[mi] = 1; stack.push([s, mi], [mi, e]); }
    }
    var out = [];
    for (var k = 0; k < pts.length; k++) if (keep[k]) out.push(pts[k]);
    return out;
  };

  /* Polylinie -> glatter Bézierpfad (Catmull-Rom). cornerDeg: Knicke über diesem Winkel bleiben Ecken. */
  G.smooth = function (poly, closed, cornerDeg) {
    var n = poly.length, pts = [];
    var cosLim = Math.cos((cornerDeg == null ? 60 : cornerDeg) * Math.PI / 180);
    for (var i = 0; i < n; i++) {
      var p = poly[i], np = G.pt(p.x, p.y);
      var a = closed ? poly[(i - 1 + n) % n] : poly[i - 1], b = closed ? poly[(i + 1) % n] : poly[i + 1];
      if (a && b) {
        var ax = p.x - a.x, ay = p.y - a.y, bx = b.x - p.x, by = b.y - p.y;
        var la = Math.hypot(ax, ay), lb = Math.hypot(bx, by);
        if (la > 1e-9 && lb > 1e-9) {
          var cos = (ax * bx + ay * by) / (la * lb);
          if (cos > cosLim) {
            var tx = b.x - a.x, ty = b.y - a.y, tl = Math.hypot(tx, ty) || 1;
            tx /= tl; ty /= tl;
            np.ix = -tx * la / 3; np.iy = -ty * la / 3;
            np.ox = tx * lb / 3; np.oy = ty * lb / 3;
          }
        }
      }
      pts.push(np);
    }
    return pts;
  };

  G.ellipsePts = function (cx, cy, rx, ry) {
    var k = 0.5522847498;
    return [
      { x: cx, y: cy - ry, ix: -rx * k, iy: 0, ox: rx * k, oy: 0 },
      { x: cx + rx, y: cy, ix: 0, iy: -ry * k, ox: 0, oy: ry * k },
      { x: cx, y: cy + ry, ix: rx * k, iy: 0, ox: -rx * k, oy: 0 },
      { x: cx - rx, y: cy, ix: 0, iy: ry * k, ox: 0, oy: -ry * k }
    ];
  };

  /* Punkte eines Pfades affin transformieren: f(x,y)->{x,y}; Griffe werden mittransformiert */
  G.mapPath = function (path, f) {
    path.pts.forEach(function (p) {
      var a = f(p.x, p.y), i = f(p.x + p.ix, p.y + p.iy), o = f(p.x + p.ox, p.y + p.oy);
      var hadI = p.ix || p.iy, hadO = p.ox || p.oy;
      p.x = a.x; p.y = a.y;
      p.ix = hadI ? i.x - a.x : 0; p.iy = hadI ? i.y - a.y : 0;
      p.ox = hadO ? o.x - a.x : 0; p.oy = hadO ? o.y - a.y : 0;
    });
  };

  /* Pfadrichtung umkehren (für Spiegelungen egal, aber nützlich) */
  G.reverse = function (path) {
    path.pts.reverse();
    path.pts.forEach(function (p) { var t = p.ix; p.ix = p.ox; p.ox = t; t = p.iy; p.iy = p.oy; p.oy = t; });
  };

  /* Flutfüllung auf einer Wandmaske (1 = Linie). Liefert Maske (1 = gefüllt) oder null, wenn die Fläche offen ist. */
  G.flood = function (wall, w, h, sx, sy) {
    if (sx < 0 || sy < 0 || sx >= w || sy >= h || wall[sy * w + sx]) return null;
    var mask = new Uint8Array(w * h), stack = [sx, sy], open = false, count = 0;
    while (stack.length) {
      var y = stack.pop(), x = stack.pop();
      var i = y * w + x;
      if (mask[i] || wall[i]) continue;
      var xl = x; while (xl > 0 && !wall[y * w + xl - 1] && !mask[y * w + xl - 1]) xl--;
      var xr = x; while (xr < w - 1 && !wall[y * w + xr + 1] && !mask[y * w + xr + 1]) xr++;
      if (xl === 0 || xr === w - 1 || y === 0 || y === h - 1) open = true;
      for (var k = xl; k <= xr; k++) {
        mask[y * w + k] = 1; count++;
        if (y > 0 && !wall[(y - 1) * w + k] && !mask[(y - 1) * w + k]) stack.push(k, y - 1);
        if (y < h - 1 && !wall[(y + 1) * w + k] && !mask[(y + 1) * w + k]) stack.push(k, y + 1);
      }
      if (open) return null;
    }
    return count ? mask : null;
  };

  /* Maske um 1 Pixel ausdehnen (damit die Füllung unter die Linie reicht) */
  G.dilate = function (mask, w, h) {
    var out = new Uint8Array(mask);
    for (var y = 1; y < h - 1; y++) for (var x = 1; x < w - 1; x++) {
      var i = y * w + x;
      if (!mask[i] && (mask[i - 1] || mask[i + 1] || mask[i - w] || mask[i + w])) out[i] = 1;
    }
    return out;
  };

  /* Außenkontur einer Maske als Polygon (Pixelecken-Koordinaten) */
  G.trace = function (mask, w, h) {
    function f(x, y) { return x >= 0 && y >= 0 && x < w && y < h && mask[y * w + x] === 1; }
    var sx = -1, sy = -1;
    outer: for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) if (mask[y * w + x]) { sx = x; sy = y; break outer; }
    if (sx < 0) return [];
    var DX = [1, 0, -1, 0], DY = [0, 1, 0, -1];
    var cx = sx, cy = sy, d = 0, poly = [{ x: cx, y: cy }], guard = 0, max = w * h * 4 + 16;
    for (;;) {
      var L, R;
      if (d === 0) { L = f(cx, cy - 1); R = f(cx, cy); }
      else if (d === 1) { L = f(cx, cy); R = f(cx - 1, cy); }
      else if (d === 2) { L = f(cx - 1, cy); R = f(cx - 1, cy - 1); }
      else { L = f(cx - 1, cy - 1); R = f(cx, cy - 1); }
      var nd = L ? (d + 3) % 4 : (R ? d : (d + 1) % 4);
      if (guard > 0 && cx === sx && cy === sy && nd === 0) break;      // Umlauf geschlossen
      if (nd !== d) { poly.push({ x: cx, y: cy }); d = nd; }
      cx += DX[d]; cy += DY[d];
      if (++guard > max) break;
    }
    return poly;
  };

  root.PD.G = G;
  if (typeof module !== 'undefined') module.exports = root.PD;
})();
