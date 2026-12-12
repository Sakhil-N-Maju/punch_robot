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
    room: 0xf6eed8, lab: 0xa9dde4, lecture: 0xdfe9a4, office: 0xa9d9b6, admin: 0xf3c3c7,
    toilet: 0xf2a79f, hall: 0xf7d6a6, service: 0xdcd6ef
  };
  var COL = {
    wall: 0xffffff, base: 0xf2f4f5, walk: 0xcfd5db, stair: 0xe6e9ec, edge: 0x5f6b76,
    courtyard: 0xb6d48c, unmapped: 0xd3d8dd, select: 0x2dd4bf, dest: 0xff7a8a,
    block: 0xd9d0c1, blockHere: 0xbfe9e2, path: 0xcbc3b2, grass: 0xe4ecdb, field: 0xa9cf8f, water: 0xc7d3e0
  };
  var WALL_H = 17, WALL_T = 3;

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
  var FONT = "700 {s}px 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif";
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

  function floorLabel(text, w, h, opts) {
    opts = opts || {};
    var maxSize = opts.maxSize || 17, a = fitText(measureCtx, text, w, h, maxSize), rot = false;
    if (opts.rot === true) { rot = true; a = fitText(measureCtx, text, h, w, maxSize); }
    else if (opts.rot !== false && h > w * 1.25) {
      var b = fitText(measureCtx, text, h, w, maxSize);
      if (b.size > a.size * 1.3) { a = b; rot = true; }
    }
    var lw = rot ? h : w, lh = rot ? w : h;
    var k = Math.max(3, Math.min(8, 900 / Math.max(lw, lh)));
    var cv = document.createElement("canvas");
    cv.width = Math.ceil(lw * k); cv.height = Math.ceil(lh * k);
    var ctx = cv.getContext("2d");
    ctx.scale(k, k);
    ctx.font = FONT.replace("{s}", a.size);
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillStyle = opts.color || "#22313d";
    var lhgt = a.size * 1.18, y0 = lh / 2 - (a.lines.length - 1) * lhgt / 2;
    a.lines.forEach(function (l, i) { ctx.fillText(l, lw / 2, y0 + i * lhgt); });
    var tex = new T.CanvasTexture(cv);
    tex.anisotropy = 8; tex.minFilter = T.LinearMipmapLinearFilter;
    var m = new T.Mesh(new T.PlaneGeometry(lw, lh), new T.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false }));
    m.rotation.x = -Math.PI / 2;
    if (rot) m.rotation.z = Math.PI / 2;
    m.renderOrder = 2;
    return m;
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
    container.appendChild(this.renderer.domElement);
    this.tagLayer = document.createElement("div");
    this.tagLayer.className = "map-tags";
    container.appendChild(this.tagLayer);

    this.scene = new T.Scene();
    this.scene.add(new T.HemisphereLight(0xffffff, 0x8c98a3, 0.66));
    var sun = new T.DirectionalLight(0xffffff, 0.4); sun.position.set(-0.6, 1, 0.8); this.scene.add(sun);
    this.camera = new T.PerspectiveCamera(32, 1, 5, 20000);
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
      if (o.material) { if (o.material.map && !o.material.map.isShared) o.material.map.dispose(); o.material.dispose(); }
    });
    while (group.children.length) group.remove(group.children[0]);
  };

  /* ----- build: one floor of a building ----- */
  Map3D.prototype.showFloor = function (f) {
    this._clear(this.world); this.clearRoute();
    this.picks = []; this.view = { kind: "floor", id: f.id, cx: f.bounds.cx, cy: f.bounds.cy, scale: 1 };
    var cx = f.bounds.cx, cy = f.bounds.cy, g = this.world;
    var base = new Batch(), walk = new Batch(), walls = new Batch(), stairs = new Batch(), rails = new Batch(), dim = new Batch();
    function X(x) { return x - cx; } function Z(y) { return y - cy; }

    f.walk.forEach(function (w) {
      base.box(X(w[0]) - 5, -11, Z(w[1]) - 5, X(w[0] + w[2]) + 5, -4.02, Z(w[1] + w[3]) + 5, false);
      walk.box(X(w[0]), -4, Z(w[1]), X(w[0] + w[2]), 0, Z(w[1] + w[3]), false);
    });

    f.rooms.forEach(function (r) {
      base.box(X(r.x) - 5, -11, Z(r.y) - 5, X(r.x + r.w) + 5, -4.02, Z(r.y + r.h) + 5, false);
      var fl = new T.Mesh(new T.BoxGeometry(r.w, 4, r.h), new T.MeshLambertMaterial({ color: TYPE_COLORS[r.type] || TYPE_COLORS.room }));
      fl.position.set(X(r.x + r.w / 2), -2 + 0.05, Z(r.y + r.h / 2));
      fl.userData = { pick: r.selectable ? { kind: "room", id: r.id } : null, color: fl.material.color.getHex() };
      g.add(fl); if (r.selectable) this.picks.push(fl);
      wallsFor(walls, r, X, Z, r.door, WALL_H);
      if (r.name) {
        // keep the text clear of the strip of floor hidden behind the front (south) wall
        var hide = Math.min(WALL_H * 0.75, r.h * 0.28), lh = r.h - 2 * WALL_T - 3 - hide;
        var lab = floorLabel(r.name, r.w - 2 * WALL_T - 6, lh);
        lab.position.set(X(r.x + r.w / 2), 0.35, Z(r.y + WALL_T + 1.5 + lh / 2));
        g.add(lab);
      }
    }, this);

    f.stairs.forEach(function (s) {
      base.box(X(s.x) - 5, -11, Z(s.y) - 5, X(s.x + s.w) + 5, -4.02, Z(s.y + s.h) + 5, false);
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
    });

    (f.voids || []).forEach(function (v) {
      var grass = new T.Mesh(new T.BoxGeometry(v.w, 3, v.h), new T.MeshLambertMaterial({ color: COL.courtyard }));
      grass.position.set(X(v.x + v.w / 2), -5.5, Z(v.y + v.h / 2)); g.add(grass);
      base.box(X(v.x) - 1, -11, Z(v.y) - 1, X(v.x + v.w) + 1, -7, Z(v.y + v.h) + 1, false);
      var t = 2, hh = 8;
      rails.box(X(v.x), 0, Z(v.y), X(v.x + v.w), hh, Z(v.y) + t); rails.box(X(v.x), 0, Z(v.y + v.h) - t, X(v.x + v.w), hh, Z(v.y + v.h));
      rails.box(X(v.x), 0, Z(v.y) + t, X(v.x) + t, hh, Z(v.y + v.h) - t); rails.box(X(v.x + v.w) - t, 0, Z(v.y) + t, X(v.x + v.w), hh, Z(v.y + v.h) - t);
      if (v.name) {
        var l = floorLabel(v.name, v.w * 0.6, 40, { maxSize: 22, color: "#3f6a34", rot: false });
        l.position.set(X(v.x + v.w / 2), -3.9, Z(v.y + v.h / 2)); g.add(l);
      }
    });

    (f.unmapped || []).forEach(function (u) {
      base.box(X(u[0]) - 5, -11, Z(u[1]) - 5, X(u[0] + u[2]) + 5, -4.02, Z(u[1] + u[3]) + 5, false);
      dim.box(X(u[0]), -4, Z(u[1]), X(u[0] + u[2]), 7, Z(u[1] + u[3]));
      if (Math.min(u[2], u[3]) >= 60) {
        var l = floorLabel("MAP PENDING", u[2] - 14, u[3] - 14, { maxSize: 11, color: "#7c8792" });
        l.position.set(X(u[0] + u[2] / 2), 7.3, Z(u[1] + u[3] / 2)); g.add(l);
      }
    });

    (f.pois || []).forEach(function (p) {
      var isLift = /lift/i.test(p.name);
      var b = new T.Mesh(new T.BoxGeometry(p.w, isLift ? WALL_H : 10, p.h), new T.MeshLambertMaterial({ color: isLift ? 0x9fb0c0 : 0x7cc7ea }));
      b.position.set(X(p.x + p.w / 2), (isLift ? WALL_H : 10) / 2, Z(p.y + p.h / 2)); g.add(b);
      var e = new T.LineSegments(new T.EdgesGeometry(b.geometry), new T.LineBasicMaterial({ color: COL.edge, transparent: true, opacity: 0.5 }));
      e.position.copy(b.position); g.add(e);
      var l = floorLabel(p.name.toUpperCase(), p.w - 2, p.h - 2, { maxSize: 9, color: "#1f2d3a", rot: false });
      l.position.set(b.position.x, (isLift ? WALL_H : 10) + 0.3, b.position.z); g.add(l);
    });

    (f.areaLabels || []).forEach(function (a) {
      var l = floorLabel(a.text, a.rot ? 16 : 200, a.rot ? 200 : 26, { maxSize: a.size || 12, color: "#6b7785", rot: !!a.rot });
      l.position.set(X(a.x), 0.3, Z(a.y)); g.add(l);
    });

    (f.entrances || []).forEach(function (en) {
      var l = floorLabel("ENTRANCE ▼", 120, 18, { maxSize: 11, color: "#0f766e", rot: false });
      l.position.set(X(en.x), 0.3, Z(en.y) - 9); g.add(l);
    });

    g.add(base.mesh(COL.base));
    g.add(walk.mesh(COL.walk));
    g.add(walls.mesh(COL.wall)); g.add(walls.lines(COL.edge, 0.5));
    g.add(stairs.mesh(COL.stair)); g.add(stairs.lines(COL.edge, 0.45));
    if (rails.p.length) { g.add(rails.mesh(0xf4f6f4)); g.add(rails.lines(COL.edge, 0.35)); }
    if (dim.p.length) { g.add(dim.mesh(COL.unmapped)); g.add(dim.lines(COL.edge, 0.3)); }

    this._fitHome(f.bounds.w, f.bounds.h, 0, 0);
  };

  function wallsFor(batch, r, X, Z, door, H) {
    var t = WALL_T, x0 = X(r.x), x1 = X(r.x + r.w), z0 = Z(r.y), z1 = Z(r.y + r.h);
    function run(side, a0, a1) {            // one wall, optionally split around the door
      var segs = [[a0, a1]];
      if (door && door.side === side && door.width > 0) {
        var mid = (side === "n" || side === "s") ? X(door.x) : Z(door.y), hw = door.width / 2;
        segs = [[a0, Math.max(a0, mid - hw)], [Math.min(a1, mid + hw), a1]];
      }
      segs.forEach(function (s) {
        if (s[1] - s[0] < 0.5) return;
        if (side === "n") batch.box(s[0], 0, z0, s[1], H, z0 + t);
        if (side === "s") batch.box(s[0], 0, z1 - t, s[1], H, z1);
        if (side === "w") batch.box(x0, 0, s[0], x0 + t, H, s[1]);
        if (side === "e") batch.box(x1 - t, 0, s[0], x1, H, s[1]);
      });
    }
    run("n", x0, x1); run("s", x0, x1); run("w", z0 + t, z1 - t); run("e", z0 + t, z1 - t);
  }

  /* ----- build: campus ----- */
  Map3D.prototype.showCampus = function (C, hereBlockId) {
    this._clear(this.world); this.clearRoute();
    this.picks = []; this.view = { kind: "campus", id: "campus", cx: C.W / 2, cy: C.H / 2, scale: 3 };
    var cx = C.W / 2, cy = C.H / 2, g = this.world, self = this;
    function X(x) { return x - cx; } function Z(y) { return y - cy; }

    var lawn = new T.Mesh(new T.BoxGeometry(C.W + 160, 10, C.H + 160), new T.MeshLambertMaterial({ color: COL.grass }));
    lawn.position.set(0, -6, 0); g.add(lawn);
    var le = new T.LineSegments(new T.EdgesGeometry(lawn.geometry), new T.LineBasicMaterial({ color: COL.edge, transparent: true, opacity: 0.3 }));
    le.position.copy(lawn.position); g.add(le);

    var pathMat = new T.MeshBasicMaterial({ color: COL.path }), nodeW = {};
    C.edges.forEach(function (e) {
      var a = C.nodes[e[0]], b = C.nodes[e[1]];
      g.add(ribbon([{ x: X(a[0]), z: Z(a[1]) }, { x: X(b[0]), z: Z(b[1]) }], e[2], 0.25, pathMat));
      nodeW[e[0]] = Math.max(nodeW[e[0]] || 0, e[2]); nodeW[e[1]] = Math.max(nodeW[e[1]] || 0, e[2]);
    });
    Object.keys(nodeW).forEach(function (id) { g.add(disc(X(C.nodes[id][0]), Z(C.nodes[id][1]), nodeW[id] / 2, 0.25, pathMat)); });

    var rb = C.roundabout;
    var isl = new T.Mesh(new T.CylinderGeometry(rb.r, rb.r, 5, 40), new T.MeshLambertMaterial({ color: COL.water }));
    isl.position.set(X(rb.x), 2.5, Z(rb.y)); g.add(isl);
    var isl2 = new T.Mesh(new T.CylinderGeometry(rb.r * 0.62, rb.r * 0.62, 7, 40), new T.MeshLambertMaterial({ color: COL.field }));
    isl2.position.set(X(rb.x), 3.5, Z(rb.y)); g.add(isl2);

    C.blocks.forEach(function (b) {
      var here = b.id === hereBlockId, color = b.flat ? COL.field : here ? COL.blockHere : COL.block;
      b.parts.forEach(function (p) {
        var h = p.height || b.height;
        var shape = new T.Shape(p.poly.map(function (q) { return new T.Vector2(X(q[0]), Z(q[1])); }));
        if (p.hole) shape.holes.push(new T.Path(p.hole.map(function (q) { return new T.Vector2(X(q[0]), Z(q[1])); })));
        var geo = new T.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false });
        geo.rotateX(Math.PI / 2); geo.translate(0, h, 0);
        var m = new T.Mesh(geo, new T.MeshLambertMaterial({ color: color, side: T.DoubleSide }));
        m.userData = { pick: { kind: "block", id: b.id }, color: color };
        g.add(m); self.picks.push(m);
        g.add(new T.LineSegments(new T.EdgesGeometry(geo, 25), new T.LineBasicMaterial({ color: COL.edge, transparent: true, opacity: 0.55 })));
      });
      function put(text, L, h) {
        var long = text.length * L.size * 0.62 + 20;
        var l = floorLabel(text, L.rot ? L.size * 1.4 : Math.min(long, 380), L.rot ? long : L.size * (text.length > 16 ? 2.6 : 1.4), { maxSize: L.size, color: "#1c2733", rot: !!L.rot });
        l.position.set(X(L.x), h + 0.6, Z(L.y)); g.add(l);
      }
      if (b.label) put(b.short, b.label, b.flat ? b.height : b.marker ? 0 : b.height);
      if (b.label2) put(b.label2.text, b.label2, b.height);
    });

    this._fitHome(C.W, C.H, 0, 0);
  };

  /* ----- selection highlight ----- */
  Map3D.prototype.highlight = function (pickId, asDest) {
    this.picks.forEach(function (m) {
      var on = m.userData.pick && m.userData.pick.id === pickId;
      m.material.color.setHex(on ? (asDest ? COL.dest : COL.select) : m.userData.color);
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
  Map3D.prototype._place = function (c) {
    var cp = Math.cos(c.pitch), sp = Math.sin(c.pitch);
    this.camera.position.set(c.tx + c.dist * Math.sin(c.az) * cp, c.dist * sp, c.tz + c.dist * Math.cos(c.az) * cp);
    this.camera.up.set(0, 1, 0);
    if (c.pitch > 1.5) this.camera.up.set(-Math.sin(c.az), 0, -Math.cos(c.az));
    this.camera.lookAt(c.tx, 0, c.tz);
    this.camera.updateMatrixWorld();
  };

  Map3D.prototype._fitDist = function (w, h, az, pitch) {
    var cam = this.camera, self = this, lo = 50, hi = 12000, v = new T.Vector3();
    var corners = [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]];
    function fits(d) {
      self._place({ tx: 0, tz: 0, dist: d, az: az, pitch: pitch });
      cam.updateMatrixWorld(); cam.matrixWorldInverse.copy(cam.matrixWorld).invert();
      return corners.every(function (c) {
        return [0, WALL_H].every(function (y) { v.set(c[0], y, c[1]).project(cam); return Math.abs(v.x) < 0.96 && Math.abs(v.y) < 0.9; });
      });
    }
    for (var i = 0; i < 22; i++) { var mid = (lo + hi) / 2; if (fits(mid)) hi = mid; else lo = mid; }
    this._place(this.cam);
    return hi;
  };

  Map3D.prototype._fitHome = function (w, h, tx, tz) {
    this.resize();
    var pitch = this.flat ? 1.5 : 0.86, az = this.flat ? 0 : -0.22;
    this.home = { tx: tx, tz: tz, az: az, pitch: pitch, dist: this._fitDist(w, h, az, pitch) };
    this.span = { w: w, h: h };
    this.goal = Object.assign({}, this.home); this.cam = Object.assign({}, this.home);
    this._emitZoom();
  };

  Map3D.prototype.resetView = function () {
    this.home.pitch = this.flat ? 1.5 : 0.86; this.home.az = this.flat ? 0 : -0.22;
    this.home.dist = this._fitDist(this.span.w, this.span.h, this.home.az, this.home.pitch);
    this.goal = Object.assign({}, this.home); this._emitZoom();
  };
  Map3D.prototype.setFlat = function (flat) { this.flat = flat; this.resetView(); };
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

  window.PunchMap3D = Map3D;
})();
