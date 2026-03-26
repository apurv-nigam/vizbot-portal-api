// ===== HIERARCHY GROUPS =====
// Groups are generic — their "level" label is computed from depth:
//   depth 0 (root children) = configurable label (default: "Group")
//   The client can name these anything: Circle/Zone/Cluster, Region/Area/Branch, etc.
// Sites can only be assigned to LEAF groups (groups with no children).
// Start empty — client builds their own hierarchy
const GROUPS = [];

// ===== SITES (all 26 from ZRC, all unassigned — client will organize them) =====
const SITES = [
  {id:1, name:"Narsala",code:"T-666",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Maharashtra",district:"Nagpur"},
  {id:2, name:"Chargaon",code:"T-727",group_id:null,type:"Indoor (ID)",status:"Active",tech:null,state:"Maharashtra",district:"Chandrapur"},
  {id:3, name:"Kukadsath",code:"T-612",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Maharashtra",district:"Chandrapur"},
  {id:4, name:"Bendera",code:"T-517",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Telangana",district:"Adilabad"},
  {id:5, name:"Adilpet",code:"T-343",group_id:null,type:"Indoor (ID)",status:"Active",tech:null,state:"Telangana",district:"Adilabad"},
  {id:6, name:"Kistampet",code:"T-187",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Telangana",district:"Siddipet"},
  {id:7, name:"Bheempalli",code:"T-116",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Telangana",district:"Karimnagar"},
  {id:8, name:"Saipet",code:"T-48",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Telangana",district:"Warangal"},
  {id:9, name:"Patel Gudem",code:"T-73",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Telangana",district:"Nalgonda"},
  {id:10,name:"Chautuppal",code:"T-203",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Telangana",district:"Yadadri Bhuvanagiri"},
  {id:11,name:"Manthati",code:"T-188",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Telangana",district:"Nagarkurnool"},
  {id:12,name:"Manchalakatta",code:"T-316",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Andhra Pradesh",district:"Kurnool"},
  {id:13,name:"Sasni",code:"T-236",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Hathras"},
  {id:14,name:"Sajeti",code:"T-25",group_id:null,type:"Indoor (ID)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Kanpur Dehat"},
  {id:15,name:"Angadpur",code:"T-149",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Kanpur Nagar"},
  {id:16,name:"Haiderpur",code:"T-116",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Kanpur Nagar"},
  {id:17,name:"Babarpur",code:"T-276",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Auraiya"},
  {id:18,name:"Doraon",code:"T-283",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Auraiya"},
  {id:19,name:"Jambhari",code:"T-502",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Mainpuri"},
  {id:20,name:"Bahuri",code:"T-401",group_id:null,type:"Indoor (ID)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Etawah"},
  {id:21,name:"Bareni",code:"T-150",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Etah"},
  {id:22,name:"Bakener",code:"T-674",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Kasganj"},
  {id:23,name:"Nangala Mavi",code:"T-573",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Agra"},
  {id:24,name:"Maharajpur Barari",code:"T-861",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Bulandshar"},
  {id:25,name:"Nizampur",code:"T-1036",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"Hapur"},
  {id:26,name:"Jehangirpur",code:"T-405",group_id:null,type:"Outdoor (OD)",status:"Active",tech:null,state:"Uttar Pradesh",district:"G.B Nagar"},
];

// ===== PROJECTS =====
const PROJECTS = [
  {id:"p1",name:"Monthly Tower PM",icon:"\u{1F4F6}",bg:"bg-green",type:"Form",tasks:14,desc:"Preventive maintenance checklist for telecom tower sites",jobs:18,overdue:3,
    taskList:[
      {name:"Overall Condition",icon:"\u{1F3D7}\uFE0F",fields:["Site Photo (image)","Vegetation (select)","Dry grass (select)","Waste material (select)","Diesel spillages (select)"]},
      {name:"Entry/Exit Log",icon:"\u{1F4D6}",fields:["Log Book Photo (image)","Entries check (select)"]},
      {name:"OD Bed",icon:"\u{1F9F1}",fields:["Photo (image)","Concrete (select)","Cracks (select)","Whitewash (select)","Steps (select)"]},
      {name:"DG Bed",icon:"\u{1F9F1}",fields:["Photo (image)","Concrete (select)","Cracks (select)","Whitewash (select)","Steps (select)","Cloth/oil (select)"]},
      {name:"Gate & Fencing",icon:"\u{1F6AA}",fields:["Photo (image)","Condition (select)","Lock (select)","Wall (select)","Wire (select)","Break-in (select)"]},
      {name:"SPS",icon:"\u26A1",fields:["Photo (image)","Cables (select)","MCBs (select)","R-Y (number)","R-B (number)","B-Y (number)","DG Input V (number)","Output V (number)","Frequency (number)","DG Hours (number)","Automation (select)","Display (select)"]},
      {name:"SMPS",icon:"\u{1F50B}",fields:["Photo (image)","Input V (number)","Controller (select)","Earthing (select)","Float V (number)","Boost V (number)","DG Start (number)","LLVD (number)","BLVD (number)"]},
      {name:"DC Output",icon:"\u{1F50C}",fields:["DC Voltage (number)","DC Current (number)"]},
      {name:"Rectifier Modules",icon:"\u{1F527}",fields:["Photo (image)","Module 1 SN (text)","Module 2 SN (text)","Module 3 SN (text)","Module 4 SN (text)"]},
      {name:"DG (Diesel Generator)",icon:"\u{1F3ED}",fields:["Photo (image)","Battery V (number)","Dynamo (select)","Oil Level (select)","Oil Colour (select)","Leakage (select)","V-Belt (select)","HMR (number)","Fuel (number)","Radiator (select)"]},
      {name:"Earth Pits",icon:"\u23DA",fields:["Photo (image)","PIT 1 (number)","PIT 2 (number)","PIT 3 (number)","Phase PIT 1 (number)","Phase PIT 2 (number)","Phase PIT 3 (number)"]},
      {name:"Aircon",icon:"\u2744\uFE0F",fields:["Photo (image)","Sensor (select)","Display (select)","AC1 (select)","AC2 (select)","Cooling (select)","Filters (select)"]},
      {name:"Electricity",icon:"\u{1F4A1}",fields:["Photo (image)","Meter KWH (number)","MCCB (select)","Voltage (select)","EB Hours (number)"]},
      {name:"Observations",icon:"\u{1F4DD}",fields:["Photo (image)","Notes (text)"]},
    ]},
  {id:"p2",name:"Quarterly Battery Check",icon:"\u{1F50B}",bg:"bg-blue",type:"Form",tasks:5,desc:"Battery health and replacement assessment",jobs:8,overdue:0,
    taskList:[
      {name:"Battery Bank",icon:"\u{1F50B}",fields:["Photo (image)","Bank V (number)","Cell V (text)","Gravity (number)","Level (select)"]},
      {name:"Charger Status",icon:"\u26A1",fields:["Photo (image)","Float V (number)","Boost V (number)","Current (number)"]},
      {name:"Physical Inspection",icon:"\u{1F50D}",fields:["Photo (image)","Corrosion (select)","Cables (select)","Rack (select)"]},
      {name:"Load Test",icon:"\u{1F4CA}",fields:["Reading (number)","Duration (number)","V Drop (number)"]},
      {name:"Recommendations",icon:"\u{1F4DD}",fields:["Replace (boolean)","Notes (text)","Photo (image)"]},
    ]},
  {id:"p3",name:"Emergency Inspection",icon:"\u{1F6A8}",bg:"bg-amber",type:"Form",tasks:3,desc:"Rapid damage assessment after weather events or outages",jobs:2,overdue:1,
    taskList:[
      {name:"Damage Assessment",icon:"\u26A0\uFE0F",fields:["Photo 1 (image)","Photo 2 (image)","Severity (select)","Type (multi_select)","Description (text)"]},
      {name:"Service Impact",icon:"\u{1F4E1}",fields:["Status (select)","Downtime hrs (number)","Equipment (text)"]},
      {name:"Immediate Actions",icon:"\u{1F527}",fields:["Photo (image)","Actions taken (text)","Parts needed (text)","Escalation (boolean)"]},
    ]},
];

// ===== JOBS =====
const JOBS = [
  {id:"j1",title:"Narsala (T-666) \u2014 Mar 2026",site:"Narsala",siteCode:"T-666",project:"Monthly Tower PM",assignee:"Amit Kumar",status:"pending",due:"2026-03-15",overdue:true},
  {id:"j2",title:"Chargaon (T-727) \u2014 Mar 2026",site:"Chargaon",siteCode:"T-727",project:"Monthly Tower PM",assignee:"Suresh Yadav",status:"pending",due:"2026-03-16",overdue:true},
  {id:"j3",title:"Kukadsath (T-612) \u2014 Mar 2026",site:"Kukadsath",siteCode:"T-612",project:"Monthly Tower PM",assignee:"Vikram Singh",status:"in_progress",due:"2026-03-25"},
  {id:"j4",title:"Saipet (T-48) \u2014 Mar 2026",site:"Saipet",siteCode:"T-48",project:"Monthly Tower PM",assignee:"Ravi Kumar",status:"submitted",due:"2026-03-20"},
  {id:"j5",title:"Chautuppal (T-203) \u2014 Mar 2026",site:"Chautuppal",siteCode:"T-203",project:"Monthly Tower PM",assignee:"Vikram Singh",status:"submitted",due:"2026-03-22"},
  {id:"j6",title:"Bendera (T-517) \u2014 Q1 2026",site:"Bendera",siteCode:"T-517",project:"Quarterly Battery Check",assignee:"Ankit Reddy",status:"submitted",due:"2026-03-31"},
  {id:"j7",title:"Kistampet (T-187) \u2014 Mar 2026",site:"Kistampet",siteCode:"T-187",project:"Monthly Tower PM",assignee:"Mohammed Faisal",status:"in_progress",due:"2026-03-28",rework:true,reworkComments:{"DG":"Photos are blurry, please retake","Earth Pits":"Values seem too low, verify measurement"}},
  {id:"j8",title:"Adilpet (T-343) \u2014 Mar 2026",site:"Adilpet",siteCode:"T-343",project:"Monthly Tower PM",assignee:"Srinivas Rao",status:"reviewed",due:"2026-03-10"},
  {id:"j9",title:"Bheempalli (T-116) \u2014 Mar 2026",site:"Bheempalli",siteCode:"T-116",project:"Monthly Tower PM",assignee:"Kiran Patil",status:"reviewed",due:"2026-03-12"},
  {id:"j10",title:"Patel Gudem (T-73) \u2014 Q1 2026",site:"Patel Gudem",siteCode:"T-73",project:"Quarterly Battery Check",assignee:"Rajesh Thakur",status:"reviewed",due:"2026-03-15"},
  {id:"j11",title:"Manthati (T-188) \u2014 Mar 2026",site:"Manthati",siteCode:"T-188",project:"Monthly Tower PM",assignee:"Sunil Sharma",status:"pending",due:"2026-03-30"},
  {id:"j12",title:"Angadpur (T-149) \u2014 Emergency",site:"Angadpur",siteCode:"T-149",project:"Emergency Inspection",assignee:"Rohit Verma",status:"submitted",due:"2026-03-18"},
  {id:"j13",title:"Sasni (T-236) \u2014 Emergency",site:"Sasni",siteCode:"T-236",project:"Emergency Inspection",assignee:"Deepak Gupta",status:"pending",due:"2026-03-17",overdue:true},
];

// ===== HELPERS =====

// Configurable level names — client can customize these
const LEVEL_NAMES = ["Circle", "Zone", "Cluster"];
// Colors per depth
const LEVEL_COLORS = [
  {bg:"#FEF3C7",text:"#92400E",css:"level-circle"},   // depth 0
  {bg:"#DBEAFE",text:"#1E40AF",css:"level-zone"},      // depth 1
  {bg:"#DCFCE7",text:"#166534",css:"level-cluster"},    // depth 2
];

function getGroup(id) { return GROUPS.find(g => g.id === id); }
function getChildren(pid) { return GROUPS.filter(g => g.parent_id === pid); }
function getDescendantIds(gid) {
  let ids = [gid];
  GROUPS.filter(g => g.parent_id === gid).forEach(c => { ids = ids.concat(getDescendantIds(c.id)); });
  return ids;
}
function getSitesUnder(gid) { return SITES.filter(s => getDescendantIds(gid).includes(s.group_id)); }
function getSitesInGroup(gid) { return SITES.filter(s => s.group_id === gid); }
function getBreadcrumbPath(gid) {
  const trail = [];
  let c = getGroup(gid);
  while (c) { trail.unshift(c); c = c.parent_id ? getGroup(c.parent_id) : null; }
  return trail;
}

// Compute depth of a group (0 = root-level, 1 = one level down, etc.)
function getGroupDepth(g) {
  let depth = 0;
  let cur = g;
  while (cur.parent_id) { depth++; cur = getGroup(cur.parent_id); }
  return depth;
}

// Is this a leaf group? (no children — sites can be assigned here)
function isLeafGroup(gid) { return getChildren(gid).length === 0; }

// Get all leaf groups (where sites can be assigned)
function getAllLeafGroups() { return GROUPS.filter(g => isLeafGroup(g.id)); }

// Get label for a group based on its depth
function getGroupLabel(g) {
  const depth = getGroupDepth(g);
  return LEVEL_NAMES[depth] || "Group";
}

// Get label for children of current group
function getChildLabel(g) {
  if (!g) return LEVEL_NAMES[0] || "Group";
  const depth = getGroupDepth(g);
  return LEVEL_NAMES[depth + 1] || "Sub-group";
}

function levelBadgeClass(g) {
  const depth = getGroupDepth(g);
  return (LEVEL_COLORS[depth] || LEVEL_COLORS[LEVEL_COLORS.length - 1]).css;
}

function statusBadgeClass(s) { return "status-" + s.toLowerCase(); }
function getUnassignedSites() { return SITES.filter(s => !s.group_id); }

// Get valid parent groups for moving a group (excludes self, descendants, and current parent)
function getValidParents(gid) {
  const descendantIds = getDescendantIds(gid);
  const g = getGroup(gid);
  return GROUPS.filter(p => !descendantIds.includes(p.id) && p.id !== g.parent_id);
}

function avatarColor(g) {
  const depth = typeof g === "object" ? getGroupDepth(g) : 0;
  const c = LEVEL_COLORS[depth] || LEVEL_COLORS[LEVEL_COLORS.length - 1];
  return "background:" + c.bg + ";color:" + c.text;
}
