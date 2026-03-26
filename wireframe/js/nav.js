// ===== STATE =====
let currentPage = "hierarchy";
let drillPath = [];
let expandedTree = {};
let selectedSites = [];
let selectedSiteObj = null;
let selectedGroupObj = null;
let siteSearch = "";

// ===== TOAST =====
function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2500);
}

// ===== MODAL =====
function openModal(id) { document.getElementById(id).classList.add("active"); }
function closeModal(id) { document.getElementById(id).classList.remove("active"); }
document.addEventListener("click", e => {
  if (e.target.classList.contains("modal-overlay")) e.target.classList.remove("active");
});

// ===== NAV =====
const SVG = {
  dashboard: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>',
  hierarchy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="8.5" y="14" width="7" height="7" rx="1.5"/><line x1="6.5" y1="10" x2="6.5" y2="12.5"/><line x1="17.5" y1="10" x2="17.5" y2="12.5"/><line x1="6.5" y1="12.5" x2="17.5" y2="12.5"/><line x1="12" y1="12.5" x2="12" y2="14"/></svg>',
  projects: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z"/></svg>',
  jobs: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 7V5a2 2 0 00-2-2h-4a2 2 0 00-2 2v2"/></svg>',
  chevron: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="9 18 15 12 9 6"/></svg>',
  back: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 12H5M12 19l-7-7 7-7"/></svg>',
  folder: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z"/></svg>',
  check: '<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3"><polyline points="20 6 9 17 4 12"/></svg>',
};

function navigate(page) {
  currentPage = page;
  drillPath = [];
  selectedSiteObj = null;
  selectedGroupObj = null;
  selectedSites = [];
  siteSearch = "";
  renderAll();
}

function renderSidebarNav() {
  const unassignedCount = getUnassignedSites().length;

  let html = '';

  // Dashboard
  html += `<div class="nav-item ${currentPage === 'dashboard' ? 'active' : ''}" onclick="navigate('dashboard')">
    ${SVG.dashboard} Dashboard
  </div>`;

  // Sites section label
  html += `<div style="padding:12px 12px 4px;font-size:10px;font-weight:600;color:var(--text-tertiary);letter-spacing:0.5px;text-transform:uppercase">Sites</div>`;

  html += `<div class="nav-item ${currentPage === 'sites' ? 'active' : ''}" onclick="navigate('sites')">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" style="width:16px;height:16px"><circle cx="12" cy="10" r="3"/><path d="M12 21.7C17.3 17 20 13 20 10a8 8 0 10-16 0c0 3 2.7 7 8 11.7z"/></svg>
    All Sites <span class="nav-badge badge-info">${SITES.length}</span>
  </div>`;

  const rootGroups = getChildren(null);
  if (rootGroups.length) {
    html += buildNavTree(null, 0);
  }

  if (unassignedCount > 0) {
    html += `<div class="nav-item ${currentPage === 'sites-unassigned' ? 'active' : ''}" onclick="navigate('sites-unassigned')" style="padding-left:32px;font-size:12px;gap:5px">
      <span style="width:12px;display:inline-block"></span>
      Unassigned <span class="nav-badge badge-danger">${unassignedCount}</span>
    </div>`;
  }

  // Work section label
  html += `<div style="padding:12px 12px 4px;font-size:10px;font-weight:600;color:var(--text-tertiary);letter-spacing:0.5px;text-transform:uppercase">Work</div>`;

  html += `<div class="nav-item ${currentPage === 'projects' ? 'active' : ''}" onclick="navigate('projects')">
    ${SVG.projects} Workflows <span class="nav-badge badge-info">3</span>
  </div>`;

  html += `<div class="nav-item ${currentPage === 'jobs' ? 'active' : ''}" onclick="navigate('jobs')">
    ${SVG.jobs} Jobs <span class="nav-badge badge-danger">3</span>
  </div>`;

  document.getElementById("sidebar-nav").innerHTML = html;
}

