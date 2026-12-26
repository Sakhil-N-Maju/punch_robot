/* Punch Campus Map — geometry + routing (no rendering in this file)
 *
 *  - turns the compact arrays in map-data.js into room / stair objects with doors
 *  - finds walking routes: a grid search over each floor's walk rectangles, and a
 *    shortest-path search over the campus walkway graph
 *  - writes the turn-by-turn text
 */
(function () {
  "use strict";
  var DATA = window.PUNCH_MAP;
  var CELL = 5;          // routing grid resolution, in plan units
  var EPS = 1.6;

  /* ---------- floor preparation ---------- */

  function doorFor(r, walk) {
    // Longest stretch of wall that this rectangle shares with a walk rectangle.
    var best = null;
    function consider(side, a0, a1, fixed) {
      var len = a1 - a0;
      if (len > 6 && (!best || len > best.len + 0.01)) best = { side: side, len: len, mid: (a0 + a1) / 2, fixed: fixed };
    }
    walk.forEach(function (w) {
      var wx = w[0], wy = w[1], wx2 = w[0] + w[2], wy2 = w[1] + w[3];
      var ox0 = Math.max(r.x, wx), ox1 = Math.min(r.x + r.w, wx2);
      var oy0 = Math.max(r.y, wy), oy1 = Math.min(r.y + r.h, wy2);
      if (Math.abs(wy2 - r.y) < EPS) consider("n", ox0, ox1, r.y);
      if (Math.abs(wy - (r.y + r.h)) < EPS) consider("s", ox0, ox1, r.y + r.h);
      if (Math.abs(wx2 - r.x) < EPS) consider("w", oy0, oy1, r.x);
      if (Math.abs(wx - (r.x + r.w)) < EPS) consider("e", oy0, oy1, r.x + r.w);
    });
    if (!best) return null;
    var n = { n: [0, -1], s: [0, 1], w: [-1, 0], e: [1, 0] }[best.side];
    var horizontal = best.side === "n" || best.side === "s";
    var dx = horizontal ? best.mid : best.fixed, dy = horizontal ? best.fixed : best.mid;
    return {
      side: best.side, x: dx, y: dy, nx: n[0], ny: n[1],
      width: Math.min(16, best.len - 4),
      ax: dx + n[0] * 8, ay: dy + n[1] * 8          // approach point, out in the corridor
    };
  }

  function prepareFloor(f) {
    if (f._ready) return f;
    f.rooms = f.rooms.map(function (a, i) {
      var parts = String(a[0]).split("~");
      var r = { id: f.id + ":" + i, floor: f.id, name: parts[0], hint: parts[1] || "", x: a[1], y: a[2], w: a[3], h: a[4], type: a[5] || "room" };
      r.selectable = !!r.name;
      r.extra = (a[6] || []).map(function (e) { return { x: e[0], y: e[1], w: e[2], h: e[3] }; });
      r.door = doorFor(r, f.walk);
      return r;
    });
    f.stairs = f.stairs.map(function (s) {
      var c = { id: s.id, name: s.name, x: s.x, y: s.y, w: s.w, h: s.h };
      c.door = doorFor(c, f.walk);
      return c;
    });
    var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    function grow(x, y, w, h) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + w); y1 = Math.max(y1, y + h); }
    f.walk.forEach(function (w) { grow(w[0], w[1], w[2], w[3]); });
    f.rooms.concat(f.stairs).forEach(function (r) { grow(r.x, r.y, r.w, r.h); });
    f.rooms.forEach(function (r) { r.extra.forEach(function (e) { grow(e.x, e.y, e.w, e.h); }); });
    (f.open || []).forEach(function (o) { grow(o[0], o[1], o[2], o[3]); });
    if (f.porch) grow(f.porch.cx - f.porch.rx, f.porch.y, f.porch.rx * 2, f.porch.ry);
    (f.unmapped || []).forEach(function (w) { grow(w[0], w[1], w[2], w[3]); });
    f.bounds = { x0: x0, y0: y0, x1: x1, y1: y1, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, w: x1 - x0, h: y1 - y0 };
    buildGrid(f);
    // Rooms with no corridor wall that are reached through another room (floor.via).
    f.rooms.forEach(function (r) {
      var through = f.via && f.via[r.name];
      if (!through) return;
      var host = f.rooms.filter(function (x) { return x.name === through; })[0];
      if (host && host.door) { r.door = host.door; r.through = host.name; }
    });
    f.rooms.forEach(function (r) {
      if (!r.door) {            // no shared wall with a corridor: aim for the closest walkable spot
        var p = nearestWalk(f, r.x + r.w / 2, r.y + r.h / 2);
        r.door = { side: null, x: p.x, y: p.y, nx: 0, ny: 0, ax: p.x, ay: p.y, width: 0 };
      }
    });
    f._ready = true;
    return f;
  }

  function buildGrid(f) {
    var b = f.bounds, gw = Math.ceil(b.w / CELL) + 2, gh = Math.ceil(b.h / CELL) + 2;
    var ok = new Uint8Array(gw * gh), clear = new Uint8Array(gw * gh);
    var ox = b.x0 - CELL, oy = b.y0 - CELL;
    for (var j = 0; j < gh; j++) for (var i = 0; i < gw; i++) {
      var px = ox + (i + 0.5) * CELL, py = oy + (j + 0.5) * CELL;
      for (var k = 0; k < f.walk.length; k++) {
        var w = f.walk[k];
        if (px > w[0] && px < w[0] + w[2] && py > w[1] && py < w[1] + w[3]) { ok[j * gw + i] = 1; break; }
      }
    }
    // clearance: how many cells to the nearest wall (capped), so routes keep to the middle of corridors
    var q = [], n;
    for (n = 0; n < ok.length; n++) if (!ok[n]) { clear[n] = 0; q.push(n); } else clear[n] = 255;
    for (var h = 0; h < q.length; h++) {
      var c = q[h], cx = c % gw, cy = (c / gw) | 0, d = clear[c] + 1;
      if (d > 5) continue;
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (v) {
        var x = cx + v[0], y = cy + v[1];
        if (x < 0 || y < 0 || x >= gw || y >= gh) return;
        var m = y * gw + x;
        if (clear[m] > d) { clear[m] = d; q.push(m); }
      });
    }
    f.grid = { gw: gw, gh: gh, ox: ox, oy: oy, ok: ok, clear: clear };
  }

  function cellOf(f, x, y) {
    var g = f.grid;
    return { i: Math.floor((x - g.ox) / CELL), j: Math.floor((y - g.oy) / CELL) };
  }
  function centre(f, i, j) { var g = f.grid; return { x: g.ox + (i + 0.5) * CELL, y: g.oy + (j + 0.5) * CELL }; }

  function nearestWalk(f, x, y) {
    var g = f.grid, c = cellOf(f, x, y), best = null, bd = 1e9;
    for (var j = 0; j < g.gh; j++) for (var i = 0; i < g.gw; i++) {
      if (!g.ok[j * g.gw + i]) continue;
      var d = (i - c.i) * (i - c.i) + (j - c.j) * (j - c.j);
      if (d < bd) { bd = d; best = { i: i, j: j }; }
    }
    var p = centre(f, best.i, best.j); p.i = best.i; p.j = best.j;
    return p;
  }

  /* ---------- indoor route: A* over (cell, heading) ---------- */

  var DIRS = [[1, 0], [0, 1], [-1, 0], [0, -1]];
  var TURN_COST = 7;

  function Heap() { this.a = []; }
  Heap.prototype.push = function (k, v) {
    var a = this.a; a.push([k, v]); var i = a.length - 1;
    while (i > 0) { var p = (i - 1) >> 1; if (a[p][0] <= a[i][0]) break; var t = a[p]; a[p] = a[i]; a[i] = t; i = p; }
  };
  Heap.prototype.pop = function () {
    var a = this.a, top = a[0], last = a.pop();
    if (a.length) {
      a[0] = last; var i = 0;
      for (;;) {
        var l = 2 * i + 1, r = l + 1, m = i;
        if (l < a.length && a[l][0] < a[m][0]) m = l;
        if (r < a.length && a[r][0] < a[m][0]) m = r;
        if (m === i) break; var t = a[m]; a[m] = a[i]; a[i] = t; i = m;
      }
    }
    return top;
  };

  function routeOnFloor(f, from, to) {
    prepareFloor(f);
    var g = f.grid, s = nearestWalk(f, from.x, from.y), e = nearestWalk(f, to.x, to.y);
    var N = g.gw * g.gh, dist = new Float32Array(N * 4).fill(Infinity), prev = new Int32Array(N * 4).fill(-1);
    var heap = new Heap(), goal = e.j * g.gw + e.i, d;
    for (d = 0; d < 4; d++) { dist[(s.j * g.gw + s.i) * 4 + d] = 0; heap.push(0, (s.j * g.gw + s.i) * 4 + d); }
    var found = -1;
    while (heap.a.length) {
      var top = heap.pop(), st = top[1], cell = st >> 2, dir = st & 3;
      var cost = dist[st];
      if (top[0] - heur(cell) > cost + 1e-3) continue;
      if (cell === goal) { found = st; break; }
      var cx = cell % g.gw, cy = (cell / g.gw) | 0;
      for (d = 0; d < 4; d++) {
        if (((d + 2) & 3) === dir) continue;                       // no U-turns
        var nx = cx + DIRS[d][0], ny = cy + DIRS[d][1];
        if (nx < 0 || ny < 0 || nx >= g.gw || ny >= g.gh) continue;
        var nc = ny * g.gw + nx;
        if (!g.ok[nc]) continue;
        var step = 1 + Math.max(0, 4 - g.clear[nc]) * 0.9 + (d === dir ? 0 : TURN_COST);
        var ns = nc * 4 + d;
        if (cost + step < dist[ns]) { dist[ns] = cost + step; prev[ns] = st; heap.push(cost + step + heur(nc), ns); }
      }
    }
    function heur(c) { return Math.abs((c % g.gw) - e.i) + Math.abs(((c / g.gw) | 0) - e.j); }
    if (found < 0) return null;
    var cells = [];
    for (var t = found; t >= 0; t = prev[t]) cells.push(t >> 2);
    cells.reverse();
    var pts = cells.map(function (c) { return centre(f, c % g.gw, (c / g.gw) | 0); });
    pts = simplify(pts);
    return { pts: pts, len: polyLen(pts) };
  }

  function simplify(pts) {
    var out = [];
    pts.forEach(function (p) {
      var n = out.length;
      if (n && Math.abs(out[n - 1].x - p.x) < 0.01 && Math.abs(out[n - 1].y - p.y) < 0.01) return;
      if (n >= 2) {
        var a = out[n - 2], b = out[n - 1];
        var cross = (b.x - a.x) * (p.y - b.y) - (b.y - a.y) * (p.x - b.x);
        var dot = (b.x - a.x) * (p.x - b.x) + (b.y - a.y) * (p.y - b.y);
        if (Math.abs(cross) < 0.01 && dot > 0) { out[n - 1] = p; return; }
      }
      out.push({ x: p.x, y: p.y });
    });
    return out;
  }
  function polyLen(pts) { var L = 0; for (var i = 1; i < pts.length; i++) L += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); return L; }

  /* Route between two "places" on one floor. A place is {x,y} (free point) or {door:…} (room / stair). */
  function legOnFloor(f, a, b) {
    var from = a.door ? { x: a.door.ax, y: a.door.ay } : a;
    var to = b.door ? { x: b.door.ax, y: b.door.ay } : b;
    var r = routeOnFloor(f, from, to);
    if (!r) return null;
    var pts = r.pts.slice();
    function inside(place, p) {       // a short stub from the corridor through the door
      var d = place.door;
      if (!d || !d.side) return null;
      var horizontal = d.side === "n" || d.side === "s";
      return horizontal ? { x: p.x, y: d.y - d.ny * 14 } : { x: d.x - d.nx * 14, y: p.y };
    }
    var s0 = inside(a, pts[0]), s1 = inside(b, pts[pts.length - 1]);
    if (s0) pts.unshift(s0);
    if (s1) pts.push(s1);
    pts = simplify(pts);
    return { pts: pts, len: polyLen(pts), startStub: !!s0, endStub: !!s1 };
  }

  /* ---------- turn-by-turn text ---------- */

  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[c]; }); }
  function turnOf(a, b, c) {
    var v1x = b.x - a.x, v1y = b.y - a.y, v2x = c.x - b.x, v2y = c.y - b.y;
    var cross = v1x * v2y - v1y * v2x, dot = v1x * v2x + v1y * v2y;   // y points down the screen: cross > 0 is a right turn
    var ang = Math.atan2(Math.abs(cross), dot) * 180 / Math.PI;
    return { side: cross > 0 ? "right" : "left", angle: ang };
  }
  function badge(kind) {
    var g = { straight: "↑", left: "←", right: "→", stairs: "⇅", arrive: "◎", out: "⇱", "in": "⇲" }[kind] || "•";
    return '<span class="dir-badge dir-' + kind + '">' + g + "</span>";
  }
  function landmark(f, p, skip) {
    var best = null, bd = 60;
    f.rooms.forEach(function (r) {
      if (!r.name || r === skip) return;
      var dx = Math.max(r.x - p.x, 0, p.x - (r.x + r.w)), dy = Math.max(r.y - p.y, 0, p.y - (r.y + r.h));
      var d = Math.hypot(dx, dy);
      if (d < bd) { bd = d; best = r.name; }
    });
    f.stairs.forEach(function (s) {
      if (s === skip) return;
      var dx = Math.max(s.x - p.x, 0, p.x - (s.x + s.w)), dy = Math.max(s.y - p.y, 0, p.y - (s.y + s.h));
      var d = Math.hypot(dx, dy);
      if (d < bd - 12) { bd = d + 12; best = "the " + s.name; }
    });
    return best;
  }

  // Merge tiny sideways jogs (grid artefacts) so they do not become "turn" instructions.
  function dejog(src, startStub, endStub) {
    var pts = src.map(function (p) { return { x: p.x, y: p.y }; });
    for (var guard = 0; guard < 20; guard++) {
      var lo = startStub ? 1 : 0, hi = pts.length - 1 - (endStub ? 1 : 0), hit = -1;
      for (var i = lo; i < hi; i++) if (Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].y - pts[i].y) < 14) { hit = i; break; }
      if (hit < 0 || pts.length <= 2) break;
      if (hit === 0) pts.splice(1, 1);
      else if (hit + 1 === pts.length - 1) pts.splice(hit, 1);
      else pts.splice(hit, 2, { x: (pts[hit].x + pts[hit + 1].x) / 2, y: (pts[hit].y + pts[hit + 1].y) / 2 });
    }
    return pts;
  }

  function indoorSteps(f, leg, startText, endName, endObj, endKind) {
    var pts = dejog(leg.pts, leg.startStub, leg.endStub), steps = [], n = pts.length, t, i;
    var iStart = leg.startStub ? 1 : -1, iEnd = leg.endStub ? n - 2 : -1;
    var startTurn = "go straight", startBadge = "straight";
    if (iStart === 1 && n > 2 && iStart !== iEnd) {
      t = turnOf(pts[0], pts[1], pts[2]);
      if (t.angle >= 20) { startTurn = "turn <b>" + t.side + "</b>"; startBadge = t.side; }
    }
    steps.push(badge(startBadge) + startText.replace("{turn}", startTurn));
    for (i = 1; i <= n - 2; i++) {
      if (i === iStart || i === iEnd) continue;
      t = turnOf(pts[i - 1], pts[i], pts[i + 1]);
      if (t.angle < 30) continue;
      var lm = landmark(f, pts[i], endObj);
      steps.push(badge(t.side) + "<b>Turn " + t.side + "</b>" + (lm ? " near " + esc(lm) : "") + " and continue along the corridor.");
    }
    if (endObj && endObj.through) {
      steps.push(badge("arrive") + "<b>" + esc(endName) + "</b> is inside: go in through the <b>" + esc(endObj.through) + "</b>.");
      return steps;
    }
    var endSide = "ahead";
    if (leg.endStub && pts.length >= 3) {
      var te = turnOf(pts[pts.length - 3], pts[pts.length - 2], pts[pts.length - 1]);
      endSide = te.angle < 20 ? "ahead" : te.side;
    }
    var where = endSide === "ahead" ? "straight ahead" : "on your <b>" + endSide + "</b>";
    if (endKind === "stairs") steps.push(badge("stairs") + "The <b>" + esc(endName) + "</b> are " + where + ".");
    else if (endKind === "exit") steps.push(badge("out") + "Walk out through the <b>" + esc(endName) + "</b>.");
    else steps.push(badge("arrive") + "<b>" + esc(endName) + "</b> is " + where + ".");
    return steps;
  }

  /* ---------- campus graph ---------- */

  function campusPath(fromNode, toNode) {
    var C = DATA.campus, adj = {};
    C.edges.forEach(function (e) {
      var a = C.nodes[e[0]], b = C.nodes[e[1]], L = Math.hypot(a[0] - b[0], a[1] - b[1]);
      (adj[e[0]] = adj[e[0]] || []).push([e[1], L]); (adj[e[1]] = adj[e[1]] || []).push([e[0], L]);
    });
    var dist = {}, prev = {}, heap = new Heap(); dist[fromNode] = 0; heap.push(0, fromNode);
    while (heap.a.length) {
      var top = heap.pop(), u = top[1];
      if (top[0] > dist[u]) continue;
      if (u === toNode) break;
      (adj[u] || []).forEach(function (v) {
        var nd = dist[u] + v[1];
        if (dist[v[0]] === undefined || nd < dist[v[0]]) { dist[v[0]] = nd; prev[v[0]] = u; heap.push(nd, v[0]); }
      });
    }
    if (dist[toNode] === undefined) return null;
    var ids = []; for (var n = toNode; n !== undefined; n = prev[n]) ids.push(n); ids.reverse();
    return { ids: ids, pts: ids.map(function (id) { return { x: C.nodes[id][0], y: C.nodes[id][1], ring: !!C.nodes[id][2] }; }) };
  }

  function campusSteps(path, fromName, toName) {
    var pts = path.pts, steps = [], rb = DATA.campus.roundabout;
    steps.push(badge("straight") + "From the <b>" + esc(fromName) + "</b>, follow the walkway.");
    var i = 1;
    while (i < pts.length - 1) {
      if (pts[i].ring) {
        var j = i; while (j + 1 < pts.length && pts[j + 1].ring) j++;
        if (j > i) {
          var a = pts[i], b = pts[i + 1];
          var side = ((b.x - a.x) * (rb.y - a.y) - (b.y - a.y) * (rb.x - a.x)) > 0 ? "right" : "left";
          steps.push(badge(side === "right" ? "left" : "right") + "At the <b>roundabout</b>, go around it keeping the circle on your <b>" + side + "</b>.");
          if (j < pts.length - 1) steps.push(badge("straight") + "Leave the roundabout on the path towards <b>" + esc(toName) + "</b>.");
          i = j + 1; continue;
        }
      }
      var t = turnOf(pts[i - 1], pts[i], pts[i + 1]);
      if (t.angle > 28) steps.push(badge(t.side) + "<b>" + (t.angle > 62 ? "Turn " : "Bear ") + t.side + "</b>" + (pts[i].ring ? " at the roundabout" : "") + " and keep to the walkway.");
      i++;
    }
    steps.push(badge("in") + "You are at the entrance of <b>" + esc(toName) + "</b>.");
    return steps;
  }

  /* ---------- whole journeys ---------- */

  function floorById(id) { return prepareFloor(DATA.floors.filter(function (f) { return f.id === id; })[0]); }
  function buildingById(id) { return DATA.buildings.filter(function (b) { return b.id === id; })[0]; }
  function blockById(id) { return DATA.campus.blocks.filter(function (b) { return b.id === id; })[0]; }
  function levelWord(n) { return ["ground", "first", "second", "third"][n] + " floor"; }

  function viaStairs(fLow, fromPlace, fHigh, toPlace) {
    // pick the staircase that gives the shortest total walk
    var best = null;
    fLow.stairs.forEach(function (s) {
      var up = fHigh.stairs.filter(function (t) { return t.id === s.id; })[0];
      if (!up || !s.door || !up.door) return;
      var l1 = legOnFloor(fLow, fromPlace, s), l2 = legOnFloor(fHigh, up, toPlace);
      if (!l1 || !l2) return;
      var total = l1.len + l2.len;
      if (!best || total < best.total) best = { total: total, s: s, up: up, l1: l1, l2: l2 };
    });
    return best;
  }

  function mkLeg(view, title, pts, steps, startTag, endTag) {
    return { view: view, title: title, pts: pts, steps: steps, startTag: startTag, endTag: endTag };
  }

  /* dest = {kind:"room", room} | {kind:"block", block}.  Always starts at the robot. */
  function journey(dest) {
    var robot = DATA.robot, f0 = floorById(robot.floor), b0 = buildingById(f0.building);
    var here = { x: robot.x, y: robot.y }, legs = [];
    var hereTitle = b0.aka + " · " + f0.levelName;

    function indoorTo(fGround, startPlace, startText, startTag, room) {
      var f = floorById(room.floor), bld = buildingById(f.building);
      if (f.id === fGround.id) {
        var l = legOnFloor(f, startPlace, room);
        if (!l) return false;
        legs.push(mkLeg(f.id, bld.aka + " · " + f.levelName, l.pts,
          indoorSteps(f, l, startText, room.name, room, "room"), startTag, room.name));
        return true;
      }
      var v = viaStairs(fGround, startPlace, f, room);
      if (!v) return false;
      var climb = f.level - fGround.level;
      legs.push(mkLeg(fGround.id, bld.aka + " · " + fGround.levelName, v.l1.pts,
        indoorSteps(fGround, v.l1, startText, v.s.name, v.s, "stairs")
          .concat([badge("stairs") + "Climb <b>" + climb + " floor" + (climb > 1 ? "s" : "") + "</b> to the <b>" + levelWord(f.level) + "</b>."]),
        startTag, "Stairs up to " + levelWord(f.level)));
      legs.push(mkLeg(f.id, bld.aka + " · " + f.levelName, v.l2.pts,
        indoorSteps(f, v.l2, "Step off the stairs on the " + levelWord(f.level) + " and {turn}.", room.name, room, "room"),
        "From the stairs", room.name));
      return true;
    }

    var targetBuilding = dest.kind === "room" ? floorById(dest.room.floor).building : dest.block.id;

    if (dest.kind === "room" && targetBuilding === f0.building) {
      if (!indoorTo(f0, here, "Start from Punch and go straight along the corridor.", "You are here", dest.room)) return null;
      return legs;
    }
    if (dest.kind === "block" && targetBuilding === f0.building) return [];

    // 1. out of this building
    var exit = f0.entrances[0];
    var lOut = legOnFloor(f0, here, { x: exit.x, y: exit.y });
    if (!lOut) return null;
    legs.push(mkLeg(f0.id, hereTitle, lOut.pts,
      indoorSteps(f0, lOut, "Start from Punch and head for the " + exit.name + ".", exit.name, null, "exit"), "You are here", "Exit"));

    // 2. across the campus
    var blk = blockById(targetBuilding), toNode = blk.entrance, arriveFloor = null, arriveEnt = null;
    var bld = buildingById(targetBuilding);
    if (bld) {
      arriveFloor = floorById(bld.floors[0]); arriveEnt = arriveFloor.entrances[0]; toNode = arriveEnt.campusNode;
    }
    var cp = campusPath(exit.campusNode, toNode);
    if (!cp) return null;
    var blkName = blk.name + (blk.aka && blk.aka !== blk.name ? " (" + blk.aka + ")" : "");
    legs.push(mkLeg("campus", "Campus walk", cp.pts, campusSteps(cp, b0.aka + " " + exit.name, blkName), b0.aka, blk.aka || blk.name));

    // 3. inside the other building
    if (dest.kind === "room") {
      var startPlace = { x: arriveEnt.x, y: arriveEnt.y - 12 };
      if (!indoorTo(arriveFloor, startPlace, "Enter through the " + arriveEnt.name + " and go straight.", "Entrance", dest.room)) return null;
    }
    return legs;
  }

  window.PunchNav = {
    prepareFloor: prepareFloor, floorById: floorById, buildingById: buildingById, blockById: blockById,
    journey: journey, esc: esc, CELL: CELL
  };
})();
