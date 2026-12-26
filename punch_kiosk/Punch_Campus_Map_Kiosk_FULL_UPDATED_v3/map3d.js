/* Punch Campus Map — 3D renderer (three.js, loaded from vendor/three.min.js)
 *
 * Draws one "view" at a time as a roofless 3D cut-away model:
 *   - a floor of a building: extruded walls with door gaps, coloured room floors,
 *     stepped staircases, labels painted on the floor
 *   - the campus: extruded blocks, walkways and the roundabout
 * plus the animated route ribbon and the "you are here" / destination pins.
 *
 * Plan (x, y) maps to world (x - cx, height, y - cy); the camera looks from the south.
 */
(function () {
  "use strict";
  var T = window.THREE;

  var TYPE_COLORS = {
    room: 0xf1e7d3, lab: 0xbfe3f5, lecture: 0xfde7a1, office: 0xc3ebcf, admin: 0xfbcdd5,
    toilet: 0xd6d3fa, hall: 0xffd6b0, service: 0xe2e8f0
  };
  var COL = {
    wall: 0xffffff, cap: 0x7d8ca3, base: 0xc9d3df, walk: 0xfafbfd, stair: 0xeef1f6, edge: 0x64748b,
    courtyard: 0xbfdc9b, paving: 0xdfe4ea, unmapped: 0xd3d9e2, select: 0x2dd4bf, dest: 0xff6b81, open: 0xb3bfce,
    blockHere: 0x7fdccf, road: 0xd8dde4, kerb: 0xbcc5d0, lawn: 0xdcebcf, field: 0x9ccb7f, water: 0x8fd0ee,
    glass: 0x7fa9c9
  };
  // campus blocks: [roof, wall]
  var BLOCK_COLORS = {
    main: [0xd9826a, 0xf6efe4], abh: [0x5f93c4, 0xeef2f7], mba: [0x8f7fd1, 0xf1eff9], civil: [0xd3a04e, 0xf7f0e2],
    ccf: [0x4fa890, 0xecf5f2], canteen: [0xd98e5b, 0xf8efe6], caf: [0xe0a45e, 0xfaf1e4]
  };
  var WALL_H = 17, WALL_T = 3, CAP = 1.4;

  /* ---------- small geometry helpers ---------- */

  function Batch() { this.p = []; this.n = []; this.e = []; }
  Batch.prototype.box = function (x0, y0, z0, x1, y1, z1, edges) {
    var p = this.p, n = this.n;
    function quad(a, b, c, d, nx, ny, nz) {
      p.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2], a[0], a[1], a[2], c[0], c[1], c[2], d[0], d[1], d[2]);
      for (var i = 0; i < 6; i++) n.push(nx, ny, nz);
    }
    quad([x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0], 0, 1, 0);
    quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], 0, -1, 0);
    quad([x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1], 1, 0, 0);
    quad([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0], -1, 0, 0);
    quad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], 0, 0, 1);
    quad([x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0], 0, 0, -1);
    if (edges !== false) {
      var e = this.e, c = [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]];
      [[4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7], [0, 1], [1, 2], [2, 3], [3, 0]].forEach(function (s) {
        e.push(c[s[0]][0], c[s[0]][1], c[s[0]][2], c[s[1]][0], c[s[1]][1], c[s[1]][2]);
      });
    }
  };
  Batch.prototype.mesh = function (color, opts) {
    var g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(this.p, 3));
    g.setAttribute("normal", new T.Float32BufferAttribute(this.n, 3));
    var m = new T.Mesh(g, new T.MeshLambertMaterial(Object.assign({ color: color }, opts || {})));
    m.castShadow = true; m.receiveShadow = true;
    return m;
  };
  Batch.prototype.lines = function (color, opacity) {
    var g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(this.e, 3));
    return new T.LineSegments(g, new T.LineBasicMaterial({ color: color, transparent: true, opacity: opacity == null ? 0.55 : opacity }));
  };

  /* text painted flat on the floor (or a roof) */
  function wrapLines(ctx, words, maxW) {
    var lines = [], line = "";
    words.forEach(function (w) {
      var c = line ? line + " " + w : w;
      if (line && ctx.measureText(c).width > maxW) { lines.push(line); line = w; } else line = c;
    });
    if (line) lines.push(line);
    return lines;
  }
  var FONT = "700 {s}px 'Plus Jakarta Sans', 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif";
  function fitText(ctx, text, w, h, maxSize) {
    var words = text.split(/\s+/);
    for (var s = maxSize; s >= 5; s -= 0.5) {
      ctx.font = FONT.replace("{s}", s);
      var lines = wrapLines(ctx, words, w), widest = 0;
      lines.forEach(function (l) { widest = Math.max(widest, ctx.measureText(l).width); });
      if (widest <= w && lines.length * s * 1.18 <= h) return { size: s, lines: lines };
    }
    return { size: 5, lines: wrapLines(ctx, words, w) };
  }
  var measureCtx = document.createElement("canvas").getContext("2d");

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath(); ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }

  /* small pictograms, drawn in a 24 x 24 box */
  var ICON_BG = { gents: "#4f6bd8", ladies: "#c2559a", stairs: "#475569", water: "#0ea5e9", lift: "#475569", duct: "#dc2626", toilet: "#6d63c9" };
  function drawIcon(ctx, kind, x, y, size) {
    ctx.save(); ctx.translate(x, y); ctx.scale(size / 24, size / 24);
    ctx.fillStyle = ICON_BG[kind] || "#475569"; roundRect(ctx, 0, 0, 24, 24, 6); ctx.fill();
    ctx.fillStyle = "#fff"; ctx.strokeStyle = "#fff"; ctx.lineWidth = 2.2; ctx.lineCap = "round"; ctx.lineJoin = "round";
    function head(cx) { ctx.beginPath(); ctx.arc(cx, 6, 2.4, 0, 7); ctx.fill(); }
    if (kind === "gents") {
      head(12); roundRect(ctx, 8.2, 9.2, 7.6, 7, 2); ctx.fill(); ctx.fillRect(9.4, 14, 2.1, 7); ctx.fillRect(12.5, 14, 2.1, 7);
    } else if (kind === "ladies") {
      head(12); ctx.beginPath(); ctx.moveTo(10, 9.2); ctx.lineTo(14, 9.2); ctx.lineTo(17.4, 17); ctx.lineTo(6.6, 17); ctx.closePath(); ctx.fill();
      ctx.fillRect(9.8, 16, 1.8, 5); ctx.fillRect(12.4, 16, 1.8, 5);
    } else if (kind === "toilet") {
      ctx.font = "800 10px Arial, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText("WC", 12, 12.5);
    } else if (kind === "stairs") {
      ctx.beginPath(); ctx.moveTo(4, 19); ctx.lineTo(9, 19); ctx.lineTo(9, 15); ctx.lineTo(13, 15); ctx.lineTo(13, 11); ctx.lineTo(17, 11); ctx.lineTo(17, 6); ctx.lineTo(20, 6); ctx.stroke();
    } else if (kind === "water") {
      ctx.beginPath(); ctx.moveTo(12, 4); ctx.bezierCurveTo(15, 9, 18, 11.5, 18, 14.5); ctx.arc(12, 14.5, 6, 0, Math.PI); ctx.bezierCurveTo(6, 11.5, 9, 9, 12, 4); ctx.fill();
    } else if (kind === "lift") {
      ctx.beginPath(); ctx.moveTo(8, 10); ctx.lineTo(12, 5); ctx.lineTo(16, 10); ctx.moveTo(8, 14); ctx.lineTo(12, 19); ctx.lineTo(16, 14); ctx.stroke();
    } else {
      ctx.fillRect(10.6, 5, 2.8, 9); ctx.beginPath(); ctx.arc(12, 18, 1.8, 0, 7); ctx.fill();
    }
    ctx.restore();
  }

  function canvasPlane(lw, lh, draw, rot) {
    var k = Math.max(3, Math.min(8, 900 / Math.max(lw, lh)));
    var cv = document.createElement("canvas");
    cv.width = Math.ceil(lw * k); cv.height = Math.ceil(lh * k);
    var ctx = cv.getContext("2d");
    ctx.scale(k, k);
    draw(ctx);
    var tex = new T.CanvasTexture(cv);
    tex.anisotropy = 8; tex.minFilter = T.LinearMipmapLinearFilter;
    var m = new T.Mesh(new T.PlaneGeometry(lw, lh), new T.MeshBasicMaterial({
      map: tex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }));
    m.rotation.x = -Math.PI / 2;
    if (rot) m.rotation.z = Math.PI / 2;
    m.renderOrder = 2;
    return m;
  }

  /* opts: maxSize, color, rot, icon (pictogram above the text), pill (background colour) */
  function floorLabel(text, w, h, opts) {
    opts = opts || {};
    var maxSize = opts.maxSize || 17, color = opts.color || "#1e293b";
    var code = /^([A-Z]{1,2}-\d+[A-Z]?)\s+(.+)$/.exec(text), body = code ? code[2] : text;
    var icon = opts.icon ? Math.min(26, w * 0.8, h >= 46 ? h * 0.46 : h) : 0;
    var codeSize = code ? Math.max(6, Math.min(maxSize * 0.82, h * 0.2, w / 4)) : 0;
    var top = icon ? icon + 3 : code ? codeSize * 1.35 : 0;
    var textH = h - top, showText = !icon || textH >= 8;
    var a = fitText(measureCtx, body, w, Math.max(6, textH), maxSize), rot = false;
    if (!icon && !code) {
      if (opts.rot === true) { rot = true; a = fitText(measureCtx, body, h, w, maxSize); }
      else if (opts.rot !== false && h > w * 1.25) {
        var b = fitText(measureCtx, body, h, w, maxSize);
        if (b.size > a.size * 1.3) { a = b; rot = true; }
      }
    }
    var lw = rot ? h : w, lh = rot ? w : h;
    return canvasPlane(lw, lh, function (ctx) {
      var lhgt = a.size * 1.18, block = top + (showText ? a.lines.length * lhgt : 0), y = (lh - block) / 2;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      if (opts.pill) {
        ctx.font = FONT.replace("{s}", a.size);
        var wide = 0; a.lines.forEach(function (l) { wide = Math.max(wide, ctx.measureText(l).width); });
        var pw = Math.min(lw, wide + a.size), ph = Math.min(lh, block + a.size * 0.5);
        ctx.fillStyle = opts.pill; roundRect(ctx, (lw - pw) / 2, (lh - ph) / 2, pw, ph, a.size * 0.45); ctx.fill();
      }
      if (icon) drawIcon(ctx, opts.icon, (lw - icon) / 2, showText ? y : (lh - icon) / 2, icon);
      if (code) {
        ctx.font = FONT.replace("{s}", codeSize); ctx.fillStyle = "#0f766e";
        ctx.fillText(code[1], lw / 2, y + codeSize * 0.6);
      }
      if (!showText) return;
      ctx.font = FONT.replace("{s}", a.size); ctx.fillStyle = color;
      a.lines.forEach(function (l, i) { ctx.fillText(l, lw / 2, y + top + lhgt * (i + 0.5)); });
    }, rot);
  }
  function iconPlane(kind, size) {
    return canvasPlane(size, size, function (ctx) { drawIcon(ctx, kind, 0, 0, size); });
  }

  /* The parts of each rectangle's four sides that are not shared with another rectangle of the set. */
  function outline(rects) {
    var out = [];
    rects.forEach(function (r, i) {
      ["n", "s", "w", "e"].forEach(function (side) {
        var horiz = side === "n" || side === "s";
        var segs = [horiz ? [r.x, r.x + r.w] : [r.y, r.y + r.h]];
        var at = side === "n" ? r.y : side === "s" ? r.y + r.h : side === "w" ? r.x : r.x + r.w;
        rects.forEach(function (o, j) {
          if (i === j) return;
          var lo = horiz ? o.y : o.x, hi = lo + (horiz ? o.h : o.w);
          var covers = (side === "n" || side === "w") ? (lo < at - 0.5 && hi >= at - 0.5) : (lo <= at + 0.5 && hi > at + 0.5);
          if (!covers) return;
          var c0 = horiz ? o.x : o.y, c1 = c0 + (horiz ? o.w : o.h), next = [];
          segs.forEach(function (s) {
            if (c1 <= s[0] || c0 >= s[1]) { next.push(s); return; }
            if (c0 > s[0]) next.push([s[0], c0]);
            if (c1 < s[1]) next.push([c1, s[1]]);
          });
          segs = next;
        });
        segs.forEach(function (s) { out.push({ rect: i, side: side, a: s[0], b: s[1], at: at }); });
      });
    });
    return out;
  }

  /* a flat ribbon along a polyline (world x/z), used for the route and for campus walkways */
  function ribbon(pts, width, y, material, uvPeriod) {
    var pos = [], uv = [], run = 0, hw = width / 2;
    for (var i = 0; i < pts.length - 1; i++) {
      var a = pts[i], b = pts[i + 1], dx = b.x - a.x, dz = b.z - a.z, L = Math.hypot(dx, dz);
      if (L < 0.01) continue;
      var nx = -dz / L * hw, nz = dx / L * hw, u0 = run / (uvPeriod || 1), u1 = (run + L) / (uvPeriod || 1);
      pos.push(a.x + nx, y, a.z + nz, a.x - nx, y, a.z - nz, b.x - nx, y, b.z - nz, a.x + nx, y, a.z + nz, b.x - nx, y, b.z - nz, b.x + nx, y, b.z + nz);
      uv.push(u0, 1, u0, 0, u1, 0, u0, 1, u1, 0, u1, 1);
      run += L;
    }
    var g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
    g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
    g.computeVertexNormals();
    material.side = T.DoubleSide;
    return new T.Mesh(g, material);
  }
  function disc(x, z, r, y, material) {
    var m = new T.Mesh(new T.CircleGeometry(r, 24), material);
    m.rotation.x = -Math.PI / 2; m.position.set(x, y, z);
    return m;
  }

  /* ---------- the map ---------- */

  function Map3D(container) {
    var self = this;
    this.container = container;
    this.ok = true;
    try {
      this.renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
    } catch (err) { this.ok = false; return; }
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = T.PCFSoftShadowMap;
    this.renderer.shadowMap.autoUpdate = false;      // the models are static: draw shadows once per view
    container.appendChild(this.renderer.domElement);
    this.tagLayer = document.createElement("div");
    this.tagLayer.className = "map-tags";
    container.appendChild(this.tagLayer);

    this.scene = new T.Scene();
    this.scene.add(new T.HemisphereLight(0xffffff, 0x97a6bb, 0.72));
    var sun = new T.DirectionalLight(0xfff6e8, 0.42);
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.6; sun.shadow.radius = 3;
    this.sun = sun; this.scene.add(sun); this.scene.add(sun.target);
    this.camera = new T.PerspectiveCamera(32, 1, 20, 60000);
    this.world = new T.Group(); this.scene.add(this.world);
    this.routeGroup = new T.Group(); this.scene.add(this.routeGroup);
    this.ray = new T.Raycaster();
    this.picks = []; this.tags = []; this.pulses = []; this.bobs = [];
    this.cam = { tx: 0, tz: 0, dist: 1500, az: -0.22, pitch: 0.86 };
    this.goal = Object.assign({}, this.cam);
    this.home = Object.assign({}, this.cam);
    this.flat = false;
    this.onPick = null; this.onZoom = null;

    this.arrowTex = (function () {
      var c = document.createElement("canvas"); c.width = 128; c.height = 128;
      var x = c.getContext("2d");
      x.fillStyle = "#14b8a6"; x.fillRect(0, 0, 128, 128);
      x.strokeStyle = "#ffffff"; x.lineWidth = 16; x.lineCap = "round"; x.lineJoin = "round";
      x.beginPath(); x.moveTo(44, 30); x.lineTo(84, 64); x.lineTo(44, 98); x.stroke();
      var t = new T.CanvasTexture(c); t.wrapS = T.RepeatWrapping; t.anisotropy = 8;
      return t;
    })();

    this._bindInput();
    this.resize();
    window.addEventListener("resize", function () { self.resize(); });
    var last = performance.now();
    (function loop(now) {
      requestAnimationFrame(loop);
      if (document.hidden) return;
      var dt = Math.min(0.05, (now - last) / 1000); last = now;
      self._frame(dt, now / 1000);
    })(last);
  }

  Map3D.prototype.resize = function () {
    var w = this.container.clientWidth, h = this.container.clientHeight;
    if (!w || !h) return;
    var rect = this.container.getBoundingClientRect();
    var cssScale = rect.width / w || 1;
    this.renderer.setPixelRatio(Math.max(1, Math.min(2, (window.devicePixelRatio || 1) * cssScale)));
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = w + "px"; this.renderer.domElement.style.height = h + "px";
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
  };

  Map3D.prototype._clear = function (group) {
    group.traverse(function (o) {
      if (o.geometry) o.geometry.dispose();
      if (o.material) [].concat(o.material).forEach(function (m) { if (m.map && !m.map.isShared) m.map.dispose(); m.dispose(); });
    });
    while (group.children.length) group.remove(group.children[0]);
  };

  /* ----- build: one floor of a building ----- */

  /* point the sun at the model and size its shadow box around it */
  Map3D.prototype._light = function (w, h) {
    var r = Math.hypot(w, h) / 2 + 60, c = this.sun.shadow.camera;
    this.sun.position.set(-r * 0.55, r * 1.25, r * 0.7); this.sun.target.position.set(0, 0, 0);
    c.left = -r; c.right = r; c.top = r; c.bottom = -r; c.near = 1; c.far = r * 3.2; c.updateProjectionMatrix();
    this.renderer.shadowMap.needsUpdate = true;
  };

  function slab(g, x0, y0, z0, x1, y1, z1, color) {
    var m = new T.Mesh(new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), new T.MeshLambertMaterial({ color: color }));
    m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
    m.castShadow = true; m.receiveShadow = true; g.add(m);
    return m;
  }

  function poiKind(name) { return /lift/i.test(name) ? "lift" : /water/i.test(name) ? "water" : "duct"; }
  function toiletKind(name) { return /gents/i.test(name) ? "gents" : /ladies|women/i.test(name) ? "ladies" : "toilet"; }

  Map3D.prototype.showFloor = function (f) {
    this._clear(this.world); this.clearRoute();
    this.picks = []; this.view = { kind: "floor", id: f.id, cx: f.bounds.cx, cy: f.bounds.cy, scale: 1 };
    var cx = f.bounds.cx, cy = f.bounds.cy, g = this.world;
    var base = new Batch(), walk = new Batch(), paving = new Batch(), walls = new Batch(), caps = new Batch(), stairs = new Batch(), rails = new Batch(), dim = new Batch();
    function X(x) { return x - cx; } function Z(y) { return y - cy; }
    function plinth(x, y, w, h) { base.box(X(x) - 5, -11, Z(y) - 5, X(x + w) + 5, -4.02, Z(y + h) + 5, false); }
    function wall(seg, door, H) {             // one wall piece from outline(), split around the door
      var t = WALL_T, parts = [[seg.a, seg.b]], horiz = seg.side === "n" || seg.side === "s";
      if (door && seg.rect === 0 && door.side === seg.side && door.width > 0) {
        var mid = horiz ? door.x : door.y, hw = door.width / 2;
        parts = [[seg.a, Math.max(seg.a, mid - hw)], [Math.min(seg.b, mid + hw), seg.b]];
      }
      parts.forEach(function (p) {
        if (p[1] - p[0] < 0.5) return;
        var x0, x1, z0, z1;
        if (horiz) { x0 = X(p[0]); x1 = X(p[1]); z0 = Z(seg.at) - (seg.side === "s" ? t : 0); z1 = z0 + t; }
        else { z0 = Z(p[0]); z1 = Z(p[1]); x0 = X(seg.at) - (seg.side === "e" ? t : 0); x1 = x0 + t; }
        walls.box(x0, 0, z0, x1, H - CAP, z1, false);
        caps.box(x0, H - CAP, z0, x1, H, z1, false);
      });
    }

    // soft shadow of the whole floor plate
    var shade = new T.Mesh(new T.PlaneGeometry(f.bounds.w + 400, f.bounds.h + 400), new T.ShadowMaterial({ opacity: 0.16 }));
    shade.rotation.x = -Math.PI / 2; shade.position.y = -16; shade.receiveShadow = true; g.add(shade);

    f.walk.forEach(function (w) {
      plinth(w[0], w[1], w[2], w[3]);
      (w[4] === "outside" ? paving : walk).box(X(w[0]), -4, Z(w[1]), X(w[0] + w[2]), w[4] === "outside" ? -0.6 : 0, Z(w[1] + w[3]), false);
    });

    f.rooms.forEach(function (r) {
      var parts = [{ x: r.x, y: r.y, w: r.w, h: r.h }].concat(r.extra || []);
      var color = TYPE_COLORS[r.type] || TYPE_COLORS.room;
      parts.forEach(function (p) {
        plinth(p.x, p.y, p.w, p.h);
        var fl = slab(g, X(p.x), -3.95, Z(p.y), X(p.x + p.w), 0.05, Z(p.y + p.h), color);
        fl.userData = { pick: r.selectable ? { kind: "room", id: r.id } : null, color: color };
        if (r.selectable) this.picks.push(fl);
      }, this);
      outline(parts).forEach(function (seg) { wall(seg, r.door && !r.through ? r.door : null, WALL_H); });
      if (r.name) {
        // keep the text clear of the strip of floor hidden behind the front (south) wall
        var hide = Math.min(WALL_H * 0.75, r.h * 0.28), lh = r.h - 2 * WALL_T - 3 - hide;
        var lab = floorLabel(r.name, r.w - 2 * WALL_T - 6, lh, r.type === "toilet" ? { icon: toiletKind(r.name), maxSize: 12 } : {});
        lab.position.set(X(r.x + r.w / 2), 0.4, Z(r.y + WALL_T + 1.5 + lh / 2));
        g.add(lab);
      }
    }, this);

    f.stairs.forEach(function (s) {
      plinth(s.x, s.y, s.w, s.h);
      var d = s.door, side = d ? d.side : "s", N = 9, i;
      stairs.box(X(s.x), -4, Z(s.y), X(s.x + s.w), 0, Z(s.y + s.h), false);
      for (i = 0; i < N; i++) {                               // steps rise away from the corridor
        var t0 = i / N, t1 = (i + 1) / N, hgt = (i + 1) / N * WALL_H * 0.92;
        var m = 3;
        if (side === "s") stairs.box(X(s.x) + m, 0, Z(s.y + s.h - t1 * s.h), X(s.x + s.w) - m, hgt, Z(s.y + s.h - t0 * s.h));
        else if (side === "n") stairs.box(X(s.x) + m, 0, Z(s.y + t0 * s.h), X(s.x + s.w) - m, hgt, Z(s.y + t1 * s.h));
        else if (side === "e") stairs.box(X(s.x + s.w - t1 * s.w), 0, Z(s.y) + m, X(s.x + s.w - t0 * s.w), hgt, Z(s.y + s.h) - m);
        else stairs.box(X(s.x + t0 * s.w), 0, Z(s.y) + m, X(s.x + t1 * s.w), hgt, Z(s.y + s.h) - m);
      }
      var ic = iconPlane("stairs", Math.min(22, s.w * 0.6, s.h * 0.6));
      ic.position.set(X(s.x + s.w / 2), WALL_H + 0.8, Z(s.y + s.h / 2)); g.add(ic);
    });

    (f.voids || []).forEach(function (v) {
      var grass = slab(g, X(v.x), -7, Z(v.y), X(v.x + v.w), -4, Z(v.y + v.h), COL.courtyard);
      grass.castShadow = false;
      base.box(X(v.x) - 1, -11, Z(v.y) - 1, X(v.x + v.w) + 1, -7, Z(v.y + v.h) + 1, false);
      outline([v]).forEach(function (seg) {
        var t = 2, hh = 8;
        if (seg.side === "n") rails.box(X(seg.a), 0, Z(seg.at), X(seg.b), hh, Z(seg.at) + t, false);
        if (seg.side === "s") rails.box(X(seg.a), 0, Z(seg.at) - t, X(seg.b), hh, Z(seg.at), false);
        if (seg.side === "w") rails.box(X(seg.at), 0, Z(seg.a), X(seg.at) + t, hh, Z(seg.b), false);
        if (seg.side === "e") rails.box(X(seg.at) - t, 0, Z(seg.a), X(seg.at), hh, Z(seg.b), false);
      });
      if (v.name) {
        var l = floorLabel(v.name, v.w * 0.6, 40, { maxSize: 22, color: "#3f6a34", rot: false });
        l.position.set(X(v.x + v.w / 2), -3.8, Z(v.y + v.h / 2)); g.add(l);
      }
    });

    // enclosed areas nobody can walk into
    var open = (f.open || []).map(function (o) { return { x: o[0], y: o[1], w: o[2], h: o[3] }; });
    open.forEach(function (o) {
      plinth(o.x, o.y, o.w, o.h);
      slab(g, X(o.x), -7, Z(o.y), X(o.x + o.w), -4, Z(o.y + o.h), COL.open).castShadow = false;
    });
    outline(open).forEach(function (seg) { wall(seg, null, 7); });

    (f.fences || []).forEach(function (q) {
      walls.box(X(q[0]), -4, Z(q[1]), X(q[0] + q[2]), WALL_H - CAP, Z(q[1] + q[3]), false);
      caps.box(X(q[0]), WALL_H - CAP, Z(q[1]), X(q[0] + q[2]), WALL_H, Z(q[1] + q[3]), false);
    });

    if (f.porch) {                                             // curved front of the building
      var P = f.porch, shape = new T.Shape(), n = 28, i;
      shape.moveTo(X(P.cx - P.rx), Z(P.y));
      for (i = 1; i <= n; i++) { var a = Math.PI - Math.PI * i / n; shape.lineTo(X(P.cx + P.rx * Math.cos(a)), Z(P.y + P.ry * Math.sin(a))); }
      var geo = new T.ExtrudeGeometry(shape, { depth: 9, bevelEnabled: false });
      geo.rotateX(Math.PI / 2);
      var porch = new T.Mesh(geo, new T.MeshLambertMaterial({ color: 0xe8edf3, side: T.DoubleSide }));
      porch.position.y = -2; porch.castShadow = true; porch.receiveShadow = true; g.add(porch);
    }

    (f.unmapped || []).forEach(function (u) {
      plinth(u[0], u[1], u[2], u[3]);
      dim.box(X(u[0]), -4, Z(u[1]), X(u[0] + u[2]), 7, Z(u[1] + u[3]));
      if (Math.min(u[2], u[3]) >= 60) {
        var l = floorLabel("MAP PENDING", u[2] - 14, u[3] - 14, { maxSize: 11, color: "#64748b" });
        l.position.set(X(u[0] + u[2] / 2), 7.3, Z(u[1] + u[3] / 2)); g.add(l);
      }
    });

    (f.pois || []).forEach(function (p) {
      var kind = poiKind(p.name), x = X(p.x + p.w / 2), z = Z(p.y + p.h / 2);
      var hgt = kind === "lift" ? WALL_H : kind === "water" ? 8 : 5;
      var color = kind === "lift" ? 0x94a3b8 : kind === "water" ? 0x7dd3fc : 0xfca5a5;
      slab(g, x - p.w / 2, 0, z - p.h / 2, x + p.w / 2, hgt, z + p.h / 2, color);
      var ic = iconPlane(kind, Math.max(9, Math.min(p.w, p.h) - 3));
      ic.position.set(x, hgt + 0.4, z); g.add(ic);
    });

    (f.areaLabels || []).forEach(function (a) {
      var l = floorLabel(a.text, a.rot ? 16 : 200, a.rot ? 200 : 26, { maxSize: a.size || 12, color: "#64748b", rot: !!a.rot });
      l.position.set(X(a.x), 0.3, Z(a.y)); g.add(l);
    });

    (f.entrances || []).forEach(function (en) {
      var l = floorLabel("▲ ENTRANCE", 120, 20, { maxSize: 11, color: "#ffffff", pill: "#0f766e", rot: false });
      l.position.set(X(en.x), f.porch ? 0.6 : 0.3, Z(en.y) + (f.porch ? 12 : -9)); g.add(l);
    });

    g.add(base.mesh(COL.base));
    g.add(walk.mesh(COL.walk));
    if (paving.p.length) g.add(paving.mesh(COL.paving));
    g.add(walls.mesh(COL.wall));
    g.add(caps.mesh(COL.cap));
    g.add(stairs.mesh(COL.stair)); g.add(stairs.lines(COL.edge, 0.4));
    if (rails.p.length) g.add(rails.mesh(0xf8fafc));
    if (dim.p.length) { g.add(dim.mesh(COL.unmapped)); g.add(dim.lines(COL.edge, 0.3)); }

    this._light(f.bounds.w, f.bounds.h);
    this._fitHome(f.bounds.w, f.bounds.h, 0, 0);
  };

  /* ----- build: campus ----- */

  /* distance from a point to a segment, for keeping trees off the walkways */
  function segDist(px, py, a, b) {
    var dx = b[0] - a[0], dy = b[1] - a[1], L = dx * dx + dy * dy;
    var t = L ? Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L)) : 0;
    return Math.hypot(px - a[0] - t * dx, py - a[1] - t * dy);
  }

  function plantTrees(g, C, X, Z) {
    var boxes = [];
    C.blocks.forEach(function (b) {
      b.parts.forEach(function (p) {
        var xs = p.poly.map(function (q) { return q[0]; }), ys = p.poly.map(function (q) { return q[1]; });
        boxes.push([Math.min.apply(null, xs) - 26, Math.min.apply(null, ys) - 26, Math.max.apply(null, xs) + 26, Math.max.apply(null, ys) + 26]);
      });
      if (b.label) boxes.push([b.label.x - 60, b.label.y - 40, b.label.x + 60, b.label.y + 40]);
    });
    var seed = 7;
    function rnd() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    var spots = [];
    for (var y = 30; y < C.H - 20; y += 62) for (var x = 30; x < C.W - 20; x += 62) {
      var px = x + (rnd() - 0.5) * 34, py = y + (rnd() - 0.5) * 34;
      if (rnd() < 0.34) continue;
      // trees only line the walkways and the boundary, so they never suggest a garden that is not there
      var edge = px < 80 || px > C.W - 80 || py < 70 || py > C.H - 70;
      if (!edge && !C.edges.some(function (e) { return segDist(px, py, C.nodes[e[0]], C.nodes[e[1]]) < e[2] / 2 + 62; })) continue;
      if (boxes.some(function (b) { return px > b[0] && px < b[2] && py > b[1] && py < b[3]; })) continue;
      if (Math.hypot(px - C.roundabout.x, py - C.roundabout.y) < C.roundabout.r + 70) continue;
      if (C.edges.some(function (e) { return segDist(px, py, C.nodes[e[0]], C.nodes[e[1]]) < e[2] / 2 + 24; })) continue;
      spots.push([px, py, 0.75 + rnd() * 0.5]);
    }
    var trunk = new T.InstancedMesh(new T.CylinderGeometry(2, 3, 12, 6), new T.MeshLambertMaterial({ color: 0x9a7b5b }), spots.length);
    var crown = new T.InstancedMesh(new T.IcosahedronGeometry(13, 1), new T.MeshLambertMaterial({ color: 0xffffff }), spots.length);
    var m = new T.Matrix4(), col = new T.Color(), greens = [0x6fae6a, 0x83bd72, 0x5e9c62];
    spots.forEach(function (p, i) {
      var s = p[2];
      m.makeScale(s, s, s); m.setPosition(X(p[0]), 6 * s, Z(p[1])); trunk.setMatrixAt(i, m);
      m.makeScale(s, s * 1.1, s); m.setPosition(X(p[0]), 20 * s, Z(p[1])); crown.setMatrixAt(i, m);
      crown.setColorAt(i, col.setHex(greens[i % 3]));
    });
    trunk.castShadow = crown.castShadow = true;
    g.add(trunk); g.add(crown);
  }

  function windowBands(g, poly, h, X, Z) {
    var levels = Math.max(1, Math.round(h / 13));
    var mat = new T.MeshLambertMaterial({ color: COL.glass, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    var area = 0;
    poly.forEach(function (p, i) { var q = poly[(i + 1) % poly.length]; area += p[0] * q[1] - q[0] * p[1]; });
    var out = area > 0 ? 1 : -1, pos = [];
    poly.forEach(function (p, i) {
      var q = poly[(i + 1) % poly.length], dx = q[0] - p[0], dy = q[1] - p[1], L = Math.hypot(dx, dy);
      if (L < 24) return;
      var nx = dy / L * out * 0.6, ny = -dx / L * out * 0.6, ux = dx / L, uy = dy / L;
      for (var k = 0; k < levels; k++) {
        var y0 = h / levels * (k + 0.3), y1 = h / levels * (k + 0.75);
        for (var d = 10; d + 14 <= L - 8; d += 22) {
          var ax = X(p[0] + ux * d + nx), az = Z(p[1] + uy * d + ny), bx = X(p[0] + ux * (d + 14) + nx), bz = Z(p[1] + uy * (d + 14) + ny);
          pos.push(ax, y0, az, bx, y0, bz, bx, y1, bz, ax, y0, az, bx, y1, bz, ax, y1, az);
        }
      }
    });
    if (!pos.length) return;
    var geo = new T.BufferGeometry();
    geo.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
    geo.computeVertexNormals();
    g.add(new T.Mesh(geo, mat));
  }

  Map3D.prototype.showCampus = function (C, hereBlockId) {
    this._clear(this.world); this.clearRoute();
    this.picks = []; this.view = { kind: "campus", id: "campus", cx: C.W / 2, cy: C.H / 2, scale: 3 };
    var cx = C.W / 2, cy = C.H / 2, g = this.world, self = this;
    function X(x) { return x - cx; } function Z(y) { return y - cy; }

    var shade = new T.Mesh(new T.PlaneGeometry(C.W + 900, C.H + 900), new T.ShadowMaterial({ opacity: 0.14 }));
    shade.rotation.x = -Math.PI / 2; shade.position.y = -30; shade.receiveShadow = true; g.add(shade);
    slab(g, -C.W / 2 - 80, -18, -C.H / 2 - 80, C.W / 2 + 80, -1, C.H / 2 + 80, COL.lawn);

    // walkways: kerb underneath, surface on top
    var kerbMat = new T.MeshLambertMaterial({ color: COL.kerb }), roadMat = new T.MeshLambertMaterial({ color: COL.road }),
      dashMat = new T.MeshBasicMaterial({ color: 0xffffff }), nodeW = {};
    function P(id) { return { x: X(C.nodes[id][0]), z: Z(C.nodes[id][1]) }; }
    function addRoad(m) { m.receiveShadow = true; g.add(m); }
    C.edges.forEach(function (e) {
      addRoad(ribbon([P(e[0]), P(e[1])], e[2] + 7, 0.15, kerbMat));
      addRoad(ribbon([P(e[0]), P(e[1])], e[2], 0.6, roadMat));
      nodeW[e[0]] = Math.max(nodeW[e[0]] || 0, e[2]); nodeW[e[1]] = Math.max(nodeW[e[1]] || 0, e[2]);
    });
    Object.keys(nodeW).forEach(function (id) {
      var p = P(id);
      addRoad(disc(p.x, p.z, nodeW[id] / 2 + 3.5, 0.15, kerbMat)); addRoad(disc(p.x, p.z, nodeW[id] / 2, 0.6, roadMat));
    });
    C.edges.forEach(function (e) {                              // dashed centre line on the wider roads
      if (e[2] < 40 || (C.nodes[e[0]][2] && C.nodes[e[1]][2])) return;
      var a = P(e[0]), b = P(e[1]), L = Math.hypot(b.x - a.x, b.z - a.z), ux = (b.x - a.x) / L, uz = (b.z - a.z) / L;
      for (var d = 22; d + 14 < L - 12; d += 30) {
        g.add(ribbon([{ x: a.x + ux * d, z: a.z + uz * d }, { x: a.x + ux * (d + 14), z: a.z + uz * (d + 14) }], 3, 0.8, dashMat));
      }
    });

    var rb = C.roundabout;
    function cyl(r, h, y, color) {
      var m = new T.Mesh(new T.CylinderGeometry(r, r, h, 44), new T.MeshLambertMaterial({ color: color }));
      m.position.set(X(rb.x), y, Z(rb.y)); m.castShadow = true; m.receiveShadow = true; g.add(m);
    }
    cyl(rb.r, 6, 3, 0xe9e4da); cyl(rb.r * 0.84, 7, 3.6, COL.field); cyl(rb.r * 0.46, 9, 4.6, 0xe9e4da);
    cyl(rb.r * 0.38, 10, 5.2, COL.water); cyl(rb.r * 0.08, 26, 13, 0xf8fafc); cyl(rb.r * 0.17, 3, 24, COL.water);

    plantTrees(g, C, X, Z);

    C.blocks.forEach(function (b) {
      var here = b.id === hereBlockId, pal = BLOCK_COLORS[b.id] || [0xc7cfda, 0xeef1f5];
      var roof = b.flat ? COL.field : here ? COL.blockHere : pal[0], side = b.flat ? 0x86b56b : pal[1];
      b.parts.forEach(function (p) {
        var h = p.height || b.height;
        var shape = new T.Shape(p.poly.map(function (q) { return new T.Vector2(X(q[0]), Z(q[1])); }));
        if (p.hole) shape.holes.push(new T.Path(p.hole.map(function (q) { return new T.Vector2(X(q[0]), Z(q[1])); })));
        var geo = new T.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false });
        geo.rotateX(Math.PI / 2); geo.translate(0, h, 0);
        var m = new T.Mesh(geo, [new T.MeshLambertMaterial({ color: roof, side: T.DoubleSide }), new T.MeshLambertMaterial({ color: side, side: T.DoubleSide })]);
        m.userData = { pick: { kind: "block", id: b.id }, color: [roof, side] };
        m.castShadow = true; m.receiveShadow = true;
        g.add(m); self.picks.push(m);
        g.add(new T.LineSegments(new T.EdgesGeometry(geo, 25), new T.LineBasicMaterial({ color: COL.edge, transparent: true, opacity: 0.35 })));
        if (!b.flat && h >= 14) windowBands(g, p.poly, h, X, Z);
      });
      if (b.flat) {                                             // running track on the playground
        var c = b.label, track = new T.Mesh(new T.RingGeometry(0.82, 1, 64), new T.MeshBasicMaterial({ color: 0xe7a17d, side: T.DoubleSide }));
        track.rotation.x = -Math.PI / 2; track.scale.set(215, 205, 1); track.position.set(X(c.x), b.height + 0.4, Z(c.y)); g.add(track);
      }
      if (b.marker) {                                           // gate pillars and arch
        [-42, 42].forEach(function (dz) { slab(g, X(14) - 9, 0, Z(632 + dz) - 9, X(14) + 9, 46, Z(632 + dz) + 9, 0xd9826a); });
        slab(g, X(14) - 6, 38, Z(632) - 48, X(14) + 6, 48, Z(632) + 48, 0xf6efe4);
      }
      function put(text, L, h) {
        var long = text.length * L.size * 0.64 + 40;
        var l = floorLabel(text, L.rot ? L.size * 1.9 : Math.min(long, 390), L.rot ? long : L.size * (text.length > 16 ? 3 : 2),
          { maxSize: L.size, color: "#0f172a", pill: "rgba(255,255,255,0.92)", rot: !!L.rot });
        l.position.set(X(L.x), h + 1, Z(L.y)); g.add(l);
      }
      if (b.label) put(b.short, b.label, b.flat ? b.height : b.marker ? 0 : b.height);
      if (b.label2) put(b.label2.text, b.label2, b.height);
    });

    this._light(C.W + 160, C.H + 160);
    this._fitHome(C.W, C.H, 0, 0);
  };

  /* ----- selection highlight ----- */
  Map3D.prototype.highlight = function (pickId, asDest) {
    this.picks.forEach(function (m) {
      var on = m.userData.pick && m.userData.pick.id === pickId;
      var mats = [].concat(m.material), base = [].concat(m.userData.color);
      mats.forEach(function (mat, i) {
        mat.color.setHex(on ? (asDest ? COL.dest : COL.select) : base[i]);
      });
    });
  };

  /* ----- route + pins ----- */
  Map3D.prototype.clearRoute = function () {
    this._clear(this.routeGroup);
    this.tags.forEach(function (t) { t.el.remove(); });
    this.tags = []; this.pulses = []; this.bobs = [];
  };

  Map3D.prototype._pin = function (x, z, color, s, bob) {
    var grp = new T.Group();
    var mat = new T.MeshLambertMaterial({ color: color });
    var cone = new T.Mesh(new T.ConeGeometry(6.5 * s, 17 * s, 20), mat); cone.rotation.x = Math.PI; cone.position.y = 8.5 * s; grp.add(cone);
    var ball = new T.Mesh(new T.SphereGeometry(8.5 * s, 22, 16), mat); ball.position.y = 21 * s; grp.add(ball);
    var dot = new T.Mesh(new T.SphereGeometry(3.4 * s, 14, 10), new T.MeshBasicMaterial({ color: 0xffffff })); dot.position.set(0, 21 * s, 6.6 * s); grp.add(dot);
    var ring = new T.Mesh(new T.RingGeometry(7 * s, 9.5 * s, 32), new T.MeshBasicMaterial({ color: color, transparent: true, opacity: 0.7, depthWrite: false }));
    ring.rotation.x = -Math.PI / 2; ring.position.set(x, 1.8, z); ring.renderOrder = 4;
    this.routeGroup.add(ring); this.pulses.push(ring);
    grp.position.set(x, 1.5, z);
    this.routeGroup.add(grp);
    if (bob) this.bobs.push(grp);
    return grp;
  };

  Map3D.prototype._tag = function (text, x, y, z, cls) {
    var el = document.createElement("div");
    el.className = "map-tag " + (cls || ""); el.textContent = text;
    this.tagLayer.appendChild(el);
    this.tags.push({ el: el, v: new T.Vector3(x, y, z) });
  };

  /* pts: plan coordinates. opts: {startTag, endTag, startKind:"robot"|"dot", endKind:"dest"|"dot", fit} */
  Map3D.prototype.setRoute = function (pts, opts) {
    this.clearRoute();
    if (!pts || !pts.length) return;
    opts = opts || {};
    var v = this.view, s = v.scale, self = this;
    var w = pts.map(function (p) { return { x: p.x - v.cx, z: p.y - v.cy }; });
    if (w.length > 1) {
      var under = new T.MeshBasicMaterial({ color: 0xffffff }), over = new T.MeshBasicMaterial({ map: this.arrowTex });
      this.arrowTex.isShared = true;
      this.routeGroup.add(ribbon(w, 11 * s, 0.9, under));
      var r = ribbon(w, 7.5 * s, 1.2, over, 15 * s); this.routeGroup.add(r);
      w.forEach(function (p, i) {
        self.routeGroup.add(disc(p.x, p.z, 5.5 * s, 0.92, under));
        if (i > 0 && i < w.length - 1) self.routeGroup.add(disc(p.x, p.z, 3.75 * s, 1.22, new T.MeshBasicMaterial({ color: 0x14b8a6 })));
      });
    }
    var a = w[0], b = w[w.length - 1];
    if (opts.startKind === "robot") this._pin(a.x, a.z, 0x0d9488, s, false);
    else this.routeGroup.add(disc(a.x, a.z, 6 * s, 1.4, new T.MeshBasicMaterial({ color: 0x0d9488 })));
    if (opts.startTag) this._tag(opts.startTag, a.x, opts.startKind === "robot" ? 40 * s : 24 * s, a.z, "tag-start");
    if (w.length > 1) {
      if (opts.endKind === "dest") this._pin(b.x, b.z, 0xff4d67, s, true);
      else this.routeGroup.add(disc(b.x, b.z, 6 * s, 1.4, new T.MeshBasicMaterial({ color: 0xff4d67 })));
      if (opts.endTag) this._tag(opts.endTag, b.x, opts.endKind === "dest" ? 46 * s : 24 * s, b.z, "tag-end");
    }
    if (opts.fit !== false && w.length > 1) {
      var x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
      w.forEach(function (p) { x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); z0 = Math.min(z0, p.z); z1 = Math.max(z1, p.z); });
      var pad = 190 * s, mw = Math.max(x1 - x0 + pad, Math.min(this.span.w * 0.4, 520 * s)), mh = Math.max(z1 - z0 + pad, Math.min(this.span.h * 0.5, 330 * s));
      var d = Math.min(this.home.dist, this._fitDist(mw, mh, this.goal.az, this.flat ? 1.5 : this.goal.pitch));
      this.goal.tx = (x0 + x1) / 2; this.goal.tz = (z0 + z1) / 2 + mh * 0.06; this.goal.dist = d;
    }
  };

  /* ----- camera ----- */
  Map3D.prototype._lens = function () {
    var fov = this.flat ? 12 : 32;
    if (this.camera.fov !== fov) { this.camera.fov = fov; this.camera.updateProjectionMatrix(); }
    // in top view the walls are squashed so the floor reads like a plan
    var sy = this.flat && this.view && this.view.kind === "floor" ? 0.3 : 1;
    if (this.world.scale.y !== sy) { this.world.scale.y = sy; this.renderer.shadowMap.needsUpdate = true; }
  };
  Map3D.prototype._place = function (c) {
    var cp = Math.cos(c.pitch), sp = Math.sin(c.pitch);
    this.camera.position.set(c.tx + c.dist * Math.sin(c.az) * cp, c.dist * sp, c.tz + c.dist * Math.cos(c.az) * cp);
    this.camera.up.set(0, 1, 0);
    if (c.pitch > 1.5) this.camera.up.set(-Math.sin(c.az), 0, -Math.cos(c.az));
    this.camera.lookAt(c.tx, 0, c.tz);
    this.camera.updateMatrixWorld();
  };

  Map3D.prototype._fitDist = function (w, h, az, pitch) {
    var cam = this.camera, self = this, lo = 50, hi = 40000, v = new T.Vector3();
    var corners = [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]];
    function fits(d) {
      self._place({ tx: 0, tz: 0, dist: d, az: az, pitch: pitch });
      cam.updateMatrixWorld(); cam.matrixWorldInverse.copy(cam.matrixWorld).invert();
      return corners.every(function (c) {
        return [0, WALL_H].every(function (y) { v.set(c[0], y, c[1]).project(cam); return Math.abs(v.x) < 0.96 && Math.abs(v.y) < 0.9; });
      });
    }
    for (var i = 0; i < 26; i++) { var mid = (lo + hi) / 2; if (fits(mid)) hi = mid; else lo = mid; }
    this._place(this.cam);
    return hi;
  };

  Map3D.prototype._fitHome = function (w, h, tx, tz) {
    this.resize(); this._lens();
    var pitch = this.flat ? 1.5 : 0.86, az = this.flat ? 0 : -0.22;
    this.home = { tx: tx, tz: tz, az: az, pitch: pitch, dist: this._fitDist(w, h, az, pitch) };
    this.span = { w: w, h: h };
    this.goal = Object.assign({}, this.home); this.cam = Object.assign({}, this.home);
    this._emitZoom();
  };

  Map3D.prototype.resetView = function () {
    this._lens();
    this.home.pitch = this.flat ? 1.5 : 0.86; this.home.az = this.flat ? 0 : -0.22;
    this.home.dist = this._fitDist(this.span.w, this.span.h, this.home.az, this.home.pitch);
    this.goal = Object.assign({}, this.home); this._emitZoom();
  };
  Map3D.prototype.setFlat = function (flat) { this.flat = flat; this.resetView(); this.cam = Object.assign({}, this.goal); };
  Map3D.prototype.zoomBy = function (f) {
    this.goal.dist = Math.max(this.home.dist * 0.16, Math.min(this.home.dist * 1.5, this.goal.dist * f)); this._emitZoom();
  };
  Map3D.prototype.rotateBy = function (d) {
    if (this.flat) return;
    this.goal.az = Math.max(-1.15, Math.min(1.15, this.goal.az + d));
  };
  Map3D.prototype.tiltBy = function (d) {
    if (this.flat) return;
    this.goal.pitch = Math.max(0.5, Math.min(1.35, this.goal.pitch + d));
  };
  Map3D.prototype.focus = function (x, y, zoomFactor) {
    this.goal.tx = x - this.view.cx; this.goal.tz = y - this.view.cy;
    if (zoomFactor) this.goal.dist = Math.min(this.goal.dist, this.home.dist * zoomFactor);
    this._emitZoom();
  };
  Map3D.prototype._emitZoom = function () { if (this.onZoom) this.onZoom(Math.round(this.home.dist / this.goal.dist * 100)); };

  Map3D.prototype._frame = function (dt, time) {
    var c = this.cam, g = this.goal, k = 1 - Math.exp(-dt * 9);
    ["tx", "tz", "dist", "az", "pitch"].forEach(function (p) { c[p] += (g[p] - c[p]) * k; });
    this._place(c);
    this.arrowTex.offset.x -= dt * 1.6;
    this.pulses.forEach(function (r, i) { var t = (time * 0.9 + i * 0.4) % 1; r.scale.setScalar(1 + t * 1.6); r.material.opacity = 0.75 * (1 - t); });
    this.bobs.forEach(function (b) { b.position.y = 1.5 + Math.abs(Math.sin(time * 3)) * 7; });
    this.renderer.render(this.scene, this.camera);
    var w = this.container.clientWidth, h = this.container.clientHeight, v = new T.Vector3();
    this.tags.forEach(function (t) {
      v.copy(t.v).project(this.camera);
      var x = (v.x * 0.5 + 0.5) * w, y = (-v.y * 0.5 + 0.5) * h;
      t.el.style.transform = "translate(" + x.toFixed(1) + "px," + y.toFixed(1) + "px) translate(-50%,-100%)";
      t.el.style.display = (v.z > 1 || x < -40 || x > w + 40 || y < 0 || y > h + 30) ? "none" : "";
    }, this);
  };

  /* ----- input: drag = move, pinch / wheel = zoom, tap = pick, right-drag or Shift-drag = rotate ----- */
  Map3D.prototype._ndc = function (e) {
    var r = this.renderer.domElement.getBoundingClientRect();
    return new T.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  };
  Map3D.prototype._ground = function (e) {
    this.ray.setFromCamera(this._ndc(e), this.camera);
    var o = this.ray.ray.origin, d = this.ray.ray.direction;
    if (Math.abs(d.y) < 1e-4) return null;
    var t = -o.y / d.y;
    return t > 0 ? { x: o.x + d.x * t, z: o.z + d.z * t } : null;
  };
  Map3D.prototype._bindInput = function () {
    var self = this, el = this.renderer.domElement, ptrs = {}, mode = null, start = null, moved = 0, pinch0 = 0, dist0 = 0;
    el.style.touchAction = "none";
    function count() { return Object.keys(ptrs).length; }
    el.addEventListener("contextmenu", function (e) { e.preventDefault(); });
    el.addEventListener("pointerdown", function (e) {
      try { el.setPointerCapture(e.pointerId); } catch (x) {}
      ptrs[e.pointerId] = { x: e.clientX, y: e.clientY };
      if (count() === 1) {
        mode = (e.button === 2 || e.shiftKey) ? "rotate" : "pan";
        moved = 0; start = { x: e.clientX, y: e.clientY, g: self._ground(e), az: self.goal.az, pitch: self.goal.pitch };
        self.cam = Object.assign({}, self.cam); self.goal = Object.assign({}, self.cam, { dist: self.goal.dist });
      } else if (count() === 2) {
        mode = "pinch"; var k = Object.keys(ptrs);
        pinch0 = Math.hypot(ptrs[k[0]].x - ptrs[k[1]].x, ptrs[k[0]].y - ptrs[k[1]].y); dist0 = self.goal.dist; moved = 99;
      }
    });
    el.addEventListener("pointermove", function (e) {
      if (!ptrs[e.pointerId]) return;
      ptrs[e.pointerId] = { x: e.clientX, y: e.clientY };
      if (mode === "pinch" && count() === 2) {
        var k = Object.keys(ptrs), d = Math.hypot(ptrs[k[0]].x - ptrs[k[1]].x, ptrs[k[0]].y - ptrs[k[1]].y);
        if (d > 5) { self.goal.dist = Math.max(self.home.dist * 0.16, Math.min(self.home.dist * 1.5, dist0 * pinch0 / d)); self._emitZoom(); }
        return;
      }
      moved = Math.max(moved, Math.hypot(e.clientX - start.x, e.clientY - start.y));
      if (moved < 7) return;
      if (mode === "rotate") {
        self.goal.az = Math.max(-1.15, Math.min(1.15, start.az - (e.clientX - start.x) * 0.006));
        if (!self.flat) self.goal.pitch = Math.max(0.5, Math.min(1.35, start.pitch + (e.clientY - start.y) * 0.005));
      } else if (mode === "pan" && start.g) {
        self._place(self.cam);
        var p = self._ground(e);
        if (p) {
          var lim = Math.max(self.span.w, self.span.h) * 0.75;
          self.cam.tx = Math.max(-lim, Math.min(lim, self.cam.tx + start.g.x - p.x));
          self.cam.tz = Math.max(-lim, Math.min(lim, self.cam.tz + start.g.z - p.z));
          self.goal.tx = self.cam.tx; self.goal.tz = self.cam.tz;
        }
      }
    });
    function up(e) {
      if (!ptrs[e.pointerId]) return;
      delete ptrs[e.pointerId];
      if (mode !== "pinch" && moved < 7 && e.type === "pointerup") {
        self.ray.setFromCamera(self._ndc(e), self.camera);
        var hit = self.ray.intersectObjects(self.picks, false)[0];
        if (hit && self.onPick) self.onPick(hit.object.userData.pick);
      }
      if (count() === 0) mode = null;
    }
    el.addEventListener("pointerup", up); el.addEventListener("pointercancel", up);
    el.addEventListener("wheel", function (e) { e.preventDefault(); self.zoomBy(e.deltaY < 0 ? 0.88 : 1.14); }, { passive: false });
  };

  Map3D.TYPE_COLORS = TYPE_COLORS;
  Map3D.BLOCK_COLORS = BLOCK_COLORS;
  window.PunchMap3D = Map3D;
})();
