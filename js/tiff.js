/*
 * tiff.js - kleiner, abhängigkeitsfreier Baseline-TIFF-Decoder (klassisches Script, kein ES-Modul).
 *
 * PD.decodeTiff(arrayBuffer) -> { width, height, rgba: Uint8ClampedArray, dpiX, dpiY }
 * Dekodiert das erste Bild (IFD 0).
 *
 * Unterstützt: Byte-Order II/MM, Strips und Tiles, Kompression 1 (keine), 5 (LZW),
 * 8/32946 (Deflate), 32773 (PackBits), Predictor 1/2 (8/16 Bit),
 * Photometric 0/1 (1/2/4/8/16 Bit, optional Alpha), 2 (RGB 8/16 Bit, optional Alpha),
 * 3 (Palette 1/2/4/8 Bit), PlanarConfiguration 1, FillOrder 1.
 */
(function () {
  'use strict';
  var root = typeof window !== 'undefined' ? window : globalThis;
  root.PD = root.PD || {};

  var TYPE_SIZE = [0, 1, 1, 2, 4, 8, 1, 1, 2, 4, 8, 4, 8, 4, 0, 0, 8, 8, 8];
  var COMPRESSION_NAMES = {
    2: 'CCITT RLE', 3: 'CCITT Fax 3', 4: 'CCITT Fax 4', 6: 'Alt-JPEG', 7: 'JPEG',
    32809: 'ThunderScan', 34661: 'JBIG', 34676: 'SGI LogLuv', 34712: 'JPEG 2000',
    34887: 'LERC', 34925: 'LZMA', 50000: 'Zstd', 50001: 'WebP'
  };

  function fail(msg) { throw new Error(msg); }

  // ---------------------------------------------------------------- Tag-Parsing
  function readIfd(dv, bytes, le, ifdOff) {
    if (ifdOff + 2 > bytes.length) fail('TIFF-Datei ist beschädigt (IFD außerhalb der Datei).');
    var n = dv.getUint16(ifdOff, le);
    var tags = {};
    for (var i = 0; i < n; i++) {
      var e = ifdOff + 2 + i * 12;
      if (e + 12 > bytes.length) break;
      var tag = dv.getUint16(e, le);
      var type = dv.getUint16(e + 2, le);
      var count = dv.getUint32(e + 4, le);
      var size = TYPE_SIZE[type] || 0;
      if (!size) continue;
      var total = size * count;
      var off = total <= 4 ? e + 8 : dv.getUint32(e + 8, le);
      if (off + total > bytes.length) continue;
      tags[tag] = { type: type, count: count, off: off };
    }
    return tags;
  }

  function tagValues(dv, le, t) {
    if (!t) return null;
    var out = new Array(t.count), off = t.off, i;
    switch (t.type) {
      case 1: case 2: case 7: for (i = 0; i < t.count; i++) out[i] = dv.getUint8(off + i); break;
      case 6: for (i = 0; i < t.count; i++) out[i] = dv.getInt8(off + i); break;
      case 3: for (i = 0; i < t.count; i++) out[i] = dv.getUint16(off + 2 * i, le); break;
      case 8: for (i = 0; i < t.count; i++) out[i] = dv.getInt16(off + 2 * i, le); break;
      case 4: case 13: for (i = 0; i < t.count; i++) out[i] = dv.getUint32(off + 4 * i, le); break;
      case 9: for (i = 0; i < t.count; i++) out[i] = dv.getInt32(off + 4 * i, le); break;
      case 5: for (i = 0; i < t.count; i++) {
        var d = dv.getUint32(off + 8 * i + 4, le);
        out[i] = d ? dv.getUint32(off + 8 * i, le) / d : 0;
      } break;
      case 10: for (i = 0; i < t.count; i++) {
        var d2 = dv.getInt32(off + 8 * i + 4, le);
        out[i] = d2 ? dv.getInt32(off + 8 * i, le) / d2 : 0;
      } break;
      case 11: for (i = 0; i < t.count; i++) out[i] = dv.getFloat32(off + 4 * i, le); break;
      case 12: for (i = 0; i < t.count; i++) out[i] = dv.getFloat64(off + 8 * i, le); break;
      case 16: case 17: for (i = 0; i < t.count; i++) out[i] = Number(dv.getBigUint64(off + 8 * i, le)); break;
      default: return null;
    }
    return out;
  }

  // ---------------------------------------------------------------- LZW
  var lzwPrefix = new Uint16Array(4096);
  var lzwSuffix = new Uint8Array(4096);
  var lzwLen = new Uint16Array(4096);
  (function () { for (var i = 0; i < 256; i++) { lzwSuffix[i] = i; lzwLen[i] = 1; } })();

  // Dekodiert src[pos..end) nach out[op..outEnd). Gibt die Anzahl geschriebener Bytes zurück.
  function lzwDecode(src, pos, end, out, op, outEnd) {
    if (end - pos >= 2 && src[pos] === 0 && (src[pos + 1] & 1)) {
      fail('Altes (LSB-first) TIFF-LZW wird nicht unterstützt.');
    }
    var prefix = lzwPrefix, suffix = lzwSuffix, len = lzwLen;
    var start = op;
    var bitBuf = 0, bitCnt = 0, width = 9, next = 258, old = -1, mask = 511;
    for (;;) {
      while (bitCnt < width) {
        if (pos >= end) return op - start;
        bitBuf = (bitBuf << 8) | src[pos++];
        bitCnt += 8;
      }
      bitCnt -= width;
      var code = (bitBuf >>> bitCnt) & mask;
      if (code === 257) break;
      if (code === 256) {
        width = 9; mask = 511; next = 258; old = -1;
        continue;
      }
      if (old === -1) {
        if (code > 255) fail('TIFF-LZW-Daten sind beschädigt.');
        if (op >= outEnd) break;
        out[op++] = code;
        old = code;
        continue;
      }
      var L, c, p, first;
      if (code < next) {
        L = len[code]; c = code;
      } else if (code === next) {
        L = len[old] + 1; c = old;
      } else {
        fail('TIFF-LZW-Daten sind beschädigt (ungültiger Code).');
      }
      var avail = outEnd - op;
      if (L <= avail) {
        // String rückwärts schreiben
        p = op + len[c] - 1;
        while (c > 255) { out[p--] = suffix[c]; c = prefix[c]; }
        out[p] = c;
        first = c;
        if (code === next) out[op + L - 1] = first;
        op += L;
      } else {
        // Ausgabe-Ende: nur den passenden Anfang schreiben
        var full = len[c];
        var tmp = new Uint8Array(L);
        p = full - 1;
        while (c > 255) { tmp[p--] = suffix[c]; c = prefix[c]; }
        tmp[p] = c;
        if (L > full) tmp[L - 1] = c;
        for (var k = 0; k < avail; k++) out[op++] = tmp[k];
        break;
      }
      if (next < 4096) {
        prefix[next] = old; suffix[next] = first; len[next] = len[old] + 1;
        next++;
        if (next + 1 > mask && width < 12) { width++; mask = (1 << width) - 1; }
      }
      old = code;
    }
    return op - start;
  }

  // ---------------------------------------------------------------- PackBits
  function packbitsDecode(src, pos, end, out, op, outEnd) {
    var start = op;
    while (pos < end && op < outEnd) {
      var n = src[pos++];
      if (n < 128) {
        var cnt = n + 1;
        if (cnt > outEnd - op) cnt = outEnd - op;
        if (cnt > end - pos) cnt = end - pos;
        for (var i = 0; i < cnt; i++) out[op++] = src[pos++];
        pos += (n + 1) - cnt;
      } else if (n > 128) {
        if (pos >= end) break;
        var v = src[pos++], r = 257 - n;
        if (r > outEnd - op) r = outEnd - op;
        for (var j = 0; j < r; j++) out[op++] = v;
      }
    }
    return op - start;
  }

  // ---------------------------------------------------------------- Inflate (zlib)
  var LBASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
  var LEXT = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
  var DBASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
  var DEXT = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
  var CLORD = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
  var fixedLit = null, fixedDist = null;

  // Lookup-Tabelle: Index = nächste 'bits' Bits (LSB-first), Wert = (Symbol << 4) | Länge
  function buildHuff(lens, n) {
    var maxL = 0, i;
    for (i = 0; i < n; i++) if (lens[i] > maxL) maxL = lens[i];
    if (maxL === 0) return { t: new Int32Array(2), bits: 1 };
    var count = new Uint16Array(16), nextCode = new Uint16Array(16);
    for (i = 0; i < n; i++) count[lens[i]]++;
    count[0] = 0;
    var code = 0;
    for (i = 1; i <= 15; i++) { code = (code + count[i - 1]) << 1; nextCode[i] = code; }
    var size = 1 << maxL, t = new Int32Array(size);
    for (i = 0; i < n; i++) {
      var L = lens[i];
      if (!L) continue;
      var c = nextCode[L]++, r = 0;
      for (var b = 0; b < L; b++) { r = (r << 1) | (c & 1); c >>= 1; }
      var val = (i << 4) | L, step = 1 << L;
      for (var j = r; j < size; j += step) t[j] = val;
    }
    return { t: t, bits: maxL };
  }

  function inflateDecode(src, pos, end, out, op, outEnd) {
    var start = op;
    if (end - pos < 2 || (src[pos] & 15) !== 8) fail('TIFF-Deflate-Daten sind beschädigt (kein zlib-Header).');
    pos += 2;
    var bitBuf = 0, bitCnt = 0;
    function need(n) {
      while (bitCnt < n) { bitBuf |= (pos < end ? src[pos] : 0) << bitCnt; pos++; bitCnt += 8; }
    }
    function bits(n) {
      need(n);
      var v = bitBuf & ((1 << n) - 1);
      bitBuf >>>= n; bitCnt -= n;
      return v;
    }
    function sym(h) {
      need(h.bits);
      var e = h.t[bitBuf & ((1 << h.bits) - 1)], L = e & 15;
      if (!L) fail('TIFF-Deflate-Daten sind beschädigt (ungültiger Huffman-Code).');
      bitBuf >>>= L; bitCnt -= L;
      return e >> 4;
    }
    var final, type, lit, dist, i;
    do {
      final = bits(1);
      type = bits(2);
      if (type === 0) {
        var drop = bitCnt & 7; bitBuf >>>= drop; bitCnt -= drop;
        pos -= bitCnt >> 3; bitBuf = 0; bitCnt = 0;
        if (pos + 4 > end) break;
        var blen = src[pos] | (src[pos + 1] << 8);
        pos += 4;
        for (i = 0; i < blen && pos < end && op < outEnd; i++) out[op++] = src[pos++];
        continue;
      } else if (type === 1) {
        if (!fixedLit) {
          var fl = new Uint8Array(288);
          for (i = 0; i < 144; i++) fl[i] = 8;
          for (; i < 256; i++) fl[i] = 9;
          for (; i < 280; i++) fl[i] = 7;
          for (; i < 288; i++) fl[i] = 8;
          fixedLit = buildHuff(fl, 288);
          var fd = new Uint8Array(30);
          for (i = 0; i < 30; i++) fd[i] = 5;
          fixedDist = buildHuff(fd, 30);
        }
        lit = fixedLit; dist = fixedDist;
      } else if (type === 2) {
        var hlit = bits(5) + 257, hdist = bits(5) + 1, hclen = bits(4) + 4;
        var cl = new Uint8Array(19);
        for (i = 0; i < hclen; i++) cl[CLORD[i]] = bits(3);
        var clh = buildHuff(cl, 19);
        var lens = new Uint8Array(hlit + hdist);
        i = 0;
        while (i < hlit + hdist) {
          var s = sym(clh);
          if (s < 16) lens[i++] = s;
          else {
            var rep, v = 0;
            if (s === 16) { if (!i) fail('TIFF-Deflate-Daten sind beschädigt.'); v = lens[i - 1]; rep = 3 + bits(2); }
            else if (s === 17) rep = 3 + bits(3);
            else rep = 11 + bits(7);
            while (rep-- && i < hlit + hdist) lens[i++] = v;
          }
        }
        lit = buildHuff(lens.subarray(0, hlit), hlit);
        dist = buildHuff(lens.subarray(hlit), hdist);
      } else {
        fail('TIFF-Deflate-Daten sind beschädigt (ungültiger Blocktyp).');
      }
      for (;;) {
        var sy = sym(lit);
        if (sy < 256) {
          if (op >= outEnd) return op - start;
          out[op++] = sy;
        } else if (sy === 256) {
          break;
        } else {
          sy -= 257;
          if (sy >= 29) fail('TIFF-Deflate-Daten sind beschädigt.');
          var length = LBASE[sy] + (LEXT[sy] ? bits(LEXT[sy]) : 0);
          var ds = sym(dist);
          if (ds >= 30) fail('TIFF-Deflate-Daten sind beschädigt.');
          var d = DBASE[ds] + (DEXT[ds] ? bits(DEXT[ds]) : 0);
          var from = op - d;
          if (from < start) fail('TIFF-Deflate-Daten sind beschädigt (Distanz zu groß).');
          if (length > outEnd - op) length = outEnd - op;
          for (i = 0; i < length; i++) out[op++] = out[from++];
          if (op >= outEnd) return op - start;
        }
      }
    } while (!final && pos < end + 4);
    return op - start;
  }

  // ---------------------------------------------------------------- Predictor
  function undoPredictor(buf, off, rows, rowBytes, pixW, spp, bps, le) {
    var r, i, o;
    if (bps === 8) {
      var n = pixW * spp;
      for (r = 0; r < rows; r++) {
        o = off + r * rowBytes;
        for (i = spp; i < n; i++) buf[o + i] = (buf[o + i] + buf[o + i - spp]) & 255;
      }
    } else if (bps === 16) {
      var n2 = pixW * spp;
      for (r = 0; r < rows; r++) {
        o = off + r * rowBytes;
        for (i = spp; i < n2; i++) {
          var a = o + 2 * i, b = a - 2 * spp, v, pv;
          if (le) { v = buf[a] | (buf[a + 1] << 8); pv = buf[b] | (buf[b + 1] << 8); }
          else { v = (buf[a] << 8) | buf[a + 1]; pv = (buf[b] << 8) | buf[b + 1]; }
          v = (v + pv) & 65535;
          if (le) { buf[a] = v & 255; buf[a + 1] = v >> 8; } else { buf[a] = v >> 8; buf[a + 1] = v & 255; }
        }
      }
    } else {
      fail('TIFF-Predictor 2 wird bei ' + bps + ' Bit pro Sample nicht unterstützt.');
    }
  }

  // ---------------------------------------------------------------- Hauptfunktion
  root.PD.decodeTiff = function (buf) {
    var bytes = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
    var dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (bytes.length < 8) fail('Keine gültige TIFF-Datei (zu kurz).');
    var le;
    if (bytes[0] === 0x49 && bytes[1] === 0x49) le = true;
    else if (bytes[0] === 0x4d && bytes[1] === 0x4d) le = false;
    else fail('Keine gültige TIFF-Datei (unbekannte Byte-Reihenfolge).');
    var magic = dv.getUint16(2, le);
    if (magic === 43) fail('BigTIFF wird nicht unterstützt.');
    if (magic !== 42) fail('Keine gültige TIFF-Datei (falsche Kennung).');
    var tags = readIfd(dv, bytes, le, dv.getUint32(4, le));

    function get(tag, def) { var v = tagValues(dv, le, tags[tag]); return v && v.length ? v[0] : def; }
    function all(tag) { return tagValues(dv, le, tags[tag]); }

    var width = get(256, 0), height = get(257, 0);
    if (!width || !height) fail('TIFF-Datei enthält keine Bildgröße.');
    var bpsArr = all(258) || [1];
    var bps = bpsArr[0];
    for (var bi = 1; bi < bpsArr.length; bi++) if (bpsArr[bi] !== bps) fail('TIFF mit unterschiedlichen Bit-Tiefen pro Kanal wird nicht unterstützt.');
    var compression = get(259, 1);
    var photometric = get(262, -1);
    var spp = get(277, 1);
    var planar = get(284, 1);
    var predictor = get(317, 1);
    var fillOrder = get(266, 1);
    var sampleFormat = get(339, 1);
    var extra = all(338) || [];

    if (compression !== 1 && compression !== 5 && compression !== 8 && compression !== 32946 && compression !== 32773) {
      fail('TIFF-Kompression ' + compression + (COMPRESSION_NAMES[compression] ? ' (' + COMPRESSION_NAMES[compression] + ')' : '') + ' wird nicht unterstützt.');
    }
    if (planar !== 1) fail('TIFF mit PlanarConfiguration ' + planar + ' (getrennte Farbebenen) wird nicht unterstützt.');
    if (fillOrder !== 1) fail('TIFF mit FillOrder ' + fillOrder + ' wird nicht unterstützt.');
    if (sampleFormat !== 1) fail('TIFF mit SampleFormat ' + sampleFormat + ' (nur vorzeichenlose Ganzzahlen werden unterstützt).');
    if (predictor !== 1 && predictor !== 2) fail('TIFF-Predictor ' + predictor + ' wird nicht unterstützt.');
    if (photometric === -1) photometric = spp >= 3 ? 2 : 1;
    if (photometric !== 0 && photometric !== 1 && photometric !== 2 && photometric !== 3) {
      var pn = { 4: 'Transparenzmaske', 5: 'CMYK', 6: 'YCbCr', 8: 'CIELab', 9: 'ICCLab', 10: 'ITULab', 32844: 'LogL', 32845: 'LogLuv' }[photometric];
      fail('TIFF-Farbmodell (PhotometricInterpretation ' + photometric + (pn ? ', ' + pn : '') + ') wird nicht unterstützt.');
    }
    if (photometric === 2 && spp < 3) fail('TIFF-RGB-Bild mit weniger als 3 Kanälen ist ungültig.');
    if (bps !== 1 && bps !== 2 && bps !== 4 && bps !== 8 && bps !== 16) fail('TIFF mit ' + bps + ' Bit pro Sample wird nicht unterstützt.');
    if (photometric === 2 && bps < 8) fail('TIFF-RGB mit ' + bps + ' Bit pro Sample wird nicht unterstützt.');
    if (photometric === 3 && bps > 8) fail('TIFF-Palettenbild mit ' + bps + ' Bit wird nicht unterstützt.');
    if (spp > 1 && bps < 8) fail('TIFF mit mehreren Kanälen und ' + bps + ' Bit pro Sample wird nicht unterstützt.');

    var rowBytes = Math.ceil(width * spp * bps / 8);
    if (rowBytes * height > 0x7fffffff) fail('TIFF-Bild ist zu groß.');
    var raw = new Uint8Array(rowBytes * height);

    function decodeChunk(off, cnt, dst, dstOff, dstLen) {
      if (off >= bytes.length) return 0;
      var end = Math.min(bytes.length, off + cnt);
      var dstEnd = dstOff + dstLen;
      switch (compression) {
        case 1:
          var n = Math.min(end - off, dstLen);
          dst.set(bytes.subarray(off, off + n), dstOff);
          return n;
        case 5: return lzwDecode(bytes, off, end, dst, dstOff, dstEnd);
        case 32773: return packbitsDecode(bytes, off, end, dst, dstOff, dstEnd);
        default: return inflateDecode(bytes, off, end, dst, dstOff, dstEnd);
      }
    }

    if (tags[322] && tags[324]) {
      // ---- Tiles
      var tw = get(322, 0), th = get(323, 0);
      if (!tw || !th) fail('TIFF-Kacheln haben eine ungültige Größe.');
      var tOffs = all(324), tCnts = all(325);
      var tRowBytes = Math.ceil(tw * spp * bps / 8);
      var tile = new Uint8Array(tRowBytes * th);
      var across = Math.ceil(width / tw), down = Math.ceil(height / th);
      for (var ty = 0; ty < down; ty++) {
        for (var tx = 0; tx < across; tx++) {
          var ti = ty * across + tx;
          if (ti >= tOffs.length) break;
          tile.fill(0);
          var cntT = tCnts && ti < tCnts.length ? tCnts[ti] : tile.length;
          decodeChunk(tOffs[ti], cntT, tile, 0, tile.length);
          if (predictor === 2) undoPredictor(tile, 0, th, tRowBytes, tw, spp, bps, le);
          var colByte = tx * tRowBytes;
          var copyBytes = Math.min(tRowBytes, rowBytes - colByte);
          var rowsT = Math.min(th, height - ty * th);
          for (var ry = 0; ry < rowsT; ry++) {
            var sOff = ry * tRowBytes;
            raw.set(tile.subarray(sOff, sOff + copyBytes), (ty * th + ry) * rowBytes + colByte);
          }
        }
      }
    } else {
      // ---- Strips
      var sOffs = all(273);
      if (!sOffs) fail('TIFF-Datei enthält keine Bilddaten (StripOffsets fehlt).');
      var sCnts = all(279);
      var rps = get(278, height);
      if (!rps || rps > height) rps = height;
      for (var si = 0; si < sOffs.length; si++) {
        var y0 = si * rps;
        if (y0 >= height) break;
        var rows = Math.min(rps, height - y0);
        var dOff = y0 * rowBytes, dLen = rows * rowBytes;
        var cntS = sCnts && si < sCnts.length ? sCnts[si] : (compression === 1 ? dLen : bytes.length - sOffs[si]);
        decodeChunk(sOffs[si], cntS, raw, dOff, dLen);
        if (predictor === 2) undoPredictor(raw, dOff, rows, rowBytes, width, spp, bps, le);
      }
    }

    // ---- Umwandlung nach RGBA
    var npx = width * height;
    var rgba = new Uint8ClampedArray(npx * 4);
    var out32 = new Uint32Array(rgba.buffer);
    var x, y, i, o, s;

    if (spp === 1 && bps <= 8) {
      // Palette oder Graustufen über Lookup-Tabelle
      var nEntries = 1 << bps;
      var lut = new Uint32Array(256), lut8 = new Uint8Array(lut.buffer);
      if (photometric === 3) {
        var cmap = all(320);
        if (!cmap || cmap.length < 3 * nEntries) fail('TIFF-Palettenbild ohne gültige ColorMap.');
        for (i = 0; i < nEntries; i++) {
          lut8[4 * i] = cmap[i] >> 8;
          lut8[4 * i + 1] = cmap[nEntries + i] >> 8;
          lut8[4 * i + 2] = cmap[2 * nEntries + i] >> 8;
          lut8[4 * i + 3] = 255;
        }
      } else {
        var maxV = nEntries - 1;
        for (i = 0; i < nEntries; i++) {
          var g = Math.round(i * 255 / maxV);
          if (photometric === 0) g = 255 - g;
          lut8[4 * i] = lut8[4 * i + 1] = lut8[4 * i + 2] = g;
          lut8[4 * i + 3] = 255;
        }
      }
      if (bps === 8) {
        for (i = 0; i < npx; i++) out32[i] = lut[raw[i]];
      } else {
        var pMask = nEntries - 1;
        for (y = 0; y < height; y++) {
          var ro = y * rowBytes, po = y * width, bitPos = 0;
          for (x = 0; x < width; x++, bitPos += bps) {
            out32[po + x] = lut[(raw[ro + (bitPos >> 3)] >> (8 - bps - (bitPos & 7))) & pMask];
          }
        }
      }
    } else {
      // Mehrkanalig oder 16 Bit (8/16 Bit, ganzzahlig)
      if (photometric === 3) fail('TIFF-Palettenbild mit mehreren Kanälen wird nicht unterstützt.');
      var base = photometric === 2 ? 3 : 1;
      var alphaIdx = -1, assoc = false;
      if (spp > base && (extra[0] === 1 || extra[0] === 2)) { alphaIdx = base; assoc = extra[0] === 1; }
      var bpp = spp * (bps >> 3);
      var hi = bps === 16 ? (le ? 1 : 0) : 0; // Offset des höherwertigen Bytes
      var sb = bps >> 3;
      var inv = photometric === 0;
      for (y = 0; y < height; y++) {
        var rOff = y * rowBytes;
        o = y * width * 4;
        for (x = 0; x < width; x++, o += 4) {
          s = rOff + x * bpp + hi;
          var r, gg, b, a = 255;
          if (base === 3) { r = raw[s]; gg = raw[s + sb]; b = raw[s + 2 * sb]; }
          else { r = gg = b = inv ? 255 - raw[s] : raw[s]; }
          if (alphaIdx >= 0) {
            a = raw[s + alphaIdx * sb];
            if (assoc && a !== 255 && a !== 0) {
              r = r * 255 / a; gg = gg * 255 / a; b = b * 255 / a; // Clamped-Array begrenzt auf 255
              r = r > 255 ? 255 : r | 0; gg = gg > 255 ? 255 : gg | 0; b = b > 255 ? 255 : b | 0;
            }
          }
          rgba[o] = r; rgba[o + 1] = gg; rgba[o + 2] = b; rgba[o + 3] = a;
        }
      }
    }

    // ---- Auflösung
    var unit = get(296, 2), dpiX = null, dpiY = null;
    var xr = get(282, 0), yr = get(283, 0);
    if (unit !== 1) {
      var f = unit === 3 ? 2.54 : 1;
      if (xr > 0) dpiX = xr * f;
      if (yr > 0) dpiY = yr * f;
      if (dpiX === null && dpiY !== null) dpiX = dpiY;
      if (dpiY === null && dpiX !== null) dpiY = dpiX;
    }

    return { width: width, height: height, rgba: rgba, dpiX: dpiX, dpiY: dpiY };
  };

  if (typeof module !== 'undefined') module.exports = root.PD;
})();
