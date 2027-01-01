// Places Punch can point a visitor to on the 3D campus map. Every `room` must
// match a name (before any "~") on that floor in
// Punch_Campus_Map_Kiosk_FULL_UPDATED_v3/map-data.js, and every `block` a
// campus block id there. tests/chatEngine.test.mjs checks this.
// Do not add a place that is not drawn on the map.
export const PLACES = [
  // Labs. The first ones cover a whole department; the map does not draw every lab.
  { match: /\b(ai|artificial intelligence|data science|turing|hinton|hamilton|si)\b.*\blabs?\b/, label: 'The AI labs', say: 'The AI and Data Science labs, Turing, Hinton, Hamilton and SI, are not marked on my map one by one. The department is on the first floor of the Mech & AI Block, so please ask there.', where: 'Mech & AI Block, first floor', floor: 'abh-1', room: 'AI & DS Department (HOD)' },
  { match: /\b(ece|electronics)\b.*\blabs?\b/, label: 'The ECE labs', say: 'The ECE labs on my map are on the second floor of the Main Block: Simulation, VLSI Design, Microprocessor, Circuit and IoT.', where: 'Main Block, second floor', floor: 'main-2', room: 'Simulation Lab ECE' },
  { match: /\b(eee|electrical)\b.*\blabs?\b|power system\w*\b.*\blab\b/, label: 'The EEE labs', say: 'The Power System Simulation Lab is on the second floor of the Main Block. The other EEE labs are not marked on my map yet.', where: 'Main Block, second floor', floor: 'main-2', room: 'Power System Simulation Lab' },
  { match: /\bmechanical\b.*\blabs?\b/, label: 'The Mechanical labs', say: 'The Mechanical labs are on the ground floor of the Mech & AI Block: Machine Tools, Fluid Mechanics, Thermal Engineering and CNC.', where: 'Mech & AI Block, ground floor', floor: 'abh-g', room: 'Machine Tools Lab' },
  { match: /\bcivil\b.*\blabs?\b/, label: 'The Civil labs', say: 'Most Civil labs are on the ground floor of the Civil Block: Geotechnical, Material Testing, Survey and Transportation. The Environmental lab is on its first floor.', where: 'Civil Block, ground floor', floor: 'civil-g', room: 'CG-06 Geotechnical Engineering Lab' },
  { match: /internet lab/, label: 'The Internet Lab (F-25)', where: 'Main Block, first floor', floor: 'main-1', room: 'F-25 Internet Lab' },
  { match: /vlsi( design)? lab/, label: 'The VLSI Design Lab', where: 'Main Block, second floor', floor: 'main-2', room: 'VLSI Design Lab' },
  { match: /micro ?processor|micro ?controller/, label: 'The Microprocessor & Microcontroller Lab', where: 'Main Block, second floor', floor: 'main-2', room: 'Microprocessor & Microcontroller Lab' },
  { match: /\biot lab/, label: 'The IoT Lab', where: 'Main Block, second floor', floor: 'main-2', room: 'IOT Lab' },
  { match: /circuits? lab/, label: 'The Circuit Lab', where: 'Main Block, second floor', floor: 'main-2', room: 'Circuit Lab' },
  { match: /project lab/, label: 'The Project Lab', where: 'Main Block, second floor', floor: 'main-2', room: 'Project Lab' },
  { match: /simulation lab/, label: 'The ECE Simulation Lab', where: 'Main Block, second floor', floor: 'main-2', room: 'Simulation Lab ECE' },
  { match: /\bcnc\b/, label: 'The CNC Machining Center', where: 'Mech & AI Block, ground floor', floor: 'abh-g', room: 'CNC Machining Center' },
  { match: /machine tools? lab/, label: 'The Machine Tools Lab', where: 'Mech & AI Block, ground floor', floor: 'abh-g', room: 'Machine Tools Lab' },
  { match: /fluid mechanics/, label: 'The Fluid Mechanics & Hydraulic Lab', where: 'Mech & AI Block, ground floor', floor: 'abh-g', room: 'Fluid Mechanics & Hydraulic Lab' },
  { match: /thermal( engineering)? lab/, label: 'The Thermal Engineering Lab', where: 'Mech & AI Block, ground floor', floor: 'abh-g', room: 'Thermal Engineering Lab I' },
  { match: /geo ?technical/, label: 'The Geotechnical Lab (CG-06)', where: 'Civil Block, ground floor', floor: 'civil-g', room: 'CG-06 Geotechnical Engineering Lab' },
  { match: /survey lab/, label: 'The Survey Lab (CG-02)', where: 'Civil Block, ground floor', floor: 'civil-g', room: 'CG-02 Survey Lab & Staff Room' },
  { match: /material testing/, label: 'The Material Testing Lab (CG-01)', where: 'Civil Block, ground floor', floor: 'civil-g', room: 'CG-01 Material Testing Lab' },
  { match: /transportation( engineering)? lab/, label: 'The Transportation Lab (CG-09)', where: 'Civil Block, ground floor', floor: 'civil-g', room: 'CG-09 Transportation Engineering Lab' },
  { match: /environmental( engineering)? lab/, label: 'The Environmental Lab (CF-05)', where: 'Civil Block, first floor', floor: 'civil-1', room: 'CF-05 Environmental Engineering Lab' },
  { match: /geology lab/, label: 'The Geology Lab (CS-10)', where: 'Civil Block, second floor', floor: 'civil-2', room: 'CS-10 Geology Lab' },
  { match: /wellness (clinic|centre|center)|\bclinic\b/, label: 'The Wellness Clinic', where: 'MBA Block, ground floor', floor: 'mba-g', room: 'Wellness Clinic' },
  { match: /\bmba\b.*library|library.*\bmba\b/, label: 'The MBA Library', where: 'MBA Block, first floor', floor: 'mba-1', room: 'MBA Library' },
  { match: /\bmca\b.*library|library.*\bmca\b/, label: 'The MCA Department Library', where: 'MBA Block, third floor', floor: 'mba-3', room: 'MCA Department Library' },
  { match: /\b(mba|mca)\b.*exam (cell|office)|exam (cell|office).*\b(mba|mca)\b/, label: 'The MBA Block Exam Cell', where: 'MBA Block, third floor', floor: 'mba-3', room: 'Exam Cell' },
  { match: /\bmba\b.*(hod|dean)|(hod|dean).*\bmba\b|dean (of )?cse/, label: 'The Dean CSE & HOD MBA room', where: 'MBA Block, second floor', floor: 'mba-2', room: 'Dean CSE & HOD MBA' },
  { match: /\bmca\b|computer applications?|advanced programming lab/, label: 'The Advanced Programming Lab (MCA)', where: 'MBA Block, third floor', floor: 'mba-3', room: 'Advanced Programming Lab (MCA)' },
  { match: /principal/, label: "The Principal's Cabin (F-01)", where: 'Main Block, first floor', floor: 'main-1', room: "F-01 Principal's Cabin" },
  { match: /placement/, label: 'The Placement Cell (F-10)', where: 'Main Block, first floor', floor: 'main-1', room: 'F-10 Placement Cell' },
  { match: /admin|admission|office block|college office|\b(the|your|main) office$|^office\b/, label: 'The Administrative Office (F-02)', where: 'Main Block, first floor', floor: 'main-1', room: 'F-02 Administrative Office' },
  { match: /mini seminar/, label: 'The Mini Seminar Hall', where: 'Main Block, second floor', floor: 'main-2', room: 'Mini Seminar Hall' },
  { match: /seminar hall/, label: 'The Seminar Hall (F-32)', where: 'Main Block, first floor', floor: 'main-1', room: 'F-32 Seminar Hall' },
  { match: /\bi\.?t\.? (centre|center)\b/, label: 'The I.T. Centre (F-06)', where: 'Main Block, first floor', floor: 'main-1', room: 'F-06 I.T. Centre' },
  { match: /college store|stationery|\b(the|a) store\b/, label: 'The College Store (F-27)', where: 'Main Block, first floor', floor: 'main-1', room: 'F-27 College Store' },
  { match: /auditorium/, label: 'The Auditorium', where: 'Main Block, second floor', floor: 'main-2', room: 'Auditorium' },
  { match: /arise/, label: 'The ARISE Lab', where: 'Main Block, second floor', floor: 'main-2', room: 'ARISE Lab' },
  { match: /students'? council/, label: 'The Students Council room', where: 'Main Block, second floor', floor: 'main-2', room: 'Students Council' },
  { match: /ladies'? (toilet|washroom|restroom)|girls'? (toilet|washroom|restroom)/, label: "A ladies' washroom (F-24)", where: 'Main Block, first floor', floor: 'main-1', room: 'F-24 Toilet (Ladies)' },
  { match: /toilet|washroom|restroom|bathroom/, label: 'The washroom', say: "On the first floor of the Main Block there is a gents' washroom, F-31, and a ladies' washroom, F-24.", where: 'Main Block, first floor', floor: 'main-1', room: 'F-31 Toilet (Gents)' },
  { match: /exam (cell|office)/, label: 'The Exam Cell (CS-08)', where: 'Civil Block, second floor', floor: 'civil-2', room: 'CS-08 Exam Cell' },
  { match: /\bai\b.*(department|hod|office)|artificial intelligence|ai ?(&|and) ?ds|\baids\b/, label: 'The AI & DS Department (HOD)', where: 'Mech & AI Block, first floor', floor: 'abh-1', room: 'AI & DS Department (HOD)' },
  { match: /mechanical.*hod|hod.*mechanical/, label: 'The Mechanical HOD Room', where: 'Mech & AI Block, first floor', floor: 'abh-1', room: 'HOD Room Mechanical' },
  { match: /civil/, label: 'The Civil Block', where: 'across the campus', block: 'civil' },
  { match: /mechanical|mech block|ai block|abhinava/, label: 'The Mech & AI Block', where: 'Sri Abhinava Vidyatirtha Block', block: 'abh' },
  { match: /\bmba\b|business school/, label: 'The MBA Block', where: 'across the campus', block: 'mba' },
  { match: /cafeteria/, label: 'The Cafeteria', where: 'across the campus', block: 'caf' },
  { match: /canteen/, label: 'The Canteen', say: 'Our canteen is in the Corporate / Canteen Block, a separate building on our campus.', where: 'across the campus', block: 'canteen' },
  { match: /\bccf\b/, label: 'The CCF Block', where: 'across the campus', block: 'ccf' },
  { match: /main gate|\bgate\b|exit/, label: 'The Main Gate', where: 'across the campus', block: 'gate' },
  { match: /playground|\bground\b(?! floor)/, label: 'The Ground', where: 'across the campus', block: 'ground' },
];

// Phrasing that asks for a location, including common spoken Manglish.
export const WAYFINDING = /\b(where|how (do|can|to) (i |we )?(get to|go to|reach)|take me|way to|directions? to|route to|navigate|show me the way|can i find|find the|evide|engane pokum|vazhi)\b/;

export function findPlace(query) {
  return PLACES.find((p) => p.match.test(query)) || null;
}
