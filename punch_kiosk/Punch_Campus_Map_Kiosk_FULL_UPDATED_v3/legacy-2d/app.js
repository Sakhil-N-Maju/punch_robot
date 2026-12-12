const floors = [
{
 id:"ab-ground", short:"Abhinava • Ground", title:"Sri Abhinava Vidyatirtha Block", subtitle:"Ground Floor",
 start:{x:500,y:445,label:"Lobby / Robot"},
 rooms:[
  ["Machine Tools Lab",55,45,235,135],["Fluid Mechanics & Hydraulic Lab",290,45,205,135],
  ["Terminal Engineering Lab I",565,45,290,135],["Ladies Toilet",500,20,65,40,"special"],
  ["Staff Room",55,185,125,155],["Staff Room",350,185,125,155],
  ["Workshop Superintendent",565,185,290,55,"admin"],["Machine Tools Lab I",565,240,290,45],
  ["CNC Machining Center",675,430,180,105],["Indoor Substation",675,535,180,95],
  ["Faculty Room",285,470,165,75],["Gents Toilet",5,315,45,55,"special"],
  ["Stair",85,365,115,55,"stair"],["Stair",360,365,115,55,"stair"],
  ["Stair",760,300,95,70,"stair"]
 ],
 labels:[]
},
{
 id:"ab-first", short:"Abhinava • First", title:"Sri Abhinava Vidyatirtha Block", subtitle:"First Floor",
 start:{x:420,y:420,label:"Stair / Arrival"},
 rooms:[
  ["Therminal Engineering Lab II",45,45,230,120],["Machine Tools Lab II",45,165,230,145],
  ["Lecture Hall",310,45,180,105],["Lecture Hall",310,150,180,105],
  ["Gents Toilet",490,45,105,60,"special"],
  ["Lecture Hall",655,45,300,145],["Lecture Hall",655,190,300,155],
  ["Faculty Room Mechanical",45,310,150,175],["Faculty Room Mechanical",355,350,180,120],
  ["AI & DS Faculty Room",760,500,195,80],["Staff Toilet",840,455,115,45,"special"],
  ["HOD Room Mechanical",95,535,190,85,"admin"],["AI & DS Department",310,535,190,65,"admin"],
  ["Stair",50,500,170,55,"stair"],["Stair",365,485,170,55,"stair"],["Stair",790,345,165,60,"stair"],
  ["Ladies Toilet",0,310,45,60,"special"]
 ]
},
{
 id:"adi-first", short:"Main / Adi Shankara • First", title:"Adi Shankara Institute", subtitle:"First Floor",
 start:{x:165,y:500,label:"Lobby / Entrance"},
 rooms:[
  ["F-31 • Toilet Gents",40,55,120,45,"special"],["F-30",160,55,155,45],["F-29",315,55,155,45],["F-28",470,55,155,45],
  ["F-27 • College Store",665,55,85,45],["F-26",750,55,90,45],["F-25 • Internet Lab",840,55,150,45],
  ["F-24 • Toilet Ladies",815,10,90,40,"special"],["F-23 • Toilet Gents",915,55,75,45,"special"],
  ["F-22",925,105,65,75],["F-21",925,180,65,75],["F-20",925,255,65,75],["F-19",925,330,65,75],["F-18",925,405,65,75],
  ["F-32 • Seminar Hall",55,155,120,225],["F-33",55,380,120,45],["F-02 • Administrative Office",55,425,120,60],
  ["F-01A • Principal Cabin",5,425,50,55],["F-01",5,480,65,45],["VL",70,480,75,45],
  ["F-03",145,470,80,55],["F-04",225,470,80,55],["F-05",305,470,80,55],
  ["F-06 • I.T. Centre",420,470,220,55],["F-07",650,470,80,55],["F-08",730,470,80,55],["F-09",810,470,80,55],
  ["F-16",650,155,95,55],["F-15",650,210,95,55],["F-12",650,265,95,55],["F-11",650,320,95,60],
  ["F-17",765,155,75,35],["F-15A",765,190,75,30],["F-14",765,220,75,35],["F-13A",765,255,75,30],
  ["F-13",765,285,75,35],["F-11A",765,320,75,30],["F-10 • Academic Cell",765,350,75,50],
  ["Open Area",175,155,475,285,"open"],
  ["Stair",40,105,80,50,"stair"],["Stair",575,415,65,55,"stair"],["Stair",755,400,75,55,"stair"],["Stair",875,140,55,70,"stair"],["Stair",875,425,70,55,"stair"]
 ]
},
{
 id:"bharati-second", short:"Bharati Tirtha • Second", title:"Sri Bharati Tirtha Block", subtitle:"Second Floor",
 start:{x:170,y:430,label:"Stair / Arrival"},
 rooms:[
  ["Ladies Toilet",65,30,55,60,"special"],
  ["Microprocessor & Microcontroller Lab",115,65,145,75],["M.Tech Embedded Systems",260,65,145,75],
  ["Circuit Labs",405,65,135,75],["Electronics Workshop",540,65,145,75],
  ["VLSI Lab",685,65,55,75],["Simulation Lab ECE",750,65,160,75],
  ["Programming and Simulation Lab ECE",910,65,150,75],["Power System Simulation Lab",1060,65,125,75],
  ["Ladies Common Room",1185,65,65,75],
  ["Students Counsel",685,140,80,45],["Auditorium",55,170,185,300],
  ["S1 PEPS MTech ECE",0,455,85,70],
  ["IOT Lab",805,170,110,95],["Faculty Room ECE 2",805,265,110,95],
  ["Faculty Room ECE 1",805,360,110,95],["Library ECE",805,455,110,70],
  ["Lecture Hall",0,555,120,60],["Lecture Hall",120,555,120,60],["Lecture Hall",240,555,120,60],
  ["Lecture Hall",940,555,100,60],["Lecture Hall",1040,555,100,60],["Lecture Hall",1140,555,100,60],
  ["Mini Seminar Hall",445,555,210,60],
  ["ARISE Lab",1080,170,150,75],["Lecture Hall",1080,245,150,75],["Lecture Hall",1080,320,150,75],
  ["Lecture Hall",1080,395,150,75],["Project Lab",1080,470,150,75],
  ["Stair",20,490,80,55,"stair"],["Stair",520,490,75,65,"stair"],["Stair",690,170,70,70,"stair"],["Stair",940,150,75,70,"stair"],["Stair",940,480,75,70,"stair"],
  ["Lift",270,170,55,55,"special"],
  ["Drinking Water",680,145,45,30,"water"],
  ["Service / Support",930,170,55,55,"admin"],["Service / Support",930,225,55,55,"admin"],["Service / Support",930,280,55,55,"admin"],
  ["Service / Support",930,335,55,55,"admin"],["Service / Support",930,390,55,55,"admin"]
 ]
}
];