function buildNavTree(pid, depth) {
  const kids = getChildren(pid);
  if (!kids.length) return "";
  let out = "";
  for (const g of kids) {
    const hasKids = getChildren(g.id).length > 0;
    const count = getSitesUnder(g.id).length;
    const isActive = currentPage === "hierarchy" && drillPath[drillPath.length - 1] === g.id;
    const isExpanded = expandedTree[g.id];
    const pl = 32 + depth * 20;
    const chevron = hasKids
      ? '<span class="tree-chevron ' + (isExpanded ? 'expanded' : '') + '" onclick="event.stopPropagation();toggleTree(\'' + g.id + '\')">' + SVG.chevron + '</span>'
      : '<span style="width:12px;display:inline-block"></span>';
    out += '<div class="nav-item ' + (isActive ? 'active' : '') + '" style="padding-left:' + pl + 'px;font-size:12px;gap:5px" onclick="drillInto(\'' + g.id + '\')">'
      + chevron
      + '<span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + g.name + '</span>'
      + '<span style="font-size:10px;color:var(--text-tertiary);font-weight:400">' + count + '</span>'
      + '</div>';
    if (isExpanded) out += buildNavTree(g.id, depth + 1);
  }
  return out;
}

// ===== TREE =====
function toggleTree(id) {
  expandedTree[id] = !expandedTree[id];
  renderAll();
}

// ===== DRILL NAVIGATION =====
function drillInto(gid) {
  currentPage = "hierarchy";
  // Build correct path from root to this group
  drillPath = getBreadcrumbPath(gid).map(g => g.id);
  // Auto-expand tree parents
  drillPath.forEach(id => { expandedTree[id] = true; });
  selectedSiteObj = null;
  selectedGroupObj = null;
  selectedSites = [];
  siteSearch = "";
  renderAll();
}

function drillBack() {
  drillPath.pop();
  selectedSiteObj = null;
  selectedGroupObj = null;
  renderAll();
}

function drillHome() {
  drillPath = [];
  selectedSiteObj = null;
  selectedGroupObj = null;
  renderAll();
}

function drillTo(index) {
  drillPath = drillPath.slice(0, index + 1);
  selectedSiteObj = null;
  selectedGroupObj = null;
  renderAll();
}

function currentGroupId() { return drillPath.length ? drillPath[drillPath.length - 1] : null; }
function currentGroup() { const id = currentGroupId(); return id ? getGroup(id) : null; }

// ===== SITE SELECTION =====
function toggleSiteSelect(id, e) {
  e.stopPropagation();
  const i = selectedSites.indexOf(id);
  if (i >= 0) selectedSites.splice(i, 1); else selectedSites.push(id);
  renderAll();
}
function clearSiteSelection() { selectedSites = []; renderAll(); }

function selectSite(siteId) {
  selectedSiteObj = SITES.find(s => s.id === siteId);
  selectedGroupObj = null;
  renderAll();
}
function selectGroupSettings(gid) {
  selectedGroupObj = getGroup(gid);
  selectedSiteObj = null;
  renderAll();
}
function closeDetailPanel() {
  selectedSiteObj = null;
  selectedGroupObj = null;
  renderAll();
}

// ===== MAIN RENDER =====
function renderAll() {
  renderSidebarNav();

  const mainScroll = document.getElementById("main-scroll");
  const topBar = document.getElementById("top-bar");
  const bulkBar = document.getElementById("bulk-bar");
  const detailPanel = document.getElementById("detail-panel");

  // Hide bulk bar by default
  bulkBar.classList.add("hidden");

  switch (currentPage) {
    case "dashboard": renderDashboard(mainScroll, topBar); detailPanel.classList.remove("open"); break;
    case "hierarchy": renderHierarchy(mainScroll, topBar, bulkBar); renderDetailPanel(detailPanel); break;
    case "sites": sitesAssignFilter = ""; renderSitesPage(mainScroll, topBar, bulkBar); renderSiteDetailPanel(detailPanel); break;
    case "sites-unassigned": sitesAssignFilter = "unassigned"; renderSitesPage(mainScroll, topBar, bulkBar); renderSiteDetailPanel(detailPanel); break;
    case "projects": renderProjects(mainScroll, topBar); detailPanel.classList.remove("open"); break;
    case "jobs": renderJobs(mainScroll, topBar); detailPanel.classList.remove("open"); break;
  }

  // Scroll to top
  mainScroll.scrollTop = 0;
}

// Init
document.addEventListener("DOMContentLoaded", () => renderAll());
