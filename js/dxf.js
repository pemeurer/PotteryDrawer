/* DXF-Austausch für PotteryDrawer: Schreiben (build) und tolerantes Lesen (parse) von ASCII-DXF.
   © 2026 Peter Meurer – GNU GPL v3
   Koordinaten in mm, Y nach unten wie in der App; gegen DXFs Y-nach-oben wird beim Lesen
   und Schreiben gespiegelt. Pfadpunkt: {x, y, ix, iy, ox, oy} – ix/iy = eingehender Griff
   (relativ), ox/oy = ausgehender Griff (relativ).
   build(data) -> DXF-Text (AC1015 / AutoCAD 2000, ASCII, Nicht-ASCII als \U+XXXX).
   parse(text) -> {paths: [...], texts: [...], skipped: [...]}.
   Die Python-Fassung native/scherben/dxf.py erzeugt byteidentische build()-Ausgabe. */
(function () {
  var root = typeof window !== 'undefined' ? window : globalThis;
  root.PD = root.PD || {};

  var KAPPA = 0.5522847498;
  var LWEIGHTS = [0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90,
    100, 106, 120, 140, 158, 200, 211];

  /* Zahl mit bis zu 6 Nachkommastellen, Nullen am Ende entfernt.
     Ganzzahlbasiert (floor(x*1e6+0.5)), damit Python und JS bei Rundungs-
     Grenzfällen byteidentisch bleiben; Betrag auf 1e9 begrenzt. */
  function fmt(x) {
    x = Number(x);
    if (!isFinite(x)) x = 0;
    if (x > 1e9) x = 1e9;
    if (x < -1e9) x = -1e9;
    var neg = x < 0;
    var n = Math.floor(Math.abs(x) * 1e6 + 0.5);
    var s = String(n);
    while (s.length < 7) s = '0' + s;
    var ip = s.slice(0, s.length - 6);
    var fp = s.slice(s.length - 6).replace(/0+$/, '');
    s = fp ? ip + '.' + fp : ip;
    if (neg && s !== '0') s = '-' + s;
    return s;
  }

  function pad4(n) {
    var h = n.toString(16).toUpperCase();
    while (h.length < 4) h = '0' + h;
    return h;
  }

  /* Nicht-ASCII-Zeichen als \U+XXXX maskieren (ASCII-DXF). */
  function esc(s) {
    s = String(s);
    var out = [];
    for (var i = 0; i < s.length; i++) {
      var o = s.charCodeAt(i);
      var ch = s[i];
      if ((o >= 32 && o <= 126) || ch === '\t') out.push(ch);
      else if (ch === '\n') out.push('\\P');
      else out.push('\\U+' + pad4(o));
    }
    return out.join('');
  }

  function newPt(x, y) { return { x: x, y: y, ix: 0, iy: 0, ox: 0, oy: 0 }; }

  function num(v, dflt) {
    var f = parseFloat(v);
    return isFinite(f) ? f : (dflt === undefined ? 0 : dflt);
  }

  /* Endliche Zahl erzwingen (NaN/Infinity/Müll -> 0). */
  function fin(v) {
    var f = Number(v);
    return isFinite(f) ? f : 0;
  }

  /* ---------------------------------------------------------------- build ---- */

  function flipPath(path) {
    var pts = [];
    var src = path.pts || [];
    for (var i = 0; i < src.length; i++) {
      var p = src[i];
      var q = newPt(fin(p.x), -fin(p.y));
      q.ix = fin(p.ix);
      q.iy = -fin(p.iy);
      q.ox = fin(p.ox);
      q.oy = -fin(p.oy);
      pts.push(q);
    }
    return pts;
  }

  function isPoly(pts, closed) {
    for (var i = 0; i < pts.length; i++) {
      var p = pts[i];
      if (p.ox || p.oy) { if (closed || i < pts.length - 1) return false; }
      if (p.ix || p.iy) { if (closed || i > 0) return false; }
    }
    return true;
  }

  function lwCode(widthPt) {
    var mm100 = Number(widthPt) * 0.3527777778 * 100.0;
    var best = LWEIGHTS[0];
    var bd = Math.abs(mm100 - best);
    for (var i = 0; i < LWEIGHTS.length; i++) {
      var d = Math.abs(mm100 - LWEIGHTS[i]);
      if (d < bd) { bd = d; best = LWEIGHTS[i]; }
    }
    return best;
  }

  /* Erzeugt einen DXF-AC1015-Text aus {units, paths, texts} (App-Koordinaten, Y nach unten). */
  function build(data) {
    var pathsIn = data.paths || [];
    var textsIn = data.texts || [];
    var paths = [];
    var i, j;
    for (i = 0; i < pathsIn.length; i++) {
      var pp = pathsIn[i];
      paths.push({
        pts: flipPath(pp),
        closed: !!pp.closed,
        layer: String(pp.layer || '0'),
        dashed: !!pp.dashed,
        width_pt: fin(pp.width_pt)
      });
    }
    var texts = [];
    for (i = 0; i < textsIn.length; i++) {
      var tt = textsIn[i];
      var tsize = fin(tt.size_mm);
      if (!(tsize > 0)) tsize = 2.5;
      texts.push({
        x: fin(tt.x),
        y: -fin(tt.y),
        text: String(tt.text || ''),
        size_mm: tsize,
        rot_deg: -fin(tt.rot_deg),
        layer: String(tt.layer || '0')
      });
    }

    /* Layer in Reihenfolge des ersten Auftretens, '0' immer zuerst */
    var layers = ['0'];
    var dashedLayers = {};
    for (i = 0; i < paths.length; i++) {
      if (layers.indexOf(paths[i].layer) < 0) layers.push(paths[i].layer);
      if (paths[i].dashed) dashedLayers[paths[i].layer] = true;
    }
    for (i = 0; i < texts.length; i++) {
      if (layers.indexOf(texts[i].layer) < 0) layers.push(texts[i].layer);
    }

    /* Ausdehnung */
    var has = false, x0 = 0, y0 = 0, x1 = 0, y1 = 0;
    function ext(x, y) {
      if (!has) { has = true; x0 = x1 = x; y0 = y1 = y; }
      else {
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      }
    }
    for (i = 0; i < paths.length; i++) {
      for (j = 0; j < paths[i].pts.length; j++) {
        var q = paths[i].pts[j];
        ext(q.x, q.y);
        ext(q.x + q.ix, q.y + q.iy);
        ext(q.x + q.ox, q.y + q.oy);
      }
    }
    for (i = 0; i < texts.length; i++) ext(texts[i].x, texts[i].y);

    var body = [];
    var hc = 0x2F; /* Handle-Zähler; feste Handles 1..0x2F für Tabellen reserviert */
    function g(code, val) {
      body.push(String(code));
      body.push(typeof val === 'string' ? val : String(val));
    }
    function gh() { hc += 1; return hc.toString(16).toUpperCase(); }

    /* TABLES */
    g(0, 'SECTION');
    g(2, 'TABLES');
    g(0, 'TABLE'); g(2, 'VPORT'); g(5, '8'); g(100, 'AcDbSymbolTable'); g(70, 1);
    g(0, 'VPORT'); g(5, '29'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbViewportTableRecord'); g(2, '*Active'); g(70, 0);
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'LTYPE'); g(5, '5'); g(100, 'AcDbSymbolTable'); g(70, 4);
    g(0, 'LTYPE'); g(5, '14'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'ByBlock'); g(70, 0); g(3, '');
    g(72, 65); g(73, 0); g(40, '0');
    g(0, 'LTYPE'); g(5, '15'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'ByLayer'); g(70, 0); g(3, '');
    g(72, 65); g(73, 0); g(40, '0');
    g(0, 'LTYPE'); g(5, '16'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'CONTINUOUS'); g(70, 0);
    g(3, 'Solid line'); g(72, 65); g(73, 0); g(40, '0');
    g(0, 'LTYPE'); g(5, '17'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'DASHED'); g(70, 0);
    g(3, 'Gestrichelt __ __ __'); g(72, 65); g(73, 2); g(40, '3');
    g(49, '2'); g(74, 0); g(49, '-1'); g(74, 0);
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'LAYER'); g(5, '2'); g(100, 'AcDbSymbolTable');
    g(70, layers.length);
    for (i = 0; i < layers.length; i++) {
      g(0, 'LAYER'); g(5, gh()); g(100, 'AcDbSymbolTableRecord');
      g(100, 'AcDbLayerTableRecord'); g(2, esc(layers[i])); g(70, 0); g(62, 7);
      g(6, dashedLayers[layers[i]] ? 'DASHED' : 'CONTINUOUS');
      g(370, -3); g(390, 'F');
    }
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'STYLE'); g(5, '3'); g(100, 'AcDbSymbolTable'); g(70, 1);
    g(0, 'STYLE'); g(5, '11'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbTextStyleTableRecord'); g(2, 'Standard'); g(70, 0); g(40, '0');
    g(41, '1'); g(50, '0'); g(71, 0); g(42, '2.5'); g(3, 'txt'); g(4, '');
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'VIEW'); g(5, '6'); g(100, 'AcDbSymbolTable'); g(70, 0);
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'UCS'); g(5, '7'); g(100, 'AcDbSymbolTable'); g(70, 0);
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'APPID'); g(5, '9'); g(100, 'AcDbSymbolTable'); g(70, 1);
    g(0, 'APPID'); g(5, '12'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbRegAppTableRecord'); g(2, 'ACAD'); g(70, 0);
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'DIMSTYLE'); g(5, 'A'); g(100, 'AcDbSymbolTable');
    g(70, 1); g(100, 'AcDbDimStyleTable'); g(71, 1);
    g(0, 'DIMSTYLE'); g(105, '13'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbDimStyleTableRecord'); g(2, 'Standard'); g(70, 0);
    g(0, 'ENDTAB');
    g(0, 'TABLE'); g(2, 'BLOCK_RECORD'); g(5, '1'); g(100, 'AcDbSymbolTable');
    g(70, 2);
    g(0, 'BLOCK_RECORD'); g(5, '1F'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbBlockTableRecord'); g(2, '*Model_Space');
    g(0, 'BLOCK_RECORD'); g(5, '1B'); g(100, 'AcDbSymbolTableRecord');
    g(100, 'AcDbBlockTableRecord'); g(2, '*Paper_Space');
    g(0, 'ENDTAB');
    g(0, 'ENDSEC');

    /* BLOCKS (nur die Pflicht-Blöcke) */
    g(0, 'SECTION');
    g(2, 'BLOCKS');
    g(0, 'BLOCK'); g(5, gh()); g(100, 'AcDbEntity'); g(8, '0');
    g(100, 'AcDbBlockBegin'); g(2, '*Model_Space'); g(70, 0);
    g(10, '0'); g(20, '0'); g(30, '0'); g(3, '*Model_Space'); g(1, '');
    g(0, 'ENDBLK'); g(5, gh()); g(100, 'AcDbEntity'); g(8, '0');
    g(100, 'AcDbBlockEnd');
    g(0, 'BLOCK'); g(5, gh()); g(100, 'AcDbEntity'); g(67, 1); g(8, '0');
    g(100, 'AcDbBlockBegin'); g(2, '*Paper_Space'); g(70, 0);
    g(10, '0'); g(20, '0'); g(30, '0'); g(3, '*Paper_Space'); g(1, '');
    g(0, 'ENDBLK'); g(5, gh()); g(100, 'AcDbEntity'); g(67, 1); g(8, '0');
    g(100, 'AcDbBlockEnd');
    g(0, 'ENDSEC');

    /* ENTITIES */
    g(0, 'SECTION');
    g(2, 'ENTITIES');
    for (i = 0; i < paths.length; i++) {
      var p = paths[i];
      var pts = p.pts;
      if (!pts.length) continue;
      if (isPoly(pts, p.closed)) {
        g(0, 'LWPOLYLINE'); g(5, gh()); g(100, 'AcDbEntity');
        g(8, esc(p.layer));
        g(6, p.dashed ? 'DASHED' : 'CONTINUOUS');
        if (p.width_pt > 0) g(370, lwCode(p.width_pt));
        g(100, 'AcDbPolyline'); g(90, pts.length);
        g(70, p.closed ? 1 : 0); g(43, '0');
        for (j = 0; j < pts.length; j++) {
          g(10, fmt(pts[j].x)); g(20, fmt(pts[j].y));
        }
      } else {
        /* Kubische Bézierkette als SPLINE (Knoten mit innerer Vielfachheit 3) */
        var segs = pts.length - 1 + (p.closed ? 1 : 0);
        var ctrl = [];
        for (j = 0; j < segs; j++) {
          var a = pts[j];
          var b = pts[(j + 1) % pts.length];
          if (j === 0) ctrl.push([a.x, a.y]);
          ctrl.push([a.x + a.ox, a.y + a.oy]);
          ctrl.push([b.x + b.ix, b.y + b.iy]);
          ctrl.push([b.x, b.y]);
        }
        var knots = [];
        for (j = 0; j <= segs; j++) {
          var m = (j === 0 || j === segs) ? 4 : 3;
          for (var r = 0; r < m; r++) knots.push(j);
        }
        g(0, 'SPLINE'); g(5, gh()); g(100, 'AcDbEntity');
        g(8, esc(p.layer));
        g(6, p.dashed ? 'DASHED' : 'CONTINUOUS');
        if (p.width_pt > 0) g(370, lwCode(p.width_pt));
        g(100, 'AcDbSpline'); g(70, 8); g(71, 3);
        g(72, knots.length); g(73, ctrl.length); g(74, 0);
        for (j = 0; j < knots.length; j++) g(40, fmt(knots[j]));
        for (j = 0; j < ctrl.length; j++) {
          g(10, fmt(ctrl[j][0])); g(20, fmt(ctrl[j][1])); g(30, '0');
        }
      }
    }
    for (i = 0; i < texts.length; i++) {
      var t = texts[i];
      g(0, 'TEXT'); g(5, gh()); g(100, 'AcDbEntity'); g(8, esc(t.layer));
      g(100, 'AcDbText'); g(10, fmt(t.x)); g(20, fmt(t.y));
      g(30, '0'); g(40, fmt(t.size_mm)); g(1, esc(t.text));
      g(50, fmt(t.rot_deg)); g(7, 'Standard'); g(100, 'AcDbText');
    }
    g(0, 'ENDSEC');

    /* OBJECTS */
    g(0, 'SECTION');
    g(2, 'OBJECTS');
    g(0, 'DICTIONARY'); g(5, 'C'); g(100, 'AcDbDictionary'); g(281, 1);
    g(3, 'ACAD_GROUP'); g(350, 'D');
    g(0, 'DICTIONARY'); g(5, 'D'); g(102, '{ACAD_REACTORS'); g(330, 'C');
    g(102, '}'); g(100, 'AcDbDictionary'); g(281, 1);
    g(0, 'ENDSEC');
    g(0, 'EOF');

    var head = [];
    function h(code, val) {
      head.push(String(code));
      head.push(typeof val === 'string' ? val : String(val));
    }
    h(0, 'SECTION'); h(2, 'HEADER');
    h(9, '$ACADVER'); h(1, 'AC1015');
    h(9, '$DWGCODEPAGE'); h(3, 'ANSI_1252');
    h(9, '$INSUNITS'); h(70, 4);
    h(9, '$EXTMIN'); h(10, fmt(x0)); h(20, fmt(y0)); h(30, '0');
    h(9, '$EXTMAX'); h(10, fmt(x1)); h(20, fmt(y1)); h(30, '0');
    h(9, '$HANDSEED'); h(5, (hc + 1).toString(16).toUpperCase());
    h(0, 'ENDSEC');

    return head.concat(body).join('\n') + '\n';
  }

  /* ---------------------------------------------------------------- parse ---- */

  /* \U+XXXX und %%-Codes dekodieren. */
  function decodeText(s) {
    var out = [];
    var i = 0;
    var n = s.length;
    while (i < n) {
      if (s[i] === '\\' && i + 6 < n && (s[i + 1] === 'U' || s[i + 1] === 'u') && s[i + 2] === '+') {
        var hx = s.slice(i + 3, i + 7);
        if (/^[0-9a-fA-F]{4}$/.test(hx)) {
          out.push(String.fromCharCode(parseInt(hx, 16)));
          i += 7;
          continue;
        }
      }
      if (s[i] === '\\' && i + 1 < n && s[i + 1] === 'P') {
        out.push('\n');
        i += 2;
        continue;
      }
      if (s[i] === '%' && i + 2 < n && s[i + 1] === '%') {
        var c = s[i + 2].toLowerCase();
        if (c === 'd') { out.push('°'); i += 3; continue; }
        if (c === 'p') { out.push('±'); i += 3; continue; }
        if (c === 'c') { out.push('Ø'); i += 3; continue; }
        if (c === 'u' || c === 'o') { i += 3; continue; }
        if (c === '%') { out.push('%'); i += 3; continue; }
      }
      out.push(s[i]);
      i += 1;
    }
    return out.join('');
  }

  /* MTEXT-Formatierungscodes entfernen: \P -> Zeilenumbruch, {...}, \f...; usw. */
  function stripMtext(s) {
    var out = [];
    var i = 0;
    var n = s.length;
    while (i < n) {
      var c = s[i];
      if (c === '{' || c === '}') { i += 1; continue; }
      if (c !== '\\') { out.push(c); i += 1; continue; }
      if (i + 1 >= n) { i += 1; continue; }
      var d = s[i + 1];
      if (d === '\\' || d === '{' || d === '}') { out.push(d); i += 2; continue; }
      if (d === 'P' || d === 'N') { out.push('\n'); i += 2; continue; }
      if (d === '~') { out.push(' '); i += 2; continue; }
      if ('LlOoKkX'.indexOf(d) >= 0) { i += 2; continue; }
      if (d === 'S') {
        var j = i + 2;
        while (j < n && s[j] !== ';') j += 1;
        var frac = s.slice(i + 2, j);
        frac = frac.split('^').join('/').split('#').join('/');
        out.push(frac.split(' ').join(''));
        i = j + 1;
        continue;
      }
      if ('fFHhWwCcTtQqAp'.indexOf(d) >= 0) {
        var j2 = i + 2;
        while (j2 < n && s[j2] !== ';') j2 += 1;
        i = j2 + 1;
        continue;
      }
      if (d === 'U' && i + 2 < n && s[i + 2] === '+') { out.push(s[i]); out.push(d); i += 2; continue; }
      i += 2;
    }
    return out.join('');
  }

  function tagsOf(text) {
    var lines = text.split('\n');
    var tags = [];
    var i = 0;
    while (i + 1 < lines.length) {
      var c = lines[i].trim();
      if (!/^-?\d+$/.test(c)) { i += 1; continue; }
      var code = parseInt(c, 10);
      if (code === 999) { i += 2; continue; } /* Kommentar überspringen */
      var v = lines[i + 1];
      if (v.slice(-1) === '\r') v = v.slice(0, -1);
      tags.push([code, v.trim()]);
      i += 2;
    }
    return tags;
  }

  /* Zerlegt eine Tag-Liste in Entities; POLYLINE schluckt VERTEX/SEQEND. */
  function splitEntities(tags) {
    var ents = [];
    var i = 0;
    var n = tags.length;
    while (i < n) {
      if (tags[i][0] !== 0) { i += 1; continue; }
      var etype = tags[i][1].toUpperCase();
      var j = i + 1;
      while (j < n && tags[j][0] !== 0) j += 1;
      var ent = [etype, tags.slice(i + 1, j)];
      i = j;
      if (etype === 'POLYLINE') {
        var verts = [];
        while (i < n && tags[i][0] === 0 && tags[i][1].toUpperCase() === 'VERTEX') {
          j = i + 1;
          while (j < n && tags[j][0] !== 0) j += 1;
          verts.push(tags.slice(i + 1, j));
          i = j;
        }
        if (i < n && tags[i][0] === 0 && tags[i][1].toUpperCase() === 'SEQEND') {
          j = i + 1;
          while (j < n && tags[j][0] !== 0) j += 1;
          i = j;
        }
        ent.push(verts);
      }
      ents.push(ent);
    }
    return ents;
  }

  function tagval(tags, code, dflt) {
    for (var i = 0; i < tags.length; i++) {
      if (tags[i][0] === code) return tags[i][1];
    }
    return dflt === undefined ? null : dflt;
  }

  function tagnum(tags, code, dflt) {
    var v = tagval(tags, code, null);
    if (v === null) return dflt === undefined ? 0 : dflt;
    return num(v, dflt === undefined ? 0 : dflt);
  }

  /* Bogen der Parametrisierung c + cos(t)*M + sin(t)*N als Bézierkette (Punkte mit Griffen). */
  function ellChain(cx, cy, mx, my, nx, ny, t1, t2) {
    var total = t2 - t1;
    var nseg = Math.ceil(Math.abs(total) / (Math.PI / 2) - 1e-9);
    if (nseg < 1) nseg = 1;
    var dt = total / nseg;
    var alpha = 4 / 3 * Math.tan(dt / 4);
    var pts = [];
    for (var i = 0; i <= nseg; i++) {
      var t = t1 + dt * i;
      var ct = Math.cos(t);
      var st = Math.sin(t);
      var px = cx + ct * mx + st * nx;
      var py = cy + ct * my + st * ny;
      var dxp = -st * mx + ct * nx;
      var dyp = -st * my + ct * ny;
      var q = newPt(px, py);
      if (i > 0) { q.ix = -alpha * dxp; q.iy = -alpha * dyp; }
      if (i < nseg) { q.ox = alpha * dxp; q.oy = alpha * dyp; }
      pts.push(q);
    }
    return pts;
  }

  /* Bulge-Segment (Kreisbogen) als Bézierkette von (x1,y1) nach (x2,y2). */
  function bulgeChain(x1, y1, x2, y2, b) {
    var theta = 4 * Math.atan(b);
    var dx = x2 - x1;
    var dy = y2 - y1;
    var d = Math.sqrt(dx * dx + dy * dy);
    if (d < 1e-12 || Math.abs(theta) < 1e-12) {
      return [newPt(x1, y1), newPt(x2, y2)];
    }
    var r = d / (2 * Math.sin(theta / 2));
    var h = d / (2 * Math.tan(theta / 2));
    var mxp = (x1 + x2) / 2;
    var myp = (y1 + y2) / 2;
    var ux = -dy / d;
    var uy = dx / d;
    var cx = mxp + ux * h;
    var cy = myp + uy * h;
    var a1 = Math.atan2(y1 - cy, x1 - cx);
    var rr = Math.abs(r);
    var pts = ellChain(cx, cy, rr, 0, 0, rr, a1, a1 + theta);
    pts[0].x = x1; pts[0].y = y1;
    pts[pts.length - 1].x = x2; pts[pts.length - 1].y = y2;
    return pts;
  }

  /* verts: Liste [x, y, bulge]. Ergebnis: Pfad-Punktliste mit Bögen als Béziers. */
  function polyPath(verts, closed) {
    var n = verts.length;
    if (n === 0) return [];
    var pts = [newPt(verts[0][0], verts[0][1])];
    var segs = n - 1 + (closed ? 1 : 0);
    for (var i = 0; i < segs; i++) {
      var x1 = verts[i][0], y1 = verts[i][1], b = verts[i][2];
      var x2 = verts[(i + 1) % n][0], y2 = verts[(i + 1) % n][1];
      var last = pts[pts.length - 1];
      var endq;
      if (b) {
        var chain = bulgeChain(x1, y1, x2, y2, b);
        last.ox = chain[0].ox;
        last.oy = chain[0].oy;
        for (var k = 1; k < chain.length - 1; k++) pts.push(chain[k]);
        endq = chain[chain.length - 1];
      } else {
        endq = newPt(x2, y2);
      }
      if (closed && i === segs - 1) {
        pts[0].ix = endq.ix;
        pts[0].iy = endq.iy;
      } else {
        pts.push(endq);
      }
    }
    return pts;
  }

  /* ----- B-Spline -> Bézier ---------------------------------------------- */

  /* Größter Index k mit U[k] <= u (letztes Auftreten). */
  function findSpan(U, u) {
    var k = U.length - 1;
    while (k > 0 && U[k] > u) k -= 1;
    while (k + 1 < U.length && U[k + 1] <= u) k += 1;
    return k;
  }

  function insertKnot(U, P, p, u) {
    var k = findSpan(U, u);
    if (k > P.length - 1) k = P.length - 1;
    var Q = [];
    for (var i = 0; i <= P.length; i++) {
      if (i <= k - p) Q.push(P[i]);
      else if (i > k) Q.push(P[i - 1]);
      else {
        var den = U[i + p] - U[i];
        var a = Math.abs(den) > 1e-15 ? (u - U[i]) / den : 0;
        Q.push([a * P[i][0] + (1 - a) * P[i - 1][0],
          a * P[i][1] + (1 - a) * P[i - 1][1]]);
      }
    }
    var U2 = U.slice(0, k + 1).concat([u], U.slice(k + 1));
    return [U2, Q];
  }

  /* Nicht-rationale B-Spline (Grad 2 oder 3) in kubische Bézier-Segmente wandeln (Knoteneinfügung). */
  function bsplineBeziers(U, P, p) {
    U = U.slice();
    P = P.map(function (q) { return [Number(q[0]), Number(q[1])]; });
    var a = U[p];
    var b = U[P.length];
    var eps = 1e-9 * Math.max(1, Math.abs(b - a));
    var changed = true;
    var dist, u, i, j, m;
    while (changed) {
      changed = false;
      dist = [];
      for (i = 0; i < U.length; i++) {
        u = U[i];
        if (u < a - eps || u > b + eps) continue;
        if (!dist.length || Math.abs(u - dist[dist.length - 1]) > eps) dist.push(u);
      }
      for (i = 0; i < dist.length; i++) {
        u = dist[i];
        m = 0;
        for (j = 0; j < U.length; j++) if (Math.abs(U[j] - u) <= eps) m += 1;
        if (m < p) {
          var res = insertKnot(U, P, p, u);
          U = res[0];
          P = res[1];
          changed = true;
          break;
        }
      }
    }
    dist = [];
    for (i = 0; i < U.length; i++) {
      u = U[i];
      if (u < a - eps || u > b + eps) continue;
      if (!dist.length || Math.abs(u - dist[dist.length - 1]) > eps) dist.push(u);
    }
    var segs = [];
    for (j = 0; j < dist.length - 1; j++) {
      var t0 = dist[j];
      i = findSpan(U, t0);
      var ctrl = P.slice(i - p, i + 1);
      if (ctrl.length < p + 1) continue;
      if (p === 2) {
        var q0 = ctrl[0], q1 = ctrl[1], q2 = ctrl[2];
        var c1 = [q0[0] + 2 / 3 * (q1[0] - q0[0]), q0[1] + 2 / 3 * (q1[1] - q0[1])];
        var c2 = [q2[0] + 2 / 3 * (q1[0] - q2[0]), q2[1] + 2 / 3 * (q1[1] - q2[1])];
        segs.push([q0, c1, c2, q2]);
      } else {
        segs.push(ctrl);
      }
    }
    return segs;
  }

  /* Kubische Bézier-Segmente zu Pfad-Punktliste; erkennt geschlossene Ketten. */
  function beziersToPath(segs) {
    if (!segs.length) return { pts: [], closed: false };
    var pts = [newPt(segs[0][0][0], segs[0][0][1])];
    for (var i = 0; i < segs.length; i++) {
      var s = segs[i];
      var last = pts[pts.length - 1];
      last.ox = s[1][0] - s[0][0];
      last.oy = s[1][1] - s[0][1];
      var q = newPt(s[3][0], s[3][1]);
      q.ix = s[2][0] - s[3][0];
      q.iy = s[2][1] - s[3][1];
      pts.push(q);
    }
    var closed = false;
    if (pts.length > 2) {
      var f = pts[0];
      var l = pts[pts.length - 1];
      if (Math.sqrt((f.x - l.x) * (f.x - l.x) + (f.y - l.y) * (f.y - l.y)) < 1e-7) {
        f.ix = l.ix;
        f.iy = l.iy;
        pts.pop();
        closed = true;
      }
    }
    return { pts: pts, closed: closed };
  }

  /* Rationale/allgemeine B-Spline-Auswertung (de Boor, homogen). */
  function deboor(U, P, W, p, u) {
    var k = findSpan(U, u);
    if (k > P.length - 1 + p) k = P.length - 1 + p;
    if (k < p) k = p;
    if (k > P.length - 1) k = P.length - 1;
    var d = [];
    for (var j = 0; j <= p; j++) {
      var idx = k - p + j;
      if (idx < 0) idx = 0;
      if (idx > P.length - 1) idx = P.length - 1;
      var w = W ? W[idx] : 1;
      d.push([P[idx][0] * w, P[idx][1] * w, w]);
    }
    for (var r = 1; r <= p; r++) {
      for (j = p; j >= r; j--) {
        var i = k - p + j;
        var den = U[i + p - r + 1] - U[i];
        var a = Math.abs(den) > 1e-15 ? (u - U[i]) / den : 0;
        for (var c = 0; c < 3; c++) d[j][c] = (1 - a) * d[j - 1][c] + a * d[j][c];
      }
    }
    var wq = d[p][2];
    if (Math.abs(wq) < 1e-15) wq = 1;
    return [d[p][0] / wq, d[p][1] / wq];
  }

  function sampleSpline(U, P, W, p) {
    var a = U[p];
    var b = U[P.length];
    var eps = 1e-9 * Math.max(1, Math.abs(b - a));
    var dist = [];
    for (var i = 0; i < U.length; i++) {
      var u = U[i];
      if (u < a - eps || u > b + eps) continue;
      if (!dist.length || Math.abs(u - dist[dist.length - 1]) > eps) dist.push(u);
    }
    var pts = [];
    for (var j = 0; j < dist.length - 1; j++) {
      var t0 = dist[j];
      var t1 = dist[j + 1];
      for (var k = 0; k < 32; k++) {
        if (j > 0 && k === 0) continue;
        var uu = t0 + (t1 - t0) * k / 31;
        var xy = deboor(U, P, W, p, uu);
        pts.push(newPt(xy[0], xy[1]));
      }
    }
    return pts;
  }

  /* Natürliche kubische Interpolation durch Fit-Punkte -> Bézierkette (bestmögliche Näherung). */
  function interpFit(fit) {
    var n = fit.length - 1;
    if (n <= 0) return fit.map(function (q) { return newPt(q[0], q[1]); });
    if (n === 1) return [newPt(fit[0][0], fit[0][1]), newPt(fit[1][0], fit[1][1])];
    function solve(K) {
      var a = new Array(n).fill(0);
      var b = new Array(n).fill(0);
      var c = new Array(n).fill(0);
      var r = new Array(n).fill(0);
      a[0] = 0; b[0] = 2; c[0] = 1; r[0] = K[0] + 2 * K[1];
      for (var i = 1; i < n - 1; i++) {
        a[i] = 1; b[i] = 4; c[i] = 1;
        r[i] = 4 * K[i] + 2 * K[i + 1];
      }
      a[n - 1] = 2; b[n - 1] = 7; c[n - 1] = 0;
      r[n - 1] = 8 * K[n - 1] + K[n];
      for (i = 1; i < n; i++) {
        var m = a[i] / b[i - 1];
        b[i] = b[i] - m * c[i - 1];
        r[i] = r[i] - m * r[i - 1];
      }
      var x = new Array(n).fill(0);
      x[n - 1] = r[n - 1] / b[n - 1];
      for (i = n - 2; i >= 0; i--) x[i] = (r[i] - c[i] * x[i + 1]) / b[i];
      return x;
    }
    var kx = fit.map(function (q) { return q[0]; });
    var ky = fit.map(function (q) { return q[1]; });
    var p1x = solve(kx);
    var p1y = solve(ky);
    var pts = [newPt(fit[0][0], fit[0][1])];
    for (var i = 0; i < n; i++) {
      var p2x, p2y;
      if (i < n - 1) {
        p2x = 2 * fit[i + 1][0] - p1x[i + 1];
        p2y = 2 * fit[i + 1][1] - p1y[i + 1];
      } else {
        p2x = (fit[n][0] + p1x[n - 1]) / 2;
        p2y = (fit[n][1] + p1y[n - 1]) / 2;
      }
      var last = pts[pts.length - 1];
      last.ox = p1x[i] - fit[i][0];
      last.oy = p1y[i] - fit[i][1];
      var q = newPt(fit[i + 1][0], fit[i + 1][1]);
      q.ix = p2x - fit[i + 1][0];
      q.iy = p2y - fit[i + 1][1];
      pts.push(q);
    }
    return pts;
  }

  /* ----- Entity-Konverter ------------------------------------------------- */

  /* Koordinatenpaare in Reihenfolge einsammeln (xc beginnt ein Paar). */
  function coordPairs(tags, xc, yc) {
    var pts = [];
    var cur = null;
    for (var i = 0; i < tags.length; i++) {
      var c = tags[i][0];
      var v = tags[i][1];
      if (c === xc) { cur = [num(v), 0]; pts.push(cur); }
      else if (c === yc && cur !== null) cur[1] = num(v);
    }
    return pts;
  }

  function lwVertices(tags) {
    var verts = [];
    var cur = null;
    for (var i = 0; i < tags.length; i++) {
      var c = tags[i][0];
      var v = tags[i][1];
      if (c === 10) { cur = [num(v), 0, 0]; verts.push(cur); }
      else if (c === 20 && cur !== null) cur[1] = num(v);
      else if (c === 42 && cur !== null) cur[2] = num(v);
    }
    return verts;
  }

  function applyXf(pts, M, T) {
    for (var i = 0; i < pts.length; i++) {
      var q = pts[i];
      var x = q.x, y = q.y;
      q.x = M[0] * x + M[1] * y + T[0];
      q.y = M[2] * x + M[3] * y + T[1];
      var ix = q.ix, iy = q.iy;
      q.ix = M[0] * ix + M[1] * iy;
      q.iy = M[2] * ix + M[3] * iy;
      var ox = q.ox, oy = q.oy;
      q.ox = M[0] * ox + M[1] * oy;
      q.oy = M[2] * ox + M[3] * oy;
    }
    return pts;
  }

  function addPath(ctx, pts, closed, layer, M, T) {
    if (!pts.length) return;
    applyXf(pts, M, T);
    ctx.paths.push({ pts: pts, closed: !!closed, layer: layer });
  }

  function addText(ctx, x, y, text, size, rot, layer, M, T) {
    var nx = M[0] * x + M[1] * y + T[0];
    var ny = M[2] * x + M[3] * y + T[1];
    var rad = rot * Math.PI / 180;
    var dx = Math.cos(rad);
    var dy = Math.sin(rad);
    var ndx = M[0] * dx + M[1] * dy;
    var ndy = M[2] * dx + M[3] * dy;
    var sc = Math.sqrt(ndx * ndx + ndy * ndy);
    var nrot = Math.atan2(ndy, ndx) * 180 / Math.PI;
    ctx.texts.push({ x: nx, y: ny, text: text, size_mm: size * sc, rot_deg: nrot, layer: layer });
  }

  function convert(ent, ctx, blocks, M, T, depth) {
    var etype = ent[0];
    var tags = ent[1];
    var layer = decodeText(tagval(tags, 8, '0') || '0');
    var pts, flags, verts, cx, cy, r, closed, i;
    if (etype === 'LINE') {
      var pa = newPt(tagnum(tags, 10), tagnum(tags, 20));
      var pb = newPt(tagnum(tags, 11), tagnum(tags, 21));
      addPath(ctx, [pa, pb], false, layer, M, T);
    } else if (etype === 'LWPOLYLINE') {
      flags = Math.trunc(tagnum(tags, 70, 0));
      verts = lwVertices(tags);
      pts = polyPath(verts, !!(flags & 1));
      addPath(ctx, pts, !!(flags & 1), layer, M, T);
    } else if (etype === 'POLYLINE') {
      flags = Math.trunc(tagnum(tags, 70, 0));
      if (flags & (8 | 16 | 32 | 64)) {
        ctx.skipped.push('POLYLINE(3D)');
        return;
      }
      verts = [];
      var vtags = ent.length > 2 ? ent[2] : [];
      for (i = 0; i < vtags.length; i++) {
        verts.push([tagnum(vtags[i], 10), tagnum(vtags[i], 20), tagnum(vtags[i], 42, 0)]);
      }
      pts = polyPath(verts, !!(flags & 1));
      addPath(ctx, pts, !!(flags & 1), layer, M, T);
    } else if (etype === 'ARC') {
      cx = tagnum(tags, 10);
      cy = tagnum(tags, 20);
      r = tagnum(tags, 40);
      /* Winkel modulo 360° – riesige Werte würden sonst riesige Ketten/Endlosschleifen erzeugen */
      var a1 = (tagnum(tags, 50) % 360) * Math.PI / 180;
      var a2 = (tagnum(tags, 51) % 360) * Math.PI / 180;
      while (a2 <= a1 + 1e-12) a2 += 2 * Math.PI;
      pts = ellChain(cx, cy, r, 0, 0, r, a1, a2);
      addPath(ctx, pts, false, layer, M, T);
    } else if (etype === 'CIRCLE') {
      cx = tagnum(tags, 10);
      cy = tagnum(tags, 20);
      r = tagnum(tags, 40);
      var kk = r * KAPPA;
      var p0 = newPt(cx + r, cy); p0.ix = 0; p0.iy = -kk; p0.ox = 0; p0.oy = kk;
      var p1 = newPt(cx, cy + r); p1.ix = kk; p1.iy = 0; p1.ox = -kk; p1.oy = 0;
      var p2 = newPt(cx - r, cy); p2.ix = 0; p2.iy = kk; p2.ox = 0; p2.oy = -kk;
      var p3 = newPt(cx, cy - r); p3.ix = -kk; p3.iy = 0; p3.ox = kk; p3.oy = 0;
      addPath(ctx, [p0, p1, p2, p3], true, layer, M, T);
    } else if (etype === 'ELLIPSE') {
      cx = tagnum(tags, 10);
      cy = tagnum(tags, 20);
      var mx = tagnum(tags, 11);
      var my = tagnum(tags, 21);
      var ratio = tagnum(tags, 40, 1);
      /* Parameter modulo 2π – riesige Werte würden sonst riesige Ketten/Endlosschleifen erzeugen */
      var t1 = tagnum(tags, 41, 0) % (2 * Math.PI);
      var t2 = tagnum(tags, 42, 2 * Math.PI) % (2 * Math.PI);
      var nx = -my * ratio;
      var ny = mx * ratio;
      while (t2 <= t1 + 1e-12) t2 += 2 * Math.PI;
      var full = Math.abs((t2 - t1) - 2 * Math.PI) < 1e-9;
      pts = ellChain(cx, cy, mx, my, nx, ny, t1, t2);
      if (full && pts.length > 2) {
        pts[0].ix = pts[pts.length - 1].ix;
        pts[0].iy = pts[pts.length - 1].iy;
        pts.pop();
        addPath(ctx, pts, true, layer, M, T);
      } else {
        addPath(ctx, pts, false, layer, M, T);
      }
    } else if (etype === 'SPLINE') {
      var degree = Math.trunc(tagnum(tags, 71, 3));
      var knots = [];
      var weights = [];
      for (i = 0; i < tags.length; i++) {
        if (tags[i][0] === 40) knots.push(num(tags[i][1]));
        if (tags[i][0] === 41) weights.push(num(tags[i][1]));
      }
      var ctrl = coordPairs(tags, 10, 20);
      var fit = coordPairs(tags, 11, 21);
      if (!ctrl.length && fit.length) {
        pts = interpFit(fit);
        addPath(ctx, pts, false, layer, M, T);
        return;
      }
      if (degree < 1 || degree > 15 || !ctrl.length ||
          knots.length < ctrl.length + degree + 1) {
        ctx.skipped.push('SPLINE(invalid)');
        return;
      }
      var rational = false;
      if (weights.length && weights.length === ctrl.length) {
        var wmin = Math.min.apply(null, weights);
        var wmax = Math.max.apply(null, weights);
        if (wmax - wmin > 1e-9) rational = true;
      }
      function closeSampled(ps) {
        var cl = false;
        if (ps.length > 2) {
          var f = ps[0];
          var l = ps[ps.length - 1];
          if (Math.sqrt((f.x - l.x) * (f.x - l.x) + (f.y - l.y) * (f.y - l.y)) < 1e-7) {
            ps.pop();
            cl = true;
          }
        }
        return cl;
      }
      if (rational) {
        pts = sampleSpline(knots, ctrl, weights, degree);
        closed = closeSampled(pts);
        addPath(ctx, pts, closed, layer, M, T);
        ctx.skipped.push('SPLINE(rational)');
        return;
      }
      if (degree === 2 || degree === 3) {
        var bp = beziersToPath(bsplineBeziers(knots, ctrl, degree));
        addPath(ctx, bp.pts, bp.closed, layer, M, T);
      } else if (degree === 1) {
        pts = ctrl.map(function (q) { return newPt(q[0], q[1]); });
        addPath(ctx, pts, false, layer, M, T);
      } else {
        pts = sampleSpline(knots, ctrl, null, degree);
        closed = closeSampled(pts);
        addPath(ctx, pts, closed, layer, M, T);
        ctx.skipped.push('SPLINE(degree' + degree + ')');
      }
    } else if (etype === 'TEXT') {
      var tx = tagnum(tags, 10);
      var ty = tagnum(tags, 20);
      var halign = Math.trunc(tagnum(tags, 72, 0));
      var valign = Math.trunc(tagnum(tags, 73, 0));
      if ((halign || valign) && tagval(tags, 11) !== null) {
        tx = tagnum(tags, 11);
        ty = tagnum(tags, 21);
      }
      var txt = decodeText(tagval(tags, 1, '') || '');
      addText(ctx, tx, ty, txt, tagnum(tags, 40, 2.5), tagnum(tags, 50, 0), layer, M, T);
    } else if (etype === 'MTEXT') {
      var mxp = tagnum(tags, 10);
      var myp = tagnum(tags, 20);
      var rotv = tagval(tags, 50, null);
      var rot;
      if (rotv === null) {
        if (tagval(tags, 11) !== null) {
          rot = Math.atan2(tagnum(tags, 21), tagnum(tags, 11)) * 180 / Math.PI;
        } else rot = 0;
      } else rot = num(rotv, 0);
      var parts = [];
      for (i = 0; i < tags.length; i++) if (tags[i][0] === 3) parts.push(tags[i][1]);
      parts.push(tagval(tags, 1, '') || '');
      var mtxt = decodeText(stripMtext(parts.join('')));
      addText(ctx, mxp, myp, mtxt, tagnum(tags, 40, 2.5), rot, layer, M, T);
    } else if (etype === 'INSERT') {
      var name = tagval(tags, 2, '') || '';
      var blk = blocks[name];
      if (!blk || depth >= 8) {
        ctx.skipped.push('INSERT(' + name + ')');
        return;
      }
      var insx = tagnum(tags, 10);
      var insy = tagnum(tags, 20);
      var sx = tagnum(tags, 41, 1);
      var sy = tagnum(tags, 42, 1);
      var rr = tagnum(tags, 50, 0) * Math.PI / 180;
      var cr = Math.cos(rr);
      var sr = Math.sin(rr);
      /* lokal -> Elter: q = ins + R*S*(p - basis) */
      var L = [cr * sx, -sr * sy, sr * sx, cr * sy];
      var M2 = [M[0] * L[0] + M[1] * L[2], M[0] * L[1] + M[1] * L[3],
        M[2] * L[0] + M[3] * L[2], M[2] * L[1] + M[3] * L[3]];
      var bx = blk.base[0];
      var by = blk.base[1];
      var ntx = M[0] * insx + M[1] * insy + T[0] - (M2[0] * bx + M2[1] * by);
      var nty = M[2] * insx + M[3] * insy + T[1] - (M2[2] * bx + M2[3] * by);
      for (i = 0; i < blk.ents.length; i++) {
        convert(blk.ents[i], ctx, blocks, M2, [ntx, nty], depth + 1);
      }
    } else if (etype === 'SEQEND' || etype === 'VERTEX') {
      /* nichts */
    } else {
      ctx.skipped.push(etype);
    }
  }

  function parseBlocks(tags) {
    var blocks = {};
    var i = 0;
    var n = tags.length;
    while (i < n) {
      if (tags[i][0] === 0 && tags[i][1].toUpperCase() === 'BLOCK') {
        var j = i + 1;
        while (j < n && !(tags[j][0] === 0 && tags[j][1].toUpperCase() === 'ENDBLK')) j += 1;
        var body = tags.slice(i + 1, j);
        var k = 0;
        while (k < body.length && body[k][0] !== 0) k += 1;
        var head = body.slice(0, k);
        var name = tagval(head, 2, '') || '';
        blocks[name] = {
          base: [tagnum(head, 10), tagnum(head, 20)],
          ents: splitEntities(body.slice(k))
        };
        i = j + 1;
      } else i += 1;
    }
    return blocks;
  }

  /* Liest ASCII-DXF tolerant und liefert {paths, texts, skipped} in App-Koordinaten (Y nach unten). */
  function parse(text) {
    var tags = tagsOf(text);
    var blocks = {};
    var entTags = [];
    var i = 0;
    var n = tags.length;
    while (i < n) {
      if (tags[i][0] === 0 && tags[i][1].toUpperCase() === 'SECTION' && i + 1 < n && tags[i + 1][0] === 2) {
        var name = tags[i + 1][1].toUpperCase();
        var j = i + 2;
        while (j < n && !(tags[j][0] === 0 && tags[j][1].toUpperCase() === 'ENDSEC')) j += 1;
        var body = tags.slice(i + 2, j);
        if (name === 'ENTITIES') entTags = body;
        else if (name === 'BLOCKS') blocks = parseBlocks(body);
        i = j + 1;
      } else i += 1;
    }
    var ctx = { paths: [], texts: [], skipped: [] };
    var ents = splitEntities(entTags);
    for (i = 0; i < ents.length; i++) {
      convert(ents[i], ctx, blocks, [1, 0, 0, 1], [0, 0], 0);
    }
    /* Y-Spiegelung DXF -> App */
    for (i = 0; i < ctx.paths.length; i++) {
      var ppts = ctx.paths[i].pts;
      for (var kk2 = 0; kk2 < ppts.length; kk2++) {
        ppts[kk2].y = -ppts[kk2].y;
        ppts[kk2].iy = -ppts[kk2].iy;
        ppts[kk2].oy = -ppts[kk2].oy;
      }
    }
    for (i = 0; i < ctx.texts.length; i++) {
      ctx.texts[i].y = -ctx.texts[i].y;
      ctx.texts[i].rot_deg = -ctx.texts[i].rot_deg;
    }
    return ctx;
  }

  root.PD.DXF = { build: build, parse: parse };
  if (typeof module !== 'undefined') module.exports = root.PD;
})();