const colors={room:"#b9ece8", admin:"#d6a4ad", special:"#e78c8c", stair:"#d7e0e0", bridge:"#d7e0e0", open:"#b7cf7a", water:"#bde8f4"};
let floor=floors[0], selected=null, zoom=1, panX=0, panY=0, dragging=false, dragStart=null; window.startStairIndex=null;

const $=s=>document.querySelector(s);
function esc(s){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]));}
function roomId(label){return label+"_"+Math.random().toString(36).slice(2,7)}

function renderPlaceList(){
  const list=$("#placeList");
  if(!list) return;
  const items=floor.rooms.map((r,i)=>({r,i}))
    .filter(x=>x.r[5]!=="stair" && x.r[0] && x.r[0].trim());

  list.innerHTML=items.map(x=>{
    const active=x.i===selected ? " active" : "";
    return `<button type="button" class="place-item${active}" data-room-index="${x.i}">
      <span class="place-name">${esc(x.r[0])}</span>
      <span class="place-arrow">›</span>
    </button>`;
  }).join("");

  list.querySelectorAll(".place-item").forEach(btn=>{
    const choose=(e)=>{
      if(e) e.preventDefault();
      if(e) e.stopPropagation();
      selected=Number(btn.dataset.roomIndex);
      clearRoute();
      selectRoom();
      renderPlaceList();
    };
    btn.addEventListener("pointerup",choose);
    btn.addEventListener("click",choose);
  });
}

