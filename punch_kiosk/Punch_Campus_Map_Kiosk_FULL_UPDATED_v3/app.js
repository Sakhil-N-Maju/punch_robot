/* Punch Campus Map — kiosk UI
 * Wires the page (tabs, search, destination list, directions) to the 3D map (map3d.js)
 * and the route finder (nav.js). Map content lives in map-data.js.
 */
(function () {
  "use strict";
  var DATA = window.PUNCH_MAP, NAV = window.PunchNav, esc = NAV.esc;
  var $ = function (s) { return document.querySelector(s); };

  DATA.floors.forEach(NAV.prepareFloor);
  var robotFloor = NAV.floorById(DATA.robot.floor), robotBuilding = NAV.buildingById(robotFloor.building);

  var map = new window.PunchMap3D($("#mapViewport"));
  var state = { view: null, dest: null, legs: null, leg: 0, flat: false };

  /* ---------- helpers ---------- */
  function isFloor(v) { return v !== "campus"; }
  function destId(d) { return d ? (d.kind === "room" ? d.room.id : d.block.id) : null; }
  function destName(d) { return d.kind === "room" ? d.room.name : d.block.name; }
  function destMeta(d) {
    if (d.kind === "block") return (d.block.aka && d.block.aka !== d.block.name ? d.block.aka + " · " : "") + "Campus";
    var f = NAV.floorById(d.room.floor), b = NAV.buildingById(f.building);
    return (d.room.hint ? d.room.hint + " · " : "") + b.name + " · " + f.levelName;
  }
  function destView(d) { return d.kind === "room" ? d.room.floor : "campus"; }
  function natural(a, b) { return a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }); }

  /* ---------- tabs ---------- */
  function renderTabs() {
    var cur = isFloor(state.view) ? NAV.floorById(state.view) : null;
    var tabs = [{ id: "campus", label: "Campus", sub: "All blocks" }].concat(DATA.buildings.map(function (b) {
      return { id: b.id, label: b.tab || b.aka, sub: b.tabSub || b.name };
    }));
    $("#viewTabs").innerHTML = tabs.map(function (t) {
      var on = (t.id === "campus" && !cur) || (cur && cur.building === t.id);
      return '<button class="floor-tab view-tab' + (on ? " active" : "") + '" data-tab="' + t.id + '"><b>' + esc(t.label) + "</b><small>" + esc(t.sub) + "</small></button>";
    }).join("");
    $("#viewTabs").querySelectorAll("button").forEach(function (b) {
      b.onclick = function () {
        var id = b.dataset.tab;
        if (id === "campus") return showView("campus");
        var bld = NAV.buildingById(id);
        // open the floor that has the selected destination, else the first floor with a real map
        var want = state.dest && state.dest.kind === "room" && bld.floors.indexOf(state.dest.room.floor) >= 0 ? state.dest.room.floor
          : bld.floors.filter(function (fid) { return NAV.floorById(fid).mapped !== false; })[0];
        showView(want);
      };
    });
    var ft = $("#floorTabs");
    if (!cur) { ft.innerHTML = '<span class="level-hint">Tap a block on the map to get walking directions to it.</span>'; return; }
    ft.innerHTML = NAV.buildingById(cur.building).floors.map(function (fid) {
      var f = NAV.floorById(fid);
      return '<button class="floor-tab' + (fid === cur.id ? " active" : "") + '" data-floor="' + fid + '">' + esc(f.levelName) +
        (fid === DATA.robot.floor ? ' <span class="here-dot"></span>' : "") + "</button>";
    }).join("");
    ft.querySelectorAll("button").forEach(function (b) { b.onclick = function () { showView(b.dataset.floor); }; });
  }

  /* ---------- views ---------- */
  function showView(v, keepRoute) {
    if (!keepRoute && state.legs) { state.legs = null; renderDirections(); }
    state.view = v;
    if (map.ok) {
      if (v === "campus") map.showCampus(DATA.campus, robotBuilding.id);
      else map.showFloor(NAV.floorById(v));
    }
    var notice = $("#mapNotice");
    if (v === "campus") {
      $("#mapTitle").textContent = "ASIET Campus";
      $("#mapSubtitle").textContent = "Outdoor map · all blocks";
      notice.hidden = true;
    } else {
      var f = NAV.floorById(v), b = NAV.buildingById(f.building);
      $("#mapTitle").textContent = b.name;
      $("#mapSubtitle").textContent = b.aka + " · " + f.levelName;
      notice.hidden = f.mapped !== false;
      if (f.mapped === false) notice.textContent = "The room map for this floor has not been added yet — corridors, stairs and the entrance are shown.";
    }
    renderTabs(); renderLegend(); renderPlaces(); paint();
  }

  /* markers + highlight for the current view when no route leg is showing */
  function paint() {
    if (!map.ok) return;
    var d = state.dest;
    if (state.legs && state.legs.length && state.legs[state.leg].view === state.view) {
      var leg = state.legs[state.leg], last = state.leg === state.legs.length - 1;
      map.setRoute(leg.pts, { startKind: state.leg === 0 ? "robot" : "dot", endKind: last ? "dest" : "dot", startTag: leg.startTag, endTag: leg.endTag });
    } else if (state.view === robotFloor.id) {
      map.setRoute([{ x: DATA.robot.x, y: DATA.robot.y }], { startKind: "robot", startTag: "You are here" });
    } else if (state.view === "campus") {
      var n = DATA.campus.nodes[robotFloor.entrances[0].campusNode];
      map.setRoute([{ x: n[0], y: n[1] }], { startKind: "robot", startTag: "You are here" });
    } else map.clearRoute();
    var hl = null;
    if (d) {
      if (state.view === "campus") hl = d.kind === "block" ? d.block.id : NAV.floorById(d.room.floor).building;
      else if (d.kind === "room" && d.room.floor === state.view) hl = d.room.id;
    }
    map.highlight(hl, true);
  }

  var TYPE_COLORS = window.PunchMap3D.TYPE_COLORS, BLOCK_COLORS = window.PunchMap3D.BLOCK_COLORS;
  function hex(n) { return "#" + ("000000" + n.toString(16)).slice(-6); }
  function renderLegend() {
    var items;
    if (state.view === "campus") {
      items = DATA.campus.blocks.filter(function (b) { return BLOCK_COLORS[b.id] && DATA.buildings.some(function (x) { return x.id === b.id; }) && b.id !== robotBuilding.id; })
        .map(function (b) { return [hex(BLOCK_COLORS[b.id][0]), b.name === "MBA Block" || b.name === "Civil Block" ? b.name : (b.aka || b.name)]; });
      items = [["#7fdccf", "You are here (" + robotBuilding.aka + ")"]].concat(items, [["#ff6b81", "Destination"]]);
    } else {
      items = [["lab", "Lab"], ["lecture", "Lecture hall"], ["office", "Faculty / staff"], ["admin", "Office"], ["hall", "Hall"], ["toilet", "Toilet"], ["service", "Service"]]
        .map(function (i) { return [hex(TYPE_COLORS[i[0]]), i[1]]; }).concat([["#ff6b81", "Destination"]]);
      var pois = (NAV.floorById(state.view).pois || []).map(function (p) { return p.name; });
      if (pois.indexOf("Water") >= 0) items.push(["#0ea5e9", "Drinking water"]);
      if (pois.indexOf("Fire Duct") >= 0) items.push(["#dc2626", "Fire duct"]);
    }
    $("#mapLegend").innerHTML = items.map(function (i) { return '<span><i class="sw" style="background:' + i[0] + '"></i>' + esc(i[1]) + "</span>"; }).join("") +
      '<span><i class="sw route"></i>Route</span>';
  }

  var TYPE_LABELS = {
    lab: "Lab", lecture: "Lecture Hall", office: "Faculty / Staff",
    admin: "Admin Office", hall: "Hall", toilet: "Washroom", service: "Service", room: "Room"
  };
  var SYNONYMS = [
    ["toilet", "washroom restroom"],
    ["canteen", "food cafeteria"],
    ["cafeteria", "canteen food"],
    ["administrative", "admissions office"],
    ["i.t. centre", "it center computer"]
  ];
  function roomSynonyms(text) {
    var lower = text.toLowerCase(), extra = [];
    SYNONYMS.forEach(function (pair) { if (lower.indexOf(pair[0]) >= 0) extra.push(pair[1]); });
    return extra.join(" ");
  }
  function isNamedPlace(name) {
    return !/^[A-Z]{1,3}-\d+[A-Z]?$/i.test(name.trim()) && name.trim().toUpperCase() !== "VL";
  }

  /* ---------- destination list ---------- */
  function placesFor(v) {
    if (v === "campus") return DATA.campus.blocks.filter(function (b) { return b.id !== robotBuilding.id; })
      .map(function (b) { return { kind: "block", block: b }; });
    return NAV.floorById(v).rooms.filter(function (r) { return r.selectable; })
      .sort(function (a, b) {
        var an = isNamedPlace(a.name) ? 0 : 1, bn = isNamedPlace(b.name) ? 0 : 1;
        return (an - bn) || natural(a.name, b.name) || natural(a.hint, b.hint);
      })
      .map(function (r) { return { kind: "room", room: r }; });
  }
  function renderPlaces() {
    var list = $("#placeList"), items = placesFor(state.view), sel = destId(state.dest);
    $("#placeTitle").textContent = state.view === "campus" ? "BLOCKS ON CAMPUS" : "PLACES ON THIS FLOOR";
    if (!items.length) { list.innerHTML = '<div class="place-empty">No rooms mapped on this floor yet. Choose another floor or block above.</div>'; return; }
    list.innerHTML = items.map(function (d, i) {
      var hint = d.kind === "room"
        ? (d.room.hint || (!isNamedPlace(d.room.name) ? (TYPE_LABELS[d.room.type] || "") : ""))
        : (d.block.aka && d.block.aka !== d.block.name ? d.block.aka : "");
      var dot = d.kind === "room" ? TYPE_COLORS[d.room.type] || TYPE_COLORS.room : (BLOCK_COLORS[d.block.id] || [0x9ccb7f])[0];
      return '<button type="button" class="place-item' + (destId(d) === sel ? " active" : "") + '" data-i="' + i + '"><i class="place-dot" style="background:' + hex(dot) + '"></i><span class="place-name">' +
        esc(destName(d)) + (hint ? "<small>" + esc(hint) + "</small>" : "") + '</span><span class="place-arrow">›</span></button>';
    }).join("");
    list.querySelectorAll(".place-item").forEach(function (btn) {
      btn.onclick = function () { select(items[+btn.dataset.i], true); };
    });
  }

  /* ---------- selecting + directions ---------- */
  function select(d, focus) {
    state.dest = d; state.legs = null; state.leg = 0;
    $("#destinationName").textContent = destName(d);
    $("#destinationMeta").textContent = destMeta(d);
    $("#directionBtn").disabled = false;
    if (destView(d) !== state.view) showView(destView(d)); else { renderPlaces(); paint(); }
    renderDirections();
    if (focus && map.ok && d.kind === "room") map.focus(d.room.x + d.room.w / 2, d.room.y + d.room.h / 2, 0.7);
  }
  function clearSelection() {
    state.dest = null; state.legs = null; state.leg = 0;
    $("#destinationName").textContent = "Select a place";
    $("#destinationMeta").textContent = "Tap a room on the map or choose one below.";
    $("#directionBtn").disabled = true;
    if (state.view) { renderPlaces(); paint(); }
    renderDirections();
  }

  /* route to a place named by the host page (the chat's "Show me the way") */
  function goTo(t) {
    var d = null;
    if (t.block) {
      var blk = NAV.blockById(t.block);
      if (blk) d = { kind: "block", block: blk };
    } else {
      var f = NAV.floorById(t.floor);
      var r = f && f.rooms.filter(function (x) { return x.name === t.room; })[0];
      if (r) d = { kind: "room", room: r };
    }
    if (!d) return;
    select(d, true);
    showDirection();
  }

  function showDirection() {
    if (!state.dest) return;
    var legs = NAV.journey(state.dest);
    if (legs === null) { state.legs = null; $("#directions").innerHTML = '<div class="empty"><strong>No route found</strong><p>This place is not connected to a corridor on the map yet.</p></div>'; return; }
    state.legs = legs; state.leg = 0;
    if (!legs.length) { renderDirections(); return; }
    goLeg(0);
    $("#page").scrollTo({ top: Math.max(0, $("#mapCard").offsetTop - (isEmbed ? 20 : 150)), behavior: "smooth" });
  }
  function goLeg(i) {
    state.leg = Math.max(0, Math.min(state.legs.length - 1, i));
    var leg = state.legs[state.leg];
    if (leg.view !== state.view) showView(leg.view, true); else paint();
    renderDirections();
  }

  function renderDirections() {
    var box = $("#directions"), bar = $("#legBar"), selBar = $("#selBar"), legs = state.legs;
    if (!legs) {
      bar.hidden = true;
      if (state.dest) {
        $("#selTitle").textContent = destName(state.dest);
        selBar.hidden = false;
      } else {
        selBar.hidden = true;
      }
      box.innerHTML = '<div class="empty"><div class="empty-icon">⌁</div><strong>Directions appear here</strong>' +
        "<p>Choose a place and tap <b>Show Direction</b>. Punch shows the way from where it is standing, one part of the walk at a time.</p></div>";
      return;
    }
    selBar.hidden = true;
    if (!legs.length) {
      bar.hidden = true;
      box.innerHTML = '<div class="empty"><div class="empty-icon">◎</div><strong>You are already here</strong><p>Punch is standing inside this block. Pick a room on one of its floors for directions.</p></div>';
      return;
    }
    bar.hidden = false;
    $("#legCount").textContent = "PART " + (state.leg + 1) + " OF " + legs.length;
    $("#legTitle").textContent = legs[state.leg].title;
    $("#legPrev").disabled = state.leg === 0;
    var nx = $("#legNext");
    nx.disabled = state.leg === legs.length - 1;
    nx.textContent = nx.disabled ? "Arrived ✓" : "Next ›";
    nx.classList.toggle("arrived", nx.disabled);
    var n = 0;
    box.innerHTML = legs.map(function (leg, li) {
      return '<div class="leg' + (li === state.leg ? " active" : "") + '" data-leg="' + li + '"><button type="button" class="leg-head"><span class="leg-no">' + (li + 1) +
        '</span><span class="leg-name">' + esc(leg.title) + '</span><span class="leg-view">' + (li === state.leg ? "On the map" : "Show on map ›") + "</span></button>" +
        '<div class="leg-steps">' + leg.steps.map(function (s) { n++; return '<div class="step"><div class="step-text">' + s + "</div></div>"; }).join("") + "</div></div>";
    }).join("");
    box.querySelectorAll(".leg-head").forEach(function (h) { h.onclick = function () { goLeg(+h.parentNode.dataset.leg); }; });
  }

  /* ---------- search ---------- */
  var index = [];
  DATA.floors.forEach(function (f) {
    var b = NAV.buildingById(f.building);
    f.rooms.forEach(function (r) {
      if (r.selectable) {
        var baseText = r.name + " " + r.hint + " " + b.name + " " + b.aka + " " + f.levelName + " " + (TYPE_LABELS[r.type] || "");
        index.push({ d: { kind: "room", room: r }, text: (baseText + " " + roomSynonyms(baseText)).toLowerCase() });
      }
    });
  });
  DATA.campus.blocks.forEach(function (b) {
    if (b.id !== robotBuilding.id) {
      var baseText = b.name + " " + (b.aka || "") + " " + b.short + " block campus";
      index.push({ d: { kind: "block", block: b }, text: (baseText + " " + roomSynonyms(baseText)).toLowerCase() });
    }
  });
  function syncClearBtn() { $("#clearSearch").hidden = !$("#search").value; }
  function search() {
    syncClearBtn();
    var q = $("#search").value.trim().toLowerCase(), box = $("#searchResults");
    if (!q) { box.style.display = "none"; return; }
    var words = q.split(/\s+/);
    var res = index.filter(function (x) { return words.every(function (w) { return x.text.indexOf(w) >= 0; }); })
      .sort(function (a, b) {
        var an = destName(a.d).toLowerCase(), bn = destName(b.d).toLowerCase();
        return (an.indexOf(q) === 0 ? 0 : 1) - (bn.indexOf(q) === 0 ? 0 : 1) || natural(an, bn);
      }).slice(0, 8);
    box.innerHTML = res.length ? res.map(function (x, i) {
      return '<div class="result" data-i="' + i + '"><strong>' + esc(destName(x.d)) + "</strong><small>" + esc(destMeta(x.d)) + "</small></div>";
    }).join("") : '<div class="result"><strong>No matching place</strong><small>Try a room number, lab, hall or block name.</small></div>';
    box.style.display = "block";
    box.querySelectorAll(".result[data-i]").forEach(function (el) {
      el.onclick = function () {
        box.style.display = "none";
        $("#search").value = "";
        syncClearBtn();
        $("#search").blur();
        postToHost({ type: "campus-map:search-blur", value: "" });
        select(res[+el.dataset.i].d, true);
      };
    });
  }

  var isEmbed = typeof window.location !== "undefined" && window.location.search.indexOf("embed=1") >= 0;
  var postToHost = function (payload) {
    if (!isEmbed || !window.parent || window.parent === window) return;
    try { window.parent.postMessage(payload, window.location.origin); } catch (_) {}
  };

  /* ---------- wiring ---------- */
  $("#startChip").innerHTML = '<span class="here-dot"></span><span><b>Punch</b> · ' + esc(robotBuilding.aka) + ", " + esc(robotFloor.levelName) + "</span>";
  $("#directionBtn").onclick = showDirection;
  $("#search").addEventListener("input", search);
  $("#search").addEventListener("focus", function () {
    postToHost({ type: "campus-map:search-focus", value: $("#search").value });
  });
  $("#clearSearch").onclick = function () {
    $("#search").value = "";
    $("#searchResults").style.display = "none";
    syncClearBtn();
    if (isEmbed) {
      $("#search").focus();
      postToHost({ type: "campus-map:search-focus", value: "" });
    }
  };
  $("#selGo").onclick = showDirection;
  $("#selClear").onclick = clearSelection;
  $("#legPrev").onclick = function () { goLeg(state.leg - 1); };
  $("#legNext").onclick = function () { goLeg(state.leg + 1); };
  $("#homeBtn").onclick = function () { clearSelection(); showView("campus"); $("#page").scrollTo({ top: 0 }); };

  if (isEmbed) {
    document.addEventListener("pointerdown", function () {
      postToHost({ type: "punch:activity" });
    }, { passive: true });
    window.addEventListener("message", function (e) {
      if (e.origin !== window.location.origin || !e.data) return;
      if (e.data.type === "campus-map:set-search") {
        $("#search").value = e.data.value || "";
        search();
      } else if (e.data.type === "campus-map:go-to") {
        goTo(e.data);
      } else if (e.data.type === "campus-map:close-search") {
        $("#search").blur();
        $("#searchResults").style.display = "none";
      }
    });
  }

  if (map.ok) {
    map.onZoom = function (pct) { $("#zoomValue").textContent = pct + "%"; };
    map.onPick = function (p) {
      if (!p) return;
      if (p.kind === "room") {
        var f = NAV.floorById(state.view), r = f.rooms.filter(function (x) { return x.id === p.id; })[0];
        if (r) select({ kind: "room", room: r });
      } else if (p.kind === "block") {
        if (p.id === robotBuilding.id) { state.dest = { kind: "block", block: NAV.blockById(p.id) }; state.legs = []; paint(); renderDirections(); state.dest = null; return; }
        select({ kind: "block", block: NAV.blockById(p.id) });
      }
    };
    $("#zoomIn").onclick = function () { map.zoomBy(0.8); };
    $("#zoomOut").onclick = function () { map.zoomBy(1.25); };
    $("#rotL").onclick = function () { map.rotateBy(-0.35); };
    $("#rotR").onclick = function () { map.rotateBy(0.35); };
    $("#resetBtn").onclick = function () { map.resetView(); if (state.legs && state.legs.length) paint(); };
    $("#flatBtn").onclick = function () { setFlat(!state.flat); };
  } else {
    var n = $("#mapNotice"); n.hidden = false; n.classList.add("fatal");
    n.textContent = "This screen could not start 3D graphics (WebGL), so the map cannot be drawn. Directions below still work.";
  }

  /* flat top view ("2D") or the tilted model ("3D"); the button names the other one */
  function setFlat(flat) {
    state.flat = flat; map.setFlat(flat);
    $("#flatBtn").textContent = flat ? "3D" : "2D";
    $("#flatBtn").setAttribute("aria-pressed", flat ? "true" : "false");
    $("#rotL").disabled = $("#rotR").disabled = flat;
  }

  /* fixed 1080×1920 design scaled to the physical touchscreen (skipped when embedded) */
  (function fitFrame() {
    var frame = document.getElementById("punch-frame");
    function fit() {
      if (!isEmbed) {
        frame.style.transform = "scale(" + Math.min(window.innerWidth / 1080, window.innerHeight / 1920) + ")";
      }
      if (map.ok) map.resize();
    }
    fit(); window.addEventListener("resize", fit);
  })();

  clearSelection();
  showView("campus");
  if (map.ok) setFlat(true);   // the map opens in 2D
  // Names are painted on textures, so repaint once the kiosk fonts have arrived (they are injected after load).
  if (document.fonts && document.fonts.addEventListener) {
    var repaint = null;
    document.fonts.addEventListener("loadingdone", function () {
      clearTimeout(repaint);
      repaint = setTimeout(function () { showView(state.view, true); }, 150);
    });
  }
  if (!map.ok) { var nn = $("#mapNotice"); nn.hidden = false; }
  window.__punchMap = { map: map, state: state, select: select, showView: showView, showDirection: showDirection, goLeg: goLeg };
})();
