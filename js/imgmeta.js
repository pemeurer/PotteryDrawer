/* imgmeta.js - dependency-free image type sniffing and DPI reading (classic script). */
(function () {
  var root = typeof window !== 'undefined' ? window : globalThis;
  root.PD = root.PD || {};

  function toView(buf) {
    if (buf instanceof ArrayBuffer) return new DataView(buf);
    if (buf && buf.buffer instanceof ArrayBuffer) {
      return new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
    }
    return null;
  }

  function valid(v) {
    return typeof v === 'number' && isFinite(v) && v > 1 && v <= 20000;
  }

  function result(x, y) {
    if (!valid(x) || !valid(y)) return null;
    return { dpiX: x, dpiY: y };
  }

  function ascii(dv, off, len) {
    var s = '';
    for (var i = 0; i < len; i++) s += String.fromCharCode(dv.getUint8(off + i));
    return s;
  }

  function sniff(buf) {
    try {
      var dv = toView(buf);
      if (!dv || dv.byteLength < 4) return null;
      var n = dv.byteLength;
      if (n >= 8 && dv.getUint32(0) === 0x89504e47 && dv.getUint32(4) === 0x0d0a1a0a) return 'png';
      if (dv.getUint8(0) === 0xff && dv.getUint8(1) === 0xd8 && dv.getUint8(2) === 0xff) return 'jpeg';
      var t = dv.getUint32(0);
      if (t === 0x49492a00 || t === 0x4d4d002a) return 'tiff';
      if (n >= 6) {
        var g = ascii(dv, 0, 6);
        if (g === 'GIF87a' || g === 'GIF89a') return 'gif';
      }
      if (n >= 12 && ascii(dv, 0, 4) === 'RIFF' && ascii(dv, 8, 4) === 'WEBP') return 'webp';
      if (dv.getUint8(0) === 0x42 && dv.getUint8(1) === 0x4d) return 'bmp';
    } catch (e) { /* fall through */ }
    return null;
  }

  // TIFF structure starting at `base` (offset of the byte-order mark) within dv.
  function readTiff(dv, base, end) {
    var bo = dv.getUint16(base);
    var le;
    if (bo === 0x4949) le = true;
    else if (bo === 0x4d4d) le = false;
    else return null;
    if (dv.getUint16(base + 2, le) !== 42) return null;
    var ifd = base + dv.getUint32(base + 4, le);
    if (ifd < base || ifd + 2 > end) return null;
    var count = dv.getUint16(ifd, le);
    var xr = null, yr = null, unit = 2;
    var typeSize = { 1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8 };
    for (var i = 0; i < count; i++) {
      var e = ifd + 2 + i * 12;
      if (e + 12 > end) break;
      var tag = dv.getUint16(e, le);
      if (tag !== 282 && tag !== 283 && tag !== 296) continue;
      var type = dv.getUint16(e + 2, le);
      var cnt = dv.getUint32(e + 4, le);
      var size = (typeSize[type] || 0) * cnt;
      var vo = size <= 4 ? e + 8 : base + dv.getUint32(e + 8, le);
      if (cnt < 1 || vo < 0 || vo + (typeSize[type] || 0) > end) continue;
      if (tag === 296) {
        if (type === 3) unit = dv.getUint16(vo, le);
        else if (type === 4) unit = dv.getUint32(vo, le);
        else if (type === 1) unit = dv.getUint8(vo);
      } else {
        var val = null;
        if (type === 5 || type === 10) {
          if (vo + 8 <= end) {
            var num = type === 5 ? dv.getUint32(vo, le) : dv.getInt32(vo, le);
            var den = type === 5 ? dv.getUint32(vo + 4, le) : dv.getInt32(vo + 4, le);
            if (den !== 0) val = num / den;
          }
        } else if (type === 3) val = dv.getUint16(vo, le);
        else if (type === 4) val = dv.getUint32(vo, le);
        if (tag === 282) xr = val; else yr = val;
      }
    }
    if (xr === null && yr === null) return null;
    if (xr === null) xr = yr;
    if (yr === null) yr = xr;
    var f;
    if (unit === 2) f = 1;
    else if (unit === 3) f = 2.54;
    else return null;
    return result(xr * f, yr * f);
  }

  function readPng(dv) {
    var n = dv.byteLength, p = 8;
    while (p + 8 <= n) {
      var len = dv.getUint32(p);
      var type = ascii(dv, p + 4, 4);
      if (type === 'pHYs') {
        if (len < 9 || p + 8 + 9 > n) return null;
        if (dv.getUint8(p + 16) !== 1) return null;
        return result(dv.getUint32(p + 8) * 0.0254, dv.getUint32(p + 12) * 0.0254);
      }
      if (type === 'IDAT' || type === 'IEND') return null;
      p += 12 + len;
    }
    return null;
  }

  function readJpeg(dv) {
    var n = dv.byteLength, p = 2;
    var jfif = null, exif = null;
    while (p + 4 <= n) {
      if (dv.getUint8(p) !== 0xff) { p++; continue; }
      var m = dv.getUint8(p + 1);
      if (m === 0xff) { p++; continue; }
      if (m === 0x00 || m === 0x01 || (m >= 0xd0 && m <= 0xd8)) { p += 2; continue; }
      if (m === 0xd9 || m === 0xda) break;
      var len = dv.getUint16(p + 2);
      if (len < 2) break;
      var s = p + 4, segEnd = Math.min(p + 2 + len, n);
      if (m === 0xe0 && !jfif && segEnd - s >= 12 && ascii(dv, s, 5) === 'JFIF\0') {
        var u = dv.getUint8(s + 7), xd = dv.getUint16(s + 8), yd = dv.getUint16(s + 10);
        if (u === 1) jfif = result(xd, yd);
        else if (u === 2) jfif = result(xd * 2.54, yd * 2.54);
      } else if (m === 0xe1 && !exif && segEnd - s >= 14 && ascii(dv, s, 6) === 'Exif\0\0') {
        try { exif = readTiff(dv, s + 6, segEnd); } catch (e) { exif = null; }
      }
      p += 2 + len;
    }
    return exif || jfif;
  }

  root.PD.sniffImageType = sniff;

  root.PD.readImageDpi = function (buf) {
    try {
      var dv = toView(buf);
      if (!dv) return null;
      var t = sniff(buf);
      if (t === 'png') return readPng(dv);
      if (t === 'jpeg') return readJpeg(dv);
      if (t === 'tiff') return readTiff(dv, 0, dv.byteLength);
    } catch (e) { /* truncated or garbage */ }
    return null;
  };

  if (typeof module !== 'undefined') module.exports = root.PD;
})();