function drawFloor(){
  floor=floors.find(f=>f.id===floor.id)||floors[0];
  $("#mapTitle").textContent=floor.title;
  $("#mapSubtitle").textContent=floor.subtitle;
  $("#floorTabs").innerHTML=floors.map(f=>`<button class="floor-tab ${f.id===floor.id?"active":""}" data-floor="${f.id}">${esc(f.short)}</button>`).join("");
  document.querySelectorAll(".floor-tab").forEach(b=>b.onclick=()=>{floor=floors.find(f=>f.id===b.dataset.floor);selected=null;clearRoute();window.startStairIndex=null;drawFloor();});
  const stairs=floor.rooms.map((r,i)=>({r,i})).filter(x=>x.r[5]==="stair");
  if(window.startStairIndex==null || !stairs.some(x=>x.i===window.startStairIndex)) window.startStairIndex=stairs[0]?.i ?? null;
  const stairSelect=$("#stairSelect");
  stairSelect.innerHTML=stairs.map((x,n)=>`<option value="${x.i}" ${x.i===window.startStairIndex?"selected":""}>Stair ${n+1}</option>`).join("");
  stairSelect.onchange=()=>{window.startStairIndex=+stairSelect.value;clearRoute();drawFloor();};
  let svg=`<svg viewBox="0 0 1000 650" xmlns="http://www.w3.org/2000/svg" aria-label="${esc(floor.title)} ${esc(floor.subtitle)}">
  <defs>
    <pattern id="mapGrid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="#d9e2d9" stroke-width="0.8" opacity=".55"/></pattern>
    <filter id="roomShadow" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#53645a" flood-opacity=".16"/></filter>
  </defs>
  <rect width="1000" height="650" fill="#e9f0e6"/>
  <rect x="12" y="12" width="976" height="626" rx="22" fill="#f5f2e8" stroke="#9aa99a" stroke-width="2"/>
  <rect x="22" y="22" width="956" height="606" rx="18" fill="url(#mapGrid)"/>
  <g fill="none" stroke="#d3c8ad" stroke-width="34" stroke-linecap="round" opacity=".9">
    <path d="M32 142 H968"/><path d="M32 386 H968"/><path d="M232 30 V620"/><path d="M650 30 V620"/>
  </g>
  <g fill="none" stroke="#fffdf6" stroke-width="20" stroke-linecap="round">
    <path d="M32 142 H968"/><path d="M32 386 H968"/><path d="M232 30 V620"/><path d="M650 30 V620"/>
  </g>
  <g fill="#8bb58b" opacity=".55"><circle cx="55" cy="62" r="18"/><circle cx="935" cy="585" r="22"/><circle cx="930" cy="70" r="14"/><circle cx="75" cy="565" r="20"/></g>
  <g fill="#55785d" opacity=".8"><circle cx="55" cy="62" r="5"/><circle cx="935" cy="585" r="6"/><circle cx="930" cy="70" r="4"/><circle cx="75" cy="565" r="5"/></g>
  <text x="500" y="38" text-anchor="middle" font-size="13" font-weight="900" letter-spacing="2" fill="#42534a">${esc(floor.title.toUpperCase())} • ${esc(floor.subtitle.toUpperCase())}</text>
  <g transform="translate(930 48)"><circle r="24" fill="#fffdf6" stroke="#839186"/><path d="M0 -18 L5 3 L0 0 L-5 3Z" fill="#355b50"/><text x="0" y="17" text-anchor="middle" font-size="8" font-weight="900" fill="#355b50">N</text></g>
  <g transform="translate(45 605)"><rect width="125" height="25" rx="8" fill="#fffdf6" stroke="#c5c8bd"/><path d="M14 13h70" stroke="#50645a" stroke-width="3"/><path d="M14 9v8M84 9v8" stroke="#50645a" stroke-width="2"/><text x="94" y="16" font-size="8" font-weight="800" fill="#50645a">MAP VIEW</text></g>`;
  // Building/open-area footprints: the room blocks sit inside these map-like zones.
  if(floor.id==="adi-first"){
    svg+=`<path d="M164 148 Q164 136 176 136 H646 Q658 136 658 148 V450 Q658 462 646 462 H176 Q164 462 164 450Z" fill="#a9c98d" stroke="#66845c" stroke-width="3" stroke-dasharray="8 5"/>
      <text x="410" y="306" text-anchor="middle" font-size="18" font-weight="900" letter-spacing="2" fill="#496446">OPEN COURTYARD</text>`;
  }
  if(floor.id==="ab-ground") svg+=`<path d="M205 160 Q205 150 216 150 H555 Q566 150 566 161 V528 Q566 539 555 539 H216 Q205 539 205 528Z" fill="#fffdf6" stroke="#8d9d91" stroke-width="3" stroke-dasharray="10 5"/><text x="385" y="520" text-anchor="middle" font-size="11" font-weight="800" fill="#65756a">LOBBY • MAIN CORRIDOR</text>`;
  if(floor.id==="ab-first") svg+=`<path d="M205 160 Q205 150 216 150 H660 Q670 150 670 160 V515 Q670 525 660 525 H216 Q205 525 205 515Z" fill="#fffdf6" stroke="#8d9d91" stroke-width="3" stroke-dasharray="10 5"/>
    <g aria-label="Connecting bridge between Mechanical lecture halls and the two lecture halls">
      <path d="M490 122 H655" stroke="#cfc3a6" stroke-width="34" stroke-linecap="round"/>
      <path d="M490 122 H655" stroke="#fffdf6" stroke-width="22" stroke-linecap="round"/>
      <path d="M490 111 H655 M490 133 H655" stroke="#8e9a8f" stroke-width="2" stroke-dasharray="7 6" opacity=".9"/>
      <text x="572" y="116" text-anchor="middle" font-size="9" font-weight="900" letter-spacing="1.2" fill="#58675e">CONNECTING BRIDGE</text>
    </g>`;
  if(floor.id==="bharati-second") svg+=`<path d="M235 145 Q235 135 247 135 H810 Q822 135 822 147 V490 Q822 502 810 502 H247 Q235 502 235 490Z" fill="#fffdf6" stroke="#8d9d91" stroke-width="3" stroke-dasharray="10 5"/>`;
  floor.rooms.forEach((r,i)=>{
    const [label,x,y,w,h,type="room"]=r;
    const fill=colors[type]||colors.room;
    const cls=selected===i?"map-room selected":"map-room";
    if(type==="stair") return;
    const words=label.split(/\s+/);
    const maxChars=Math.max(5, Math.floor(w/7.2));
    const lines=[]; let line="";
    for(const word of words){
      const candidate=line?line+" "+word:word;
      if(candidate.length>maxChars && line){lines.push(line);line=word;} else line=candidate;
    }
    if(line)lines.push(line);
    const maxLines=Math.max(1,Math.floor((h-12)/13));
    let visible=lines.slice(0,maxLines);
    if(lines.length>maxLines){
      visible[maxLines-1]=visible[maxLines-1].replace(/\s+\S*$/,"")+"…";
    }
    const fs=Math.max(7,Math.min(12, Math.floor(Math.min(w/Math.max(visible[0].length,8)*1.45,h/Math.max(visible.length,1)*0.42))));
    const startY=y+h/2-(visible.length-1)*(fs+2)/2;
    const cut=Math.min(12,Math.max(5,Math.min(w,h)*.12));
    const roomPath=`M ${x+cut} ${y} H ${x+w-cut} L ${x+w} ${y+cut} V ${y+h-cut} L ${x+w-cut} ${y+h} H ${x+cut} L ${x} ${y+h-cut} V ${y+cut} Z`;
    const stroke=type==="special"?"#9c5b5f":type==="admin"?"#87636b":type==="open"?"#66845c":type==="bridge"?"#697b80":"#64776d";
    svg+=`<g class="${cls}" data-index="${i}" filter="url(#roomShadow)">
      <path d="${roomPath}" fill="${fill}" stroke="${stroke}" stroke-width="2"/>
      <path d="M ${x+cut+4} ${y+4} H ${x+w-cut-4}" stroke="#ffffff" stroke-width="2" opacity=".55"/>
      ${type==="special"?`<circle cx="${x+w/2}" cy="${y+12}" r="6" fill="#9a3038" stroke="#fff" stroke-width="2"/>`:type==="bridge"?`<path d="M ${x+18} ${y+h/2-8} H ${x+w-18} M ${x+18} ${y+h/2+8} H ${x+w-18}" stroke="#697b80" stroke-width="2" stroke-dasharray="7 5"/>`:""}
      <text x="${x+w/2}" y="${startY}" text-anchor="middle" font-size="${fs}" font-weight="800" fill="#29423a">${visible.map((ln,j)=>`<tspan x="${x+w/2}" dy="${j?fs+2:0}">${esc(ln)}</tspan>`).join("")}</text>
      <path d="${roomPath}" fill="#ffffff" fill-opacity="0.001" stroke="none" pointer-events="all"/>
    </g>`;
  });
  // Staircases are the navigation starting points. No "YOU ARE HERE" / robot marker is shown.
  const stairMarkers = floor.rooms.map((r,i)=>({r,i})).filter(x=>x.r[5]==="stair");
  stairMarkers.forEach((x,n)=>{
    const r=x.r, x0=r[1], y0=r[2], w=r[3], h=r[4];
    const active=(window.startStairIndex===x.i);
    svg+=`<g class="stair-marker ${active?"stair-highlight":""}" data-stair-index="${x.i}">
      <rect x="${x0}" y="${y0}" width="${w}" height="${h}" rx="10"/>
      <path d="M${x0+10} ${y0+h-12}h${w-20}M${x0+15} ${y0+h-21}h${w-30}M${x0+20} ${y0+h-30}h${w-40}" stroke="#6a7c80" stroke-width="3"/>
      <text x="${x0+w/2}" y="${y0+h/2+4}" text-anchor="middle">STAIR ${n+1}</text>
    </g>`;
  });
  svg+=`</svg>`;
  $("#mapStage").innerHTML=svg;
  renderPlaceList();
  const svgEl=$("#mapStage svg");
  svgEl.style.touchAction="none";
  svgEl.addEventListener("pointerdown", e=>{
    const room=e.target.closest(".map-room");
    if(room){
      e.preventDefault();
      e.stopPropagation();
      selected=Number(room.dataset.index);
      clearRoute();
      selectRoom();
      renderPlaceList();
      return;
    }
    const stair=e.target.closest(".stair-marker");
    if(stair){
      e.preventDefault();
      e.stopPropagation();
      window.startStairIndex=Number(stair.dataset.stairIndex);
      const stairSelect=$("#stairSelect");
      if(stairSelect) stairSelect.value=String(window.startStairIndex);
      clearRoute();
      drawFloor();
    }
  });

  svgEl.addEventListener("click", e=>{
    const room=e.target.closest(".map-room");
    if(room){
      e.stopPropagation();
      selected=Number(room.dataset.index);
      selectRoom();
      return;
    }
    const stair=e.target.closest(".stair-marker");
    if(stair){
      e.stopPropagation();
      window.startStairIndex=Number(stair.dataset.stairIndex);
      const stairSelect=$("#stairSelect");
      if(stairSelect) stairSelect.value=String(window.startStairIndex);
      clearRoute();
      drawFloor();
    }
  });
  document.querySelectorAll(".stair-marker").forEach(el=>el.addEventListener("click",e=>{
    e.stopPropagation();
    window.startStairIndex=+el.dataset.stairIndex;
    const stairSelect=$("#stairSelect"); if(stairSelect) stairSelect.value=String(window.startStairIndex);
    clearRoute(); drawFloor();
  }));
  applyTransform();
}
function selectRoom(){
  renderPlaceList();
  document.querySelectorAll(".map-room").forEach((e,i)=>e.classList.toggle("selected",i===selected));
  if(selected==null){$("#destinationName").textContent="Select a place";$("#destinationMeta").textContent="Choose any labelled room on the map.";$("#directionBtn").disabled=true;return;}
  const r=floor.rooms[selected]; $("#destinationName").textContent=r[0]; $("#destinationMeta").textContent=`${floor.title} • ${floor.subtitle}`;
  $("#directionBtn").disabled=false; clearRoute();
}
function centerFor(r){return {x:r[1]+r[3]/2,y:r[2]+r[4]/2};}
function clearRoute(){const old=document.querySelector(".route-layer"); if(old)old.remove();}
function getStartPoint(){
  const idx=window.startStairIndex;
  if(idx==null) return floor.start;
  return centerFor(floor.rooms[idx]);
}
function directionBetween(a,b){
  const dx=b.x-a.x, dy=b.y-a.y;
  if(Math.abs(dx)>=Math.abs(dy)){
    return dx>=0 ? {dir:"RIGHT", arrow:"→", axis:"h"} : {dir:"LEFT", arrow:"←", axis:"h"};
  }
  return dy>=0 ? {dir:"DOWN", arrow:"↓", axis:"v"} : {dir:"UP", arrow:"↑", axis:"v"};
}
function turnDirection(prev,next){
  const a=directionBetween(prev,next);
  return a;
}
function showDirection(){
  if(selected==null)return;
  clearRoute();

  const r=floor.rooms[selected], dest=centerFor(r), s=getStartPoint();

  // Orthogonal indoor path: first travel along one corridor axis, then turn
  // and approach the destination. The visible arrows make the travel direction
  // unambiguous.
  const horizontalFirst=Math.abs(dest.x-s.x)>=Math.abs(dest.y-s.y);
  const corner=horizontalFirst ? {x:dest.x,y:s.y} : {x:s.x,y:dest.y};
  const pts=[{x:s.x,y:s.y},corner,{x:dest.x,y:dest.y}];

  // Remove duplicate points for rooms directly aligned with the staircase.
  const cleanPts=pts.filter((p,i)=>i===0 || p.x!==pts[i-1].x || p.y!==pts[i-1].y);

  let layer=`<defs>
    <marker id="routeArrow" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto" markerUnits="strokeWidth">
      <path d="M0,0 L10,5 L0,10 z" fill="#0ccfbd"/>
    </marker>
  </defs><g class="route-layer">`;

  for(let i=0;i<cleanPts.length-1;i++){
    const a=cleanPts[i], b=cleanPts[i+1];
    layer+=`<line class="route-line route-segment" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" marker-end="url(#routeArrow)"/>`;

    // Add a second arrow on long segments so direction is visible while walking.
    const dx=b.x-a.x, dy=b.y-a.y, len=Math.hypot(dx,dy);
    if(len>130){
      const t=.58;
      const ax=a.x+(b.x-a.x)*t, ay=a.y+(b.y-a.y)*t;
      const t2=.60;
      const bx=a.x+(b.x-a.x)*t2, by=a.y+(b.y-a.y)*t2;
      layer+=`<line class="route-mini-arrow" x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}" marker-end="url(#routeArrow)"/>`;
    }
  }

  layer+=`<circle cx="${s.x}" cy="${s.y}" r="11" class="route-node"/>
    <text x="${s.x+14}" y="${s.y+4}" class="route-label">START: STAIR</text>`;

  cleanPts.forEach((p,i)=>{
    if(i>0 && i<cleanPts.length-1)
      layer+=`<circle cx="${p.x}" cy="${p.y}" r="7" class="route-turn"/>`;
  });

  layer+=`<circle cx="${dest.x}" cy="${dest.y}" r="12" class="destination-pulse"/>
    <text x="${dest.x+15}" y="${dest.y+4}" class="route-label">DESTINATION</text></g>`;

  const svg=document.querySelector("#mapStage svg");
  svg.insertAdjacentHTML("beforeend",layer);
  renderSteps(cleanPts,s,dest);
}
function renderSteps(pts,s,dest){
  const r=floor.rooms[selected], name=r[0];
  const stairs=floor.rooms.filter(x=>x[5]==="stair");
  const stairNumber=stairs.indexOf(floor.rooms[window.startStairIndex])+1;
  const steps=[];

  steps.push(`Start from <b>Stair ${stairNumber}</b>.`);

  for(let i=0;i<pts.length-1;i++){
    const d=directionBetween(pts[i],pts[i+1]);
    const distance=Math.round(Math.hypot(pts[i+1].x-pts[i].x,pts[i+1].y-pts[i].y));
    if(distance<10) continue;

    if(i===0){
      steps.push(`<span class="dir-badge">${d.arrow} ${d.dir}</span> Walk along the corridor.`);
    }else{
      const prev=directionBetween(pts[i-1],pts[i]).dir;
      let turn="Continue";
      if(prev!==d.dir){
        const rightTurns = {
          "RIGHT,DOWN":true,"DOWN,LEFT":true,"LEFT,UP":true,"UP,RIGHT":true
        };
        turn=rightTurns[`${prev},${d.dir}`] ? "Turn right" : "Turn left";
      }
      steps.push(`<span class="dir-badge">${d.arrow} ${d.dir}</span> <b>${turn}</b> and continue along the corridor.`);
    }
  }

  const lower=name.toLowerCase();
  if(lower.includes("toilet")) steps.push(`Follow the highlighted path to the marked <b>toilet</b>.`);
  else if(lower.includes("lab")) steps.push(`Follow the highlighted path to the <b>lab</b>.`);
  else if(lower.includes("hall")) steps.push(`Follow the highlighted path to the <b>hall</b>.`);
  else if(lower.includes("office") || lower.includes("cabin")) steps.push(`Follow the highlighted path to the <b>office</b>.`);
  else steps.push(`Continue to <b>${esc(name)}</b>.`);

  steps.push(`Destination reached: <b>${esc(name)}</b>.`);

  $("#directions").innerHTML=steps.map((text,i)=>
    `<div class="step"><div class="step-no">${i+1}</div><div class="step-text">${text}</div></div>`
  ).join("");
}
function allPlaces(){
  return floors.flatMap(f=>f.rooms.map((r,i)=>({floor:f,index:i,label:r[0]})));
}
function search(){
  const q=$("#search").value.trim().toLowerCase(), box=$("#searchResults");
  if(!q){box.style.display="none";return;}
  const res=allPlaces().filter(x=>x.label.toLowerCase().includes(q)||x.floor.title.toLowerCase().includes(q)||x.floor.subtitle.toLowerCase().includes(q)).slice(0,12);
  box.innerHTML=res.length?res.map(x=>`<div class="result" data-floor="${x.floor.id}" data-index="${x.index}"><strong>${esc(x.label)}</strong><small>${esc(x.floor.title)} • ${esc(x.floor.subtitle)}</small></div>`).join(""):`<div class="result"><strong>No matching room</strong><small>Try a room number, lab or hall name.</small></div>`;
  box.style.display="block";
  box.querySelectorAll(".result[data-index]").forEach(el=>el.onclick=()=>{
    floor=floors.find(f=>f.id===el.dataset.floor); selected=+el.dataset.index; box.style.display="none"; $("#search").value=""; drawFloor(); selectRoom();
    const r=floor.rooms[selected], c=centerFor(r); fitTo(c.x,c.y);
  });
}
function applyTransform(){ $("#mapStage").style.transform=`translate(${panX}px,${panY}px) scale(${zoom})`; $("#zoomValue").textContent=Math.round(zoom*100)+"%"; }
function fitTo(x,y){const vp=$("#mapViewport"); const w=vp.clientWidth,h=vp.clientHeight; zoom=Math.min(1.25,Math.max(.8,Math.min(w/1000,h/650)*1.35)); panX=(w-1000*zoom)/2-x*zoom+w*.0; panY=(h-650*zoom)/2-y*zoom+h*.0; applyTransform();}
$("#directionBtn").onclick=showDirection;
$("#search").addEventListener("input",search); $("#clearSearch").onclick=()=>{$("#search").value="";$("#searchResults").style.display="none";};
$("#zoomIn").onclick=()=>{zoom=Math.min(2.2,zoom+.15);applyTransform()}; $("#zoomOut").onclick=()=>{zoom=Math.max(.55,zoom-.15);applyTransform()};
$("#resetBtn").onclick=()=>{zoom=1;panX=0;panY=0;applyTransform()};
$("#mapViewport").addEventListener("pointerdown",e=>{
  const room=e.target.closest ? e.target.closest(".map-room") : null;
  const stair=e.target.closest ? e.target.closest(".stair-marker") : null;

  if(room){
    e.preventDefault();
    e.stopPropagation();
    selected=Number(room.dataset.index);
    clearRoute();
    selectRoom();
    renderPlaceList();
    dragging=false;
    return;
  }

  if(stair){
    e.preventDefault();
    e.stopPropagation();
    window.startStairIndex=Number(stair.dataset.stairIndex);
    const stairSelect=$("#stairSelect");
    if(stairSelect) stairSelect.value=String(window.startStairIndex);
    clearRoute();
    drawFloor();
    dragging=false;
    return;
  }

  dragging=true;
  $("#mapViewport").classList.add("dragging");
  dragStart={x:e.clientX,y:e.clientY,px:panX,py:panY};
  if(e.pointerType!=="mouse") $("#mapViewport").setPointerCapture(e.pointerId);
});
$("#mapViewport").addEventListener("pointermove",e=>{if(!dragging)return;panX=dragStart.px+e.clientX-dragStart.x;panY=dragStart.py+e.clientY-dragStart.y;applyTransform()});
["pointerup","pointercancel"].forEach(ev=>$("#mapViewport").addEventListener(ev,()=>{dragging=false;$("#mapViewport").classList.remove("dragging")}));
$("#mapViewport").addEventListener("wheel",e=>{e.preventDefault();zoom=Math.min(2.2,Math.max(.55,zoom+(e.deltaY<0?.1:-.1)));applyTransform()},{passive:false});
drawFloor();

/* Punch kiosk: fixed 1080x1920 design scaled to the physical touchscreen */
(function initPunchKiosk(){
  const frame=document.getElementById("punch-frame");
  const fit=()=>{
    const scale=Math.min(window.innerWidth/1080,window.innerHeight/1920);
    frame.style.transform=`scale(${scale})`;
  };
  fit();
  window.addEventListener("resize",fit);

  const home=document.getElementById("homeBtn");
  if(home) home.addEventListener("pointerup",()=>{
    selected=null;
    clearRoute();
    window.scrollTo(0,0);
    drawFloor();
    selectRoom();
  });
})();
