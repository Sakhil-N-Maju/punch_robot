/* Punch Campus Map — map data
 *
 * Everything the map draws and routes over lives in this file.
 * Coordinates are plan units traced from the photos in blocks/ (x → right, y → down).
 *
 *   room  : [name, x, y, w, h, type]      type picks the floor colour (see TYPE_COLORS in map3d.js)
 *                                         "Name~hint": the hint only appears in lists, to tell same-named rooms apart
 *   walk  : [x, y, w, h]                  corridor / lobby rectangles people can walk on
 *                                         (add "outside" as a 5th entry to draw it as paving)
 *   stair : {id, x, y, w, h}              the same id on two floors of a building = the same staircase
 *
 * A room may carry a 7th entry, [[x, y, w, h], …], for extra pieces of an L-shaped room.
 * A floor may also have `open` (recessed, not walkable), `fences` (thin walls) and `porch`.
 *
 * Doors are not listed: each room gets a door in the middle of the longest wall it shares
 * with a walk rectangle. Routes are computed over the walk rectangles (see app.js).
 *
 * ASSUMPTIONS that are not on any signboard are marked  "ASSUMED:" — search for it.
 */
(function () {
  "use strict";

  /* ------------------------------------------------------------------ *
   *  SRI BHARATI TIRTHA BLOCK (MAIN BLOCK)                               *
   *  One footprint shared by all three levels, traced from the           *
   *  first-floor signboard and checked against the second-floor one.     *
   * ------------------------------------------------------------------ */
  var MAIN_STAIRS = [
    { id: "NW", name: "north-west stairs", x: 5,    y: 135, w: 55,  h: 50 },
    { id: "N",  name: "north stairs",      x: 650,  y: 70,  w: 60,  h: 70 },
    { id: "SW", name: "south-west stairs", x: 195,  y: 500, w: 60,  h: 75 },
    { id: "S1", name: "front-left stairs", x: 530,  y: 500, w: 75,  h: 75 },
    { id: "S2", name: "front-right stairs",x: 825,  y: 500, w: 75,  h: 75 },
    { id: "NE", name: "north-east stairs", x: 1065, y: 185, w: 45,  h: 60 },
    { id: "SE", name: "south-east stairs", x: 1065, y: 395, w: 45,  h: 60 }
  ];
  var MAIN_COURTYARD = [{ name: "OPEN AREA", x: 285, y: 180, w: 585, h: 275 }];
  // ASSUMED: the lift is only drawn on the second-floor board; a lift shaft has to pass
  // through every level, so it is shown on all three. It is not used for routing yet.
  var MAIN_LIFT = [{ name: "Lift", x: 289, y: 184, w: 34, h: 34 }];

  function mainWalk(southFrom) {
    return [
      [60, 140, 1090, 40],                 // north corridor
      [240, 180, 45, 275],                 // west corridor
      [southFrom, 455, 1110 - southFrom, 45], // south corridor
      [965, 180, 35, 275],                 // corridor between the two inner-east room columns
      [1110, 140, 40, 360],                // east corridor (links the east wing)
      [1035, 40, 40, 100]                  // spur up to the ladies' toilet
    ];
  }

  var mainGround = {
    id: "main-g", building: "main", level: 0, levelName: "Ground Floor",
    W: 1295, H: 610,
    // ASSUMED: no ground-floor signboard photo exists yet. The corridor ring, the staircases
    // and the lobby under F-06 are copied from the first floor so that routes can start here.
    // Replace `unmapped` with real rooms once the ground-floor map is available.
    mapped: false,
    walk: mainWalk(95).concat([
      [605, 500, 220, 75],                 // entrance lobby (under F-06 / Mini Seminar Hall)
      [660, 575, 110, 30]                  // porch
    ]),
    rooms: [],
    unmapped: [
      [60, 70, 590, 70], [710, 70, 325, 70], [1075, 70, 75, 70],
      [60, 180, 180, 275], [95, 500, 100, 75], [255, 500, 275, 75], [900, 500, 210, 75],
      [870, 180, 95, 275], [1000, 180, 65, 275], [1150, 70, 140, 430]
    ],
    stairs: MAIN_STAIRS, voids: MAIN_COURTYARD, pois: MAIN_LIFT,
    areaLabels: [{ text: "ENTRANCE LOBBY", x: 715, y: 552, size: 13 }],
    entrances: [{ id: "front", name: "main entrance", x: 715, y: 603, campusNode: "me" }]
  };

  var mainFirst = {
    id: "main-1", building: "main", level: 1, levelName: "First Floor",
    W: 1295, H: 580,
    walk: mainWalk(40),
    rooms: [
      ["F-31 Toilet (Gents)", 60, 70, 120, 70, "toilet"],
      ["F-30", 180, 70, 160, 70, "room"], ["F-29", 340, 70, 160, 70, "room"], ["F-28", 500, 70, 150, 70, "room"],
      ["F-27 College Store", 710, 70, 70, 70, "service"], ["F-26", 780, 70, 100, 70, "room"],
      ["F-25 Internet Lab", 880, 70, 155, 70, "lab"],
      ["F-24 Toilet (Ladies)", 1000, 0, 110, 40, "toilet"],
      ["F-23 Toilet (Gents)", 1075, 70, 75, 70, "toilet"],
      ["F-22", 1150, 70, 140, 110, "room"], ["F-21", 1150, 180, 140, 80, "room"], ["F-20", 1150, 260, 140, 80, "room"],
      ["F-19", 1150, 340, 140, 80, "room"], ["F-18", 1150, 420, 140, 80, "room"],
      ["F-32 Seminar Hall", 110, 180, 130, 180, "hall"], ["F-33", 110, 360, 130, 40, "room"],
      ["F-02 Administrative Office", 110, 400, 130, 55, "admin"],
      ["F-01A", 40, 400, 70, 55, "admin"],
      ["F-01 Principal's Cabin", 40, 500, 60, 75, "admin"], ["VL", 100, 500, 95, 40, "room"],
      ["F-03", 255, 500, 90, 75, "room"], ["F-04", 345, 500, 90, 75, "room"], ["F-05", 435, 500, 95, 75, "room"],
      ["F-06 I.T. Centre", 605, 500, 220, 75, "lab"],
      ["F-07", 900, 500, 70, 75, "room"], ["F-08", 970, 500, 70, 75, "room"], ["F-09", 1040, 500, 70, 75, "room"],
      ["F-16", 870, 180, 95, 68, "room"], ["F-15", 870, 248, 95, 69, "room"],
      ["F-12", 870, 317, 95, 69, "room"], ["F-11", 870, 386, 95, 69, "room"],
      ["F-17", 1000, 180, 65, 42, "room"], ["F-15A", 1000, 222, 65, 34, "room"], ["F-14", 1000, 256, 65, 38, "room"],
      ["F-13A", 1000, 294, 65, 36, "room"], ["F-13", 1000, 330, 65, 40, "room"], ["F-11A", 1000, 370, 65, 36, "room"],
      ["F-10 Placement Cell", 1000, 406, 65, 49, "admin"]
    ],
    stairs: MAIN_STAIRS, voids: MAIN_COURTYARD, pois: MAIN_LIFT
  };

  var mainSecond = {
    id: "main-2", building: "main", level: 2, levelName: "Second Floor",
    W: 1295, H: 580,
    walk: mainWalk(95),
    rooms: [
      ["Toilet (Gents)", 60, 70, 85, 70, "toilet"],
      ["Microprocessor & Microcontroller Lab", 145, 70, 125, 70, "lab"],
      ["M.Tech Embedded Systems", 270, 70, 125, 70, "lab"],
      ["Circuit Lab", 395, 70, 125, 70, "lab"],
      ["Electronics Workshop", 520, 70, 130, 70, "lab"],
      ["VLSI Design Lab", 710, 70, 45, 70, "lab"],
      ["Simulation Lab ECE", 755, 70, 150, 70, "lab"],
      ["Programming & Simulation Lab ECE", 905, 70, 70, 70, "lab"],
      ["Power System Simulation Lab", 975, 70, 60, 70, "lab"],
      ["Toilet (Ladies)", 1000, 0, 110, 40, "toilet"],
      ["Ladies Common Room", 1075, 70, 75, 70, "service"],
      ["Students Council", 690, 180, 55, 26, "admin"],
      ["Auditorium", 60, 180, 180, 275, "hall"],
      ["S1 PEPS M.Tech ECE", 40, 455, 55, 45, "room"],
      ["Lecture Hall~south-west corner", 40, 500, 85, 60, "lecture"], ["Lecture Hall~south-west, by the stairs", 125, 500, 70, 60, "lecture"],
      ["Lecture Hall~south side, 1st from left", 255, 500, 90, 75, "lecture"], ["Lecture Hall~south side, 2nd from left", 345, 500, 90, 75, "lecture"],
      ["Lecture Hall~south side, 3rd from left", 435, 500, 95, 75, "lecture"],
      ["Mini Seminar Hall", 605, 500, 220, 75, "hall"],
      ["Lecture Hall~south side, 3rd from right", 900, 500, 70, 75, "lecture"], ["Lecture Hall~south side, 2nd from right", 970, 500, 70, 75, "lecture"],
      ["Lecture Hall~south side, far right", 1040, 500, 70, 75, "lecture"],
      ["IOT Lab", 870, 180, 95, 68, "lab"], ["Faculty Room ECE 2", 870, 248, 95, 69, "office"],
      ["Faculty Room ECE 1", 870, 317, 95, 69, "office"], ["Library ECE", 870, 386, 95, 69, "service"],
      // The six small rooms in this column cannot be read on the second-floor photo.
      // They are drawn but left unnamed (and not selectable) until someone reads the board.
      ["", 1000, 180, 65, 46, "service"], ["", 1000, 226, 65, 46, "service"], ["", 1000, 272, 65, 46, "service"],
      ["", 1000, 318, 65, 46, "service"], ["", 1000, 364, 65, 46, "service"], ["", 1000, 410, 65, 45, "service"],
      ["ARISE Lab", 1150, 70, 140, 110, "lab"],
      ["Lecture Hall~east wing, next to ARISE Lab", 1150, 180, 140, 80, "lecture"], ["Lecture Hall~east wing, middle", 1150, 260, 140, 80, "lecture"],
      ["Lecture Hall~east wing, next to Project Lab", 1150, 340, 140, 80, "lecture"],
      ["Project Lab", 1150, 420, 140, 80, "lab"]
    ],
    stairs: MAIN_STAIRS, voids: MAIN_COURTYARD,
    pois: MAIN_LIFT.concat([{ name: "Water", x: 1004, y: 146, w: 24, h: 24 }])
  };

  /* ------------------------------------------------------------------ *
   *  SRI ABHINAVA VIDYATIRTHA BLOCK (MECH & AI BLOCK)                    *
   *  Traced from the three CAD plans and the wall signboards, scaled     *
   *  to one footprint so the three staircases line up.                   *
   * ------------------------------------------------------------------ */
  var ABH_STAIRS = [
    { id: "A1", name: "left stairs",   x: 5,   y: 415, w: 109, h: 63 },
    { id: "A2", name: "middle stairs", x: 255, y: 415, w: 113, h: 63 },
    { id: "A3", name: "right stairs",  x: 650, y: 317, w: 108, h: 63 }
  ];

  var abhGround = {
    id: "abh-g", building: "abh", level: 0, levelName: "Ground Floor",
    ox: -45, oy: 0, W: 815, H: 715,
    walk: [
      [363, 45, 74, 161],    // passage between Fluid Mechanics lab and Thermal lab
      [368, 206, 139, 131],
      [411, 337, 96, 78],
      [411, 317, 184, 159],   // open hall between the workshop and the CNC centre
      [114, 206, 136, 209],  // hall between the two staff rooms
      [3, 376, 592, 39],     // cross corridor in front of the stairs
      [114, 415, 141, 63],   // between the two front staircases
      [42, 478, 160, 101],   // lobby
      [507, 317, 143, 59]    // towards the right stairs
    ],
    rooms: [
      ["Machine Tools Lab", 0, 0, 196, 206, "lab"],
      ["Fluid Mechanics & Hydraulic Lab", 196, 0, 167, 206, "lab"],
      ["Toilet (Gents)~north passage", 363, 0, 74, 45, "toilet"],
      ["Thermal Engineering Lab I", 437, 0, 321, 203, "lab"],
      ["Workshop Superintendent", 507, 203, 251, 65, "admin"],
      ["Machine Tools Lab I", 507, 268, 251, 49, "lab"],
      ["Staff Room~left of the hall", 3, 206, 111, 170, "office"],
      ["Staff Room~right of the hall", 250, 206, 118, 170, "office"],
      ["Toilet (Gents)~by the right staff room", 368, 337, 43, 39, "toilet"],
      ["Toilet (Ladies)~west end", -37, 356, 40, 46, "toilet"],
      ["Faculty Room", 202, 478, 138, 101, "office"],
      ["CNC Machining Center", 595, 380, 163, 114, "lab"],
      ["Indoor Substation", 595, 494, 163, 212, "service"]
    ],
    stairs: ABH_STAIRS, voids: [],
    pois: [
      { name: "Fire Duct", x: 92, y: 188, w: 10, h: 10 }, { name: "Fire Duct", x: 252, y: 188, w: 10, h: 10 },
      { name: "Fire Duct", x: 509, y: 188, w: 10, h: 10 }, { name: "Fire Duct", x: 509, y: 210, w: 10, h: 10 }
    ],
    areaLabels: [{ text: "LOBBY", x: 122, y: 528, size: 16 }],
    // ASSUMED: visitors arriving from the roundabout come in through the lobby.
    entrances: [{ id: "lobby", name: "lobby entrance", x: 122, y: 579, campusNode: "mech" }]
  };

  var abhFirst = {
    id: "abh-1", building: "abh", level: 1, levelName: "First Floor",
    ox: -45, oy: 0, W: 815, H: 590,
    walk: [
      [185, 0, 25, 207],     // corridor between the two labs and the two lecture halls
      [457, 0, 48, 380],     // connecting bridge to the two big lecture halls
      [114, 207, 136, 271],
      [3, 375, 365, 40],
      [250, 207, 207, 48],   // cross corridor to the bridge
      [505, 317, 145, 63],   // in front of the right stairs
      [593, 380, 112, 30]    // drinking water, staff toilet and faculty room door
    ],
    rooms: [
      ["Thermal Engineering Lab II", 0, 0, 185, 100, "lab"],
      ["Machine Tools Lab II", 0, 100, 185, 107, "lab"],
      ["Lecture Hall~next to Thermal Lab II", 210, 0, 157, 102, "lecture"],
      ["Lecture Hall~next to Machine Tools Lab II", 210, 102, 157, 105, "lecture"],
      ["Toilet (Gents)~north, by the bridge", 367, 0, 90, 50, "toilet"],
      ["Lecture Hall~across the bridge, back", 505, 0, 253, 160, "lecture"],
      ["Lecture Hall~across the bridge, front", 505, 160, 253, 157, "lecture"],
      ["Staff Toilet", 705, 380, 53, 30, "toilet"],
      ["AI & DS Faculty Room", 593, 410, 165, 85, "office"],
      ["Faculty Room Mechanical~left", 3, 207, 111, 168, "office"],
      ["Faculty Room Mechanical~centre", 250, 255, 118, 120, "office"],
      ["Toilet (Gents)~centre", 368, 340, 44, 138, "toilet"],
      ["Toilet (Ladies)", -37, 340, 40, 138, "toilet"],
      ["HOD Room Mechanical", 40, 478, 162, 97, "admin"],
      ["AI & DS Department (HOD)", 202, 478, 138, 60, "admin"]
    ],
    stairs: ABH_STAIRS, voids: [],
    // Enclosed areas with no label and no way in on the plan: drawn recessed, never routed over.
    open: [[368, 50, 89, 157], [368, 255, 89, 85], [414, 340, 43, 37], [414, 377, 179, 101]],
    pois: [{ name: "Water", x: 679, y: 383, w: 22, h: 22 }],
    areaLabels: [{ text: "BRIDGE", x: 481, y: 150, size: 11, rot: true }]
  };

  var abhSecond = {
    id: "abh-2", building: "abh", level: 2, levelName: "Second Floor",
    ox: -45, oy: 0, W: 815, H: 590,
    // On the second-floor plan a wall runs the whole way between the west corridor and the
    // lecture-hall bridge, so the two big halls are reached by the right stairs only.
    walk: [
      [185, 0, 25, 207],     // corridor between the labs/halls and the lecture halls
      [368, 46, 76, 161],    // corridor below the north toilet
      [368, 207, 76, 130],
      [412, 337, 32, 38],
      [368, 375, 76, 98],
      [250, 207, 118, 48],
      [114, 207, 136, 271],
      [3, 375, 365, 40],
      [452, 46, 53, 334],    // bridge to the two big lecture halls
      [452, 317, 198, 63]    // in front of the right stairs
    ],
    fences: [[446, 46, 4, 427]],
    rooms: [
      ["Seminar Hall", 0, 0, 185, 69, "hall"],
      ["Computational Research Facility", 0, 69, 185, 69, "lab"],
      ["Conference Room", 0, 138, 185, 69, "hall"],
      ["Lecture Hall~second floor, north-west", 210, 0, 157, 102, "lecture"],
      ["Lecture Hall~second floor, mid-west", 210, 102, 157, 105, "lecture"],
      ["Toilet (Gents)~second floor, north", 367, 0, 138, 46, "toilet"],
      ["Lecture Hall~second floor, across the bridge, back", 505, 0, 253, 160, "lecture"],
      ["Lecture Hall~second floor, across the bridge, front", 505, 160, 253, 157, "lecture"],
      ["Faculty Room~second floor, left", 3, 207, 111, 168, "office"],
      ["Faculty Room~second floor, centre", 250, 255, 118, 120, "office"],
      ["Toilet (Gents)~second floor, centre", 368, 337, 44, 38, "toilet"],
      ["Toilet (Ladies)~second floor", -37, 352, 40, 46, "toilet"],
      ["Library~second floor", 40, 478, 140, 97, "service"],
      ["Faculty Room~second floor, south", 180, 478, 164, 60, "office"]
    ],
    stairs: ABH_STAIRS, voids: [], pois: []
  };

  /* ------------------------------------------------------------------ *
   *  MBA BLOCK                                                           *
   *  Traced from the CAD drawing (all four floors), 1 unit = 3.35 drawing *
   *  units, same origin on every floor so the two staircases line up.    *
   * ------------------------------------------------------------------ */
  var MBA_STAIRS = [
    { id: "BL", name: "left stairs",  x: 0,   y: 472, w: 180, h: 132 },
    { id: "BR", name: "right stairs", x: 623, y: 472, w: 180, h: 132 }
  ];
  // The third-floor drawing shows a shorter flight (nothing goes further up).
  var MBA_STAIRS_TOP = [
    { id: "BL", name: "left stairs",  x: 0,   y: 472, w: 180, h: 66 },
    { id: "BR", name: "right stairs", x: 623, y: 472, w: 180, h: 66 }
  ];
  var MBA_PORCH = { cx: 401, y: 604, rx: 151, ry: 68 };   // curved front of the building
  // Corridor ring shared by the upper floors.
  var MBA_UPPER_WALK = [
    [180, 472, 443, 132],    // stair landing and front lobby
    [233, 290, 338, 182],    // central hall
    [0, 230, 803, 60],       // cross corridor
    [0, 120, 60, 110],       // to the gents toilet
    [743, 120, 60, 110]      // to the ladies toilet
  ];

  var mbaGround = {
    id: "mba-g", building: "mba", level: 0, levelName: "Ground Floor",
    ox: -90, oy: 0, W: 983, H: 672,
    walk: [
      [180, 472, 443, 138],    // front lobby
      [294, 285, 107, 187],    // passage up to the lecture hall
      [-90, 144, 90, 466, "outside"],     // left veranda
      [803, 144, 90, 466, "outside"],     // right veranda
      [-90, 610, 983, 36, "outside"]      // forecourt linking the verandas to the front door
    ],
    rooms: [
      ["Toilet (Gents)~MBA ground floor", -90, 0, 90, 144, "toilet"],
      ["Lecture Hall MBA~ground floor", 0, 0, 401, 285, "lecture"],
      ["Toilet~inside, ground floor", 401, 0, 201, 69, "toilet"],
      ["Common Room (Ladies)", 602, 0, 201, 69, "service"],
      ["", 401, 69, 201, 117, "service"],
      ["Faculty Room MBA", 401, 186, 402, 286, "office", [[602, 69, 201, 117]]],
      ["Toilet (Ladies)~MBA ground floor", 803, 0, 90, 144, "toilet"],
      ["Wellness Clinic", 0, 285, 294, 187, "service"]
    ],
    stairs: MBA_STAIRS, voids: [], porch: MBA_PORCH,
    // ASSUMED: these two have no wall on a corridor on the plan, so they are reached through the faculty room.
    via: { "Common Room (Ladies)": "Faculty Room MBA", "Toilet": "Faculty Room MBA" },
    pois: [{ name: "Water", x: 190, y: 479, w: 24, h: 24 }, { name: "Fire Duct", x: 597, y: 481, w: 14, h: 14 }],
    areaLabels: [{ text: "LOBBY", x: 401, y: 540, size: 18 }],
    // ASSUMED: visitors walk in through the curved front porch.
    entrances: [{ id: "front", name: "front entrance", x: 401, y: 640, campusNode: "mba" }]
  };

  var mbaFirst = {
    id: "mba-1", building: "mba", level: 1, levelName: "First Floor",
    ox: -90, oy: 0, W: 983, H: 672,
    walk: MBA_UPPER_WALK,
    rooms: [
      ["Toilet (Gents)~MBA first floor", 0, 0, 60, 120, "toilet"],
      ["Lecture Hall MBA~first floor, left", 60, 0, 342, 230, "lecture"],
      ["Lecture Hall MBA~first floor, right", 402, 0, 341, 230, "lecture"],
      ["Toilet (Ladies)~MBA first floor", 743, 0, 60, 120, "toilet"],
      ["HOD Room~MBA first floor", 0, 290, 233, 182, "admin"],
      ["MBA Library", 571, 290, 232, 182, "service"]
    ],
    stairs: MBA_STAIRS, voids: [], porch: MBA_PORCH,
    pois: [{ name: "Water", x: 63, y: 238, w: 24, h: 24 }, { name: "Fire Duct", x: 541, y: 450, w: 14, h: 14 }]
  };

  var mbaSecond = {
    id: "mba-2", building: "mba", level: 2, levelName: "Second Floor",
    ox: -90, oy: 0, W: 983, H: 672,
    walk: MBA_UPPER_WALK.concat([[341, 0, 120, 230]]),   // open bay between the two halls
    rooms: [
      ["Toilet (Gents)~MBA second floor", 0, 0, 60, 120, "toilet"],
      ["Lecture Hall MCA~second floor", 60, 0, 281, 230, "lecture"],
      ["Lecture Hall MBA~second floor", 461, 0, 282, 230, "lecture"],
      ["Toilet (Ladies)~MBA second floor", 743, 0, 60, 120, "toilet"],
      ["Dean CSE & HOD MBA", 0, 290, 232, 182, "admin"],
      ["Faculty Room Computer Application", 571, 290, 232, 182, "office"]
    ],
    stairs: MBA_STAIRS, voids: [], porch: MBA_PORCH,
    pois: [{ name: "Water", x: 429, y: 10, w: 24, h: 24 }]
  };

  var mbaThird = {
    id: "mba-3", building: "mba", level: 3, levelName: "Third Floor",
    ox: -90, oy: 0, W: 983, H: 672,
    walk: MBA_UPPER_WALK,
    rooms: [
      ["Toilet (Gents)~MBA third floor", 0, 0, 60, 120, "toilet"],
      ["Advanced Programming Lab (MCA)", 60, 0, 683, 230, "lab"],
      ["Toilet (Ladies)~MBA third floor", 743, 0, 60, 120, "toilet"],
      ["S3/S4 MCA", 0, 290, 232, 91, "lecture"],
      ["MCA Department Library", 0, 381, 232, 91, "service"],
      ["Lecture Hall MCA~third floor", 571, 290, 232, 91, "lecture"],
      ["Exam Cell~MBA block", 571, 381, 232, 91, "admin"]
    ],
    stairs: MBA_STAIRS_TOP, voids: [], porch: MBA_PORCH, pois: []
  };

  /* ------------------------------------------------------------------ *
   *  CIVIL BLOCK                                                         *
   *  Ground, first, second, and third floors traced from the CAD plans   *
   *  and normalized to one shared footprint (886 plan units wide).       *
   * ------------------------------------------------------------------ */
  // ASSUMED: staircases are not marked on the CAD plans; placed off the central
  // corridor west of the Fire Duct so multi-floor routes work across all 4 levels.
  var CIVIL_STAIRS = [
    { id: "C1", name: "central stairs", x: 300, y: 190, w: 70, h: 66 }
  ];
  var CIVIL_POIS = [
    { name: "Fire Duct", x: 372, y: 190, w: 23, h: 24 }
  ];

  var civilGround = {
    id: "civil-g", building: "civil", level: 0, levelName: "Ground Floor",
    W: 886, H: 408,
    walk: [
      [0, 148, 830, 42],        // main east-west corridor
      [223, 76, 11, 72],        // passage to CG-05 Ladies Toilet
      [395, 190, 25, 108],      // vestibule to CG-08 & CG-07 toilets
      [758, 190, 72, 153],      // lobby (west of CG-10)
      [830, 201, 56, 142],      // lobby (south of CG-10)
      [758, 343, 128, 65]       // entrance porch
    ],
    rooms: [
      ["CG-06 Geotechnical Engineering Lab", 0, 0, 223, 148, "lab"],
      ["CG-05 Ladies Toilet", 223, 0, 63, 76, "toilet"],
      ["CG-04 Model Lab", 234, 76, 52, 72, "lab"],
      ["CG-03 Workshop", 286, 0, 297, 148, "lab"],
      ["CG-02 Survey Lab & Staff Room", 583, 0, 86, 148, "lab"],
      ["CG-01 Material Testing Lab", 669, 0, 217, 148, "lab"],
      ["CG-10 Consultancy Room", 830, 148, 56, 53, "office"],
      ["CG-08 Disabled Toilet", 420, 190, 70, 50, "toilet"],
      ["CG-07 Gents Toilet", 420, 240, 70, 58, "toilet"],
      ["CG-09 Transportation Engineering Lab", 490, 190, 268, 153, "lab"]
    ],
    stairs: CIVIL_STAIRS, voids: [], pois: CIVIL_POIS,
    areaLabels: [
      { text: "LOBBY", x: 822, y: 272, size: 13 },
      { text: "PORCH", x: 822, y: 376, size: 12 }
    ],
    entrances: [{ id: "porch", name: "porch entrance", x: 822, y: 405, campusNode: "civil" }]
  };

  var civilFirst = {
    id: "civil-1", building: "civil", level: 1, levelName: "First Floor",
    W: 886, H: 408,
    walk: [
      [0, 148, 886, 42],        // main east-west corridor
      [395, 190, 25, 108],      // vestibule to CF-06 Gents Toilet
      [758, 190, 128, 11]       // recess in front of CF-09 Department Library
    ],
    rooms: [
      ["CF-05 Environmental Engineering Lab", 0, 0, 223, 148, "lab"],
      ["CF-04 Ladies Toilet & Waiting Room", 223, 0, 63, 148, "toilet"],
      ["CF-03 Faculty Room", 286, 0, 248, 148, "office"],
      ["CF-02 Lecture Hall", 534, 0, 223, 148, "lecture"],
      ["CF-01 HOD's Office", 757, 0, 129, 148, "admin"],
      ["CF-06 Gents Toilet", 420, 190, 70, 108, "toilet"],
      ["CF-07 Professors Room", 490, 190, 58, 153, "office"],
      ["CF-08 Lecture Hall", 548, 190, 210, 153, "lecture"],
      ["CF-09 Department Library", 758, 201, 128, 142, "service"],
      ["Balcony", 758, 343, 128, 65, "service"]
    ],
    stairs: CIVIL_STAIRS, voids: [], pois: CIVIL_POIS
  };

  var civilSecond = {
    id: "civil-2", building: "civil", level: 2, levelName: "Second Floor",
    W: 886, H: 343,
    walk: [
      [0, 148, 886, 42],        // main east-west corridor
      [395, 190, 25, 108],      // vestibule to CS-06 Gents Toilet
      [535, 190, 13, 64],       // passage beside CS-07 DET Room to CS-08 Exam Cell
      [758, 190, 128, 11]       // recess in front of CS-10 Geology Lab
    ],
    rooms: [
      ["CS-07 Seminar Hall", 0, 0, 223, 148, "hall"],
      ["CS-06 Ladies Toilet & Waiting Room", 223, 0, 63, 148, "toilet"],
      ["CS-05 Room", 286, 0, 52, 148, "room"],
      ["CS-04 Faculty Room", 338, 0, 152, 148, "office"],
      ["CS-03 Lecture Hall", 490, 0, 182, 148, "lecture"],
      ["CS-02 Project Lab", 672, 0, 85, 148, "lab"],
      ["CS-01 Suite Room", 757, 0, 129, 148, "office"],
      ["CS-06 Gents Toilet", 420, 190, 70, 108, "toilet"],
      ["CS-07 DET Room", 490, 190, 45, 64, "office"],
      ["CS-08 Exam Cell", 490, 254, 58, 89, "admin"],
      ["CS-09 Lecture Hall", 548, 190, 210, 153, "lecture"],
      ["CS-10 Geology Lab", 758, 201, 128, 142, "lab"]
    ],
    stairs: CIVIL_STAIRS, voids: [], pois: CIVIL_POIS
  };

  var civilThird = {
    id: "civil-3", building: "civil", level: 3, levelName: "Third Floor",
    W: 886, H: 343,
    walk: [
      [0, 148, 886, 42],        // main east-west corridor
      [395, 190, 25, 108],      // vestibule to CT-06 Gents Toilet
      [758, 190, 128, 11]       // recess in front of CS-08 Room
    ],
    rooms: [
      ["CT-05 Hall", 0, 0, 223, 148, "hall"],
      ["CT-04 Ladies Toilet & Waiting Room", 223, 0, 63, 148, "toilet"],
      ["CT-03 Room", 286, 0, 85, 148, "room"],
      ["CT-02 Hall", 371, 0, 386, 148, "hall"],
      ["CT-01 Suite Room", 757, 0, 129, 148, "office"],
      ["CT-06 Gents Toilet", 420, 190, 70, 108, "toilet"],
      ["CT-07 Hall", 490, 190, 268, 153, "hall"],
      ["CS-08 Room", 758, 201, 128, 142, "room"]
    ],
    stairs: CIVIL_STAIRS, voids: [], pois: CIVIL_POIS
  };

  /* ------------------------------------------------------------------ *
   *  CAMPUS (outdoor) — traced from blocks/ASIET FULL MAP.jpg            *
   *  Coordinates are that image's pixels (1920 × 1080).                  *
   * ------------------------------------------------------------------ */
  function rect(x0, y0, x1, y1) { return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]; }

  var campus = {
    id: "campus", W: 1920, H: 1380,
    roundabout: { x: 1330, y: 613, r: 70 },
    blocks: [
      { id: "main", name: "Sri Bharati Tirtha Block", short: "MAIN BLOCK", aka: "Main Block", height: 46, entrance: "me",
        parts: [
          { poly: [[695, 100], [1215, 95], [1220, 468], [695, 472]], hole: [[812, 212], [1092, 208], [1097, 375], [818, 377]] },
          { poly: [[1272, 118], [1312, 115], [1380, 185], [1380, 385], [1275, 385]] },
          { poly: rect(1222, 18, 1275, 240), height: 32 },
          { poly: rect(1215, 165, 1274, 195), height: 30 }, { poly: rect(1212, 355, 1276, 385), height: 30 },
          { poly: rect(948, 470, 1033, 556), height: 18 }
        ], label: { x: 955, y: 152, size: 44 } },
      { id: "abh", name: "Sri Abhinava Vidyatirtha Block", short: "MECH BLOCK", aka: "Mech & AI Block", height: 32, entrance: "mech",
        parts: [
          { poly: rect(1488, 486, 1898, 722) },
          { poly: rect(1600, 722, 1630, 748), height: 20 },
          { poly: rect(1572, 748, 1878, 872), sub: "AI BLOCK" }
        ], label: { x: 1693, y: 604, size: 44 }, label2: { text: "AI BLOCK", x: 1725, y: 810, size: 40 } },
      { id: "mba", name: "MBA Block", short: "MBA BLOCK", height: 32, entrance: "mba",
        parts: [{ poly: rect(1490, 163, 1893, 430) }], label: { x: 1692, y: 296, size: 44 } },
      { id: "caf", name: "Cafeteria", short: "CAFETERIA", height: 16, entrance: "caf",
        parts: [{ poly: rect(1337, 884, 1464, 1027) }], label: { x: 1400, y: 955, size: 22 } },
      { id: "ccf", name: "CCF Block", short: "CCF BLOCK", height: 26, entrance: "ccf",
        parts: [{ poly: [[514, 715], [920, 715], [920, 835], [875, 835], [875, 858], [514, 858]] }], label: { x: 715, y: 786, size: 44 } },
      { id: "canteen", name: "Corporate / Canteen Block", short: "CORPORATE / CANTEEN BLOCK", height: 26, entrance: "canteen",
        parts: [{ poly: rect(65, 715, 390, 1047) }], label: { x: 228, y: 880, size: 34 } },
      { id: "civil", name: "Civil Block", short: "CIVIL BLOCK", aka: "Civil Engineering", height: 26, entrance: "civil",
        parts: [{ poly: rect(65, 1115, 390, 1345) }], label: { x: 228, y: 1230, size: 38 } },
      { id: "ground", name: "Ground", short: "GROUND", height: 2, flat: true, entrance: "ground",
        parts: [{ poly: rect(45, 53, 545, 540) }], label: { x: 295, y: 296, size: 60 } },
      { id: "gate", name: "Main Gate", short: "MAIN GATE", height: 0, marker: true, entrance: "gate",
        parts: [], label: { x: 26, y: 560, size: 22, rot: true } }
    ],
    // Walkway centre-lines. ring:true nodes form the roundabout.
    nodes: {
      gate: [14, 632], gateS: [28, 632], a: [228, 632], b: [410, 632], c: [622, 632], d: [790, 632], e: [895, 632], f: [1150, 632],
      me: [990, 548], mel: [915, 512], mer: [1066, 512],
      oW: [1212, 624, 1], oNW: [1247, 530, 1], oN: [1330, 495, 1], oNE: [1413, 530, 1],
      oE: [1448, 610, 1], oSE: [1413, 696, 1], oS0: [1385, 722, 1], oS: [1330, 731, 1], oSW: [1247, 696, 1],
      annex: [1320, 392], mba1: [1432, 300], mba: [1494, 282], mech: [1492, 606],
      ai1: [1492, 790], ai: [1574, 806], caf: [1392, 888],
      v1: [622, 385], v2: [622, 175], mainW: [697, 175], ground: [548, 385],
      canteen: [228, 718], ccf: [895, 718], b1: [410, 762], ccfw: [516, 800],
      wL: [28, 1082], civilN: [228, 1082], civil: [228, 1118]
    },
    edges: [
      ["gate", "gateS", 56], ["gateS", "a", 56], ["a", "b", 56], ["b", "c", 56], ["c", "d", 56], ["d", "e", 56], ["e", "f", 56], ["f", "oW", 56],
      ["me", "mel", 44], ["mel", "d", 44], ["me", "mer", 44], ["mer", "oW", 44],
      ["oW", "oNW", 46], ["oNW", "oN", 46], ["oN", "oNE", 46], ["oNE", "oE", 46], ["oE", "oSE", 46],
      ["oSE", "oS0", 46], ["oS0", "oS", 46], ["oS", "oSW", 46], ["oSW", "oW", 46],
      ["oN", "annex", 46], ["oNE", "mba1", 40], ["mba1", "mba", 40], ["oE", "mech", 60],
      ["oSE", "ai1", 40], ["ai1", "ai", 40], ["oS0", "caf", 46],
      ["c", "v1", 66], ["v1", "v2", 66], ["v2", "mainW", 30], ["v1", "ground", 26],
      ["a", "canteen", 56], ["e", "ccf", 48], ["b", "b1", 26], ["b1", "ccfw", 30],
      ["gateS", "wL", 28], ["wL", "civilN", 28], ["civilN", "civil", 28]
    ]
  };

  window.PUNCH_MAP = {
    // ASSUMED: Punch stands in the entrance lobby of the main block, facing the front door.
    // Move these two numbers once the robot's real parking spot is fixed.
    robot: { floor: "main-g", x: 715, y: 528 },
    buildings: [
      { id: "main", name: "Sri Bharati Tirtha Block", aka: "Main Block", tabSub: "Sri Bharati Tirtha", floors: ["main-g", "main-1", "main-2"] },
      { id: "abh", name: "Sri Abhinava Vidyatirtha Block", aka: "Mech & AI Block", tab: "Mech & AI", tabSub: "Abhinava Block", floors: ["abh-g", "abh-1", "abh-2"] },
      { id: "mba", name: "MBA Block", aka: "MBA & MCA", tab: "MBA Block", tabSub: "MBA & MCA", floors: ["mba-g", "mba-1", "mba-2", "mba-3"] },
      { id: "civil", name: "Civil Block", aka: "Civil Engineering", tab: "Civil Block", tabSub: "Engineering", floors: ["civil-g", "civil-1", "civil-2", "civil-3"] }
    ],
    floors: [mainGround, mainFirst, mainSecond, abhGround, abhFirst, abhSecond, mbaGround, mbaFirst, mbaSecond, mbaThird, civilGround, civilFirst, civilSecond, civilThird],
    campus: campus
  };
})();
