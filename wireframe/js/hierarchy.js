// ===== HIERARCHY PAGE =====

function renderHierarchy(container, topBar, bulkBar) {
  const cg = currentGroup();
  const cgId = currentGroupId();
  const children = getChildren(cgId);
  const allSites = cgId ? getSitesUnder(cgId) : SITES;
  const isLeaf = cg && isLeafGroup(cgId);
  const directSites = isLeaf ? getSitesInGroup(cgId) : allSites;
  const bc = cgId ? getBreadcrumbPath(cgId) : [];
  const childLabel = cg ? getChildLabel(cg) : LEVEL_NAMES[0] || "Group";
  const hasChildren = children.length > 0;
  const filtered = siteSearch
    ? directSites.filter(s => s.name.toLowerCase().includes(siteSearch.toLowerCase()) || s.code.toLowerCase().includes(siteSearch.toLowerCase()))
    : directSites;

  // Top bar with breadcrumbs
  topBar.innerHTML = `
    <div class="breadcrumb">
      ${drillPath.length ? `<span style="cursor:pointer;display:flex;padding:4px 6px;border-radius:6px;color:var(--text-secondary)" onclick="drillBack()">${SVG.back}</span>` : ''}
      <span class="breadcrumb-item ${!drillPath.length ? 'current' : ''}" onclick="drillHome()">All Groups</span>
      ${bc.map((g, i) => `<span class="breadcrumb-sep">/</span><span class="breadcrumb-item ${i === bc.length - 1 ? 'current' : ''}" onclick="drillTo(${i})">${g.name}</span>`).join("")}
    </div>
    <div class="top-actions">
      ${cg ? `<button class="btn btn-outline" onclick="selectGroupSettings('${cg.id}')">Settings</button>` : ''}
      <button class="btn btn-primary" onclick="openCreateGroupModal()">+ Add Group</button>
    </div>`;

  // Bulk bar
  if (selectedSites.length) {
    bulkBar.classList.remove("hidden");
    bulkBar.innerHTML = `<span>${selectedSites.length} site${selectedSites.length > 1 ? 's' : ''} selected</span>
      <div style="flex:1"></div>
      <button class="btn" onclick="openMoveToGroupModal()">Move to Group</button>
      <button class="btn" onclick="openModal('assign-modal')">Assign Technician</button>
      <button class="btn" onclick="clearSiteSelection()">Clear</button>`;
  }

  // Main content
  let html = '<div class="main-inner">';

  // Stats row when drilled in
  if (cgId) {
    const active = allSites.filter(s => s.status === "Active").length;
    const maint = allSites.filter(s => s.status === "Maintenance").length;
    const noTech = allSites.filter(s => !s.tech).length;
    html += `<div class="metrics-grid">
      <div class="metric-card"><div class="metric-label">Total Sites</div><div class="metric-value" style="color:var(--primary)">${allSites.length}</div></div>
      <div class="metric-card"><div class="metric-label">Active</div><div class="metric-value" style="color:#22c55e">${active}</div></div>
      <div class="metric-card"><div class="metric-label">Maintenance</div><div class="metric-value" style="color:var(--warning)">${maint}</div></div>
      <div class="metric-card"><div class="metric-label">No Technician</div><div class="metric-value" style="color:var(--danger)">${noTech}</div></div>
    </div>`;
  }

  // Empty state — no groups yet
  const groups = cgId ? children : getChildren(null);
  if (!cgId && !groups.length) {
    html += `<div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-lg);padding:40px;text-align:center;margin-bottom:24px">
      <div style="font-size:32px;margin-bottom:12px">📂</div>
      <div style="font-size:16px;font-weight:600;margin-bottom:6px">No groups yet</div>
      <div style="font-size:13px;color:var(--text-secondary);margin-bottom:16px;max-width:400px;margin-left:auto;margin-right:auto">
        Create your first group to start organizing your ${SITES.length} sites. You can create a simple flat group or build a hierarchy later — it's up to you.
      </div>
      <button class="btn btn-primary" onclick="openCreateGroupModal()">+ Create First Group</button>
    </div>`;
  }

  if (groups.length) {
    const label = getGroupLabel(groups[0]);
    html += `<div class="section-header"><div class="section-title">${label}s (${groups.length})</div></div>`;
    html += `<div class="grid-cards" style="margin-bottom:24px">`;
    groups.forEach(g => {
      const sites = getSitesUnder(g.id);
      const active = sites.filter(s => s.status === "Active").length;
      const kids = getChildren(g.id);
      const gLabel = getGroupLabel(g);
      const nextLabel = getChildLabel(g);
      html += `<div class="group-card" onclick="drillInto('${g.id}')">
        <div class="group-card-header">
          <span class="level-badge ${levelBadgeClass(g)}">${gLabel}</span>
          <span style="color:var(--text-tertiary);display:flex">${SVG.chevron}</span>
        </div>
        <div class="group-name">${g.name}</div>
        <div class="group-manager">
          <span class="avatar-xs" style="${avatarColor(g)}">${g.manager[0]}</span>
          ${g.manager}
        </div>
        <div class="group-stats">
          <div><div class="group-stat-val" style="color:var(--primary)">${sites.length}</div><div class="group-stat-lbl">Sites</div></div>
          <div><div class="group-stat-val" style="color:#22c55e">${active}</div><div class="group-stat-lbl">Active</div></div>
          ${kids.length ? `<div><div class="group-stat-val">${kids.length}</div><div class="group-stat-lbl">${nextLabel}s</div></div>` : ''}
        </div>
      </div>`;
    });
    html += '</div>';
  }

  // Sites table (show when leaf group, or when drilled in and sites exist)
  if (isLeaf || (cgId && allSites.length > 0)) {
    const showGroup = !isLeaf;
    html += `<div class="section-header">
      <div class="section-title">Sites${cg ? ' in ' + cg.name : ''} (${filtered.length})</div>
      <div style="display:flex;gap:8px">
        <input type="text" class="search-input" placeholder="Search sites..." value="${siteSearch}" oninput="siteSearch=this.value;renderAll();">
      </div>
    </div>`;
    html += `<div class="table-container"><table>
      <thead><tr><th style="width:36px"></th><th>Site</th>${showGroup ? '<th>Group</th>' : ''}<th>Technician</th><th>Type</th><th>Status</th></tr></thead>
      <tbody>`;
    filtered.forEach(s => {
      const sel = selectedSites.includes(s.id);
      const grp = s.group_id ? getGroup(s.group_id) : null;
      html += `<tr class="${sel ? 'selected' : ''}" onclick="selectSite(${s.id})">
        <td><div class="checkbox ${sel ? 'checked' : ''}" onclick="toggleSiteSelect(${s.id},event)">${sel ? SVG.check : ''}</div></td>
        <td><div style="font-weight:600">${s.name}</div><div class="font-mono" style="color:var(--text-tertiary);font-size:11px">${s.code}</div></td>
        ${showGroup ? `<td style="font-size:12px;color:var(--text-secondary)">${grp ? grp.name : '<span style="color:var(--warning)">Unassigned</span>'}</td>` : ''}
        <td style="font-size:12px;color:var(--text-secondary)">${s.tech || '<span style="color:var(--text-tertiary)">Unassigned</span>'}</td>
        <td style="font-size:12px;color:var(--text-secondary)">${s.type}</td>
        <td><span class="status ${statusBadgeClass(s.status)}">${s.status}</span></td>
      </tr>`;
    });
    if (!filtered.length) html += '<tr><td colspan="6" style="text-align:center;color:var(--text-tertiary);padding:32px">No sites found</td></tr>';
    html += '</tbody></table></div>';
  }

  // Root level — summary stats
  if (!cgId) {
    const unassigned = getUnassignedSites();
    const assigned = SITES.filter(s => s.group_id);
    html += `<div class="metrics-grid" style="margin-bottom:20px">
      <div class="metric-card"><div class="metric-label">Total Sites</div><div class="metric-value" style="color:var(--primary)">${SITES.length}</div></div>
      <div class="metric-card"><div class="metric-label">Assigned</div><div class="metric-value" style="color:#22c55e">${assigned.length}</div></div>
      <div class="metric-card"><div class="metric-label">Unassigned</div><div class="metric-value" style="color:${unassigned.length ? 'var(--danger)' : 'var(--text-secondary)'}">${unassigned.length}</div></div>
      <div class="metric-card"><div class="metric-label">Groups</div><div class="metric-value">${GROUPS.length}</div></div>
    </div>`;
    if (unassigned.length) {
      html += `<div style="background:var(--warning-light);border:1px solid #F5D89A;border-radius:8px;padding:12px 16px;margin-bottom:20px;display:flex;align-items:center;justify-content:space-between">
        <div style="font-size:13px;color:var(--warning-text)"><strong>${unassigned.length} site${unassigned.length > 1 ? 's' : ''}</strong> not assigned to any group</div>
        <button class="btn btn-sm btn-warning" onclick="navigate('sites')">View in Sites</button>
      </div>`;
    }
  }

  html += '</div>';
  container.innerHTML = html;
}

// ===== DETAIL PANEL =====

function renderDetailPanel(panel) {
  if (!selectedSiteObj && !selectedGroupObj) { panel.classList.remove("open"); return; }
  panel.classList.add("open");

  if (selectedSiteObj) {
    const s = selectedSiteObj;
    const grp = s.group_id ? getGroup(s.group_id) : null;
    const bc = s.group_id ? getBreadcrumbPath(s.group_id) : [];
    const siteJobs = JOBS.filter(j => j.site === s.name || j.siteCode === s.code);

    panel.innerHTML = `
      <div class="dp-header">
        <div style="display:flex;justify-content:space-between">
          <div><div class="dp-title">${s.name}</div><div class="dp-subtitle">${s.code} &middot; ${s.state ? s.state + ', ' + s.district + ' &middot; ' : ''}${s.type}</div></div>
          <span class="dp-close" onclick="closeDetailPanel()">&times;</span>
        </div>
        <div style="margin-top:8px"><span class="status ${statusBadgeClass(s.status)}">${s.status}</span></div>
      </div>
      ${s.group_id ? `<div class="dp-section">
        <div class="dp-section-label">Hierarchy</div>
        <div class="dp-breadcrumb">
          ${bc.map((g, i) => `<a onclick="drillInto('${g.id}');closeDetailPanel()">${g.name}</a>${i < bc.length - 1 ? '<span> / </span>' : ''}`).join("")}
        </div>
      </div>
      <div class="dp-section">
        <div class="dp-section-label">Group Manager</div>
        <div class="person-card">
          <span class="avatar-xs" style="${avatarColor(grp)}">${grp?.manager?.[0] || '?'}</span>
          <div><div class="person-name">${grp?.manager || 'None'}</div><div class="person-role">${grp?.name || ''}</div></div>
        </div>
      </div>` : `<div class="dp-section">
        <div style="background:var(--warning-light);border-radius:8px;padding:10px 12px">
          <div style="font-size:12px;font-weight:600;color:var(--warning-text)">Not assigned to any group</div>
          <div style="font-size:11px;color:var(--warning-text);opacity:0.8;margin-top:4px">Assign this site to a leaf group to include it in the hierarchy</div>
          <button class="btn btn-sm btn-warning" style="margin-top:8px" onclick="selectedSites=[${s.id}];openMoveToGroupModal()">Assign to Group</button>
        </div>
      </div>`}
      <div class="dp-section">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <div class="dp-section-label" style="margin:0">Technician</div>
          <span style="font-size:11px;color:var(--primary);cursor:pointer;font-weight:500">Change</span>
        </div>
        ${s.tech
          ? `<div class="person-card"><span class="avatar-xs" style="background:var(--primary-light);color:var(--primary-text)">${s.tech[0]}</span><div><div class="person-name">${s.tech}</div><div class="person-role">Field Technician</div></div></div>`
          : '<div style="font-size:12px;color:var(--text-tertiary);padding:8px">No technician assigned</div>'}
      </div>
      ${siteJobs.length ? `<div class="dp-section">
        <div class="dp-section-label">Recent Jobs</div>
        ${siteJobs.slice(0, 3).map(j => `<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid var(--bg)">
          <div><div style="font-size:12px;font-weight:500">${j.project}</div><div style="font-size:10px;color:var(--text-tertiary)">${j.due}</div></div>
          <span class="status ${j.overdue ? 'status-overdue' : 'status-' + j.status}" style="font-size:10px;padding:2px 6px">${j.overdue ? 'Overdue' : j.status.replace('_', ' ')}</span>
        </div>`).join("")}
      </div>` : ''}`;
  }

  if (selectedGroupObj) {
    const g = selectedGroupObj;
    const kids = getChildren(g.id);
    const gLabel = getGroupLabel(g);
    const nextLabel = kids.length ? getGroupLabel(kids[0]) : null;
    const sitesCount = getSitesUnder(g.id).length;
    const directSites = getSitesInGroup(g.id);
    const leaf = isLeafGroup(g.id);

    panel.innerHTML = `
      <div class="dp-header">
        <div style="display:flex;justify-content:space-between">
          <div>
            <div class="dp-subtitle">${gLabel} Settings</div>
            <div class="dp-title">${g.name}</div>
          </div>
          <span class="dp-close" onclick="closeDetailPanel()">&times;</span>
        </div>
      </div>
      <div class="dp-section">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <div class="dp-section-label" style="margin:0">Manager</div>
          <span style="font-size:11px;color:var(--primary);cursor:pointer;font-weight:500">Change</span>
        </div>
        <div class="person-card">
          <span class="avatar-xs" style="${avatarColor(g)}">${g.manager[0]}</span>
          <div><div class="person-name">${g.manager}</div><div class="person-role">Manages ${sitesCount} sites${kids.length ? ', ' + kids.length + ' sub-groups' : ''}</div></div>
        </div>
      </div>
      ${kids.length ? `<div class="dp-section">
        <div class="dp-section-label">${nextLabel}s</div>
        ${kids.map(k => `<div class="dp-child" onclick="drillInto('${k.id}');closeDetailPanel()">
          <div><div style="font-weight:600">${k.name}</div><div style="font-size:10px;color:var(--text-tertiary)">${k.manager}</div></div>
          <div style="display:flex;align-items:center;gap:6px"><span style="font-size:12px;font-weight:600;color:var(--text-secondary)">${getSitesUnder(k.id).length}</span>${SVG.chevron}</div>
        </div>`).join("")}
      </div>` : ''}
      ${leaf ? `<div class="dp-section">
        <div class="dp-section-label">Direct Sites (${directSites.length})</div>
        <div style="font-size:11px;color:var(--text-tertiary);margin-bottom:6px">This is a leaf group &mdash; sites can be assigned directly here</div>
        ${directSites.length ? directSites.slice(0, 5).map(s => `<div style="display:flex;justify-content:space-between;padding:5px 0;font-size:12px;border-bottom:1px solid var(--bg)">
          <span style="font-weight:500">${s.name}</span><span style="color:var(--text-tertiary)">${s.code}</span>
        </div>`).join("") : '<div style="font-size:12px;color:var(--text-tertiary)">No sites assigned yet</div>'}
      </div>` : `<div class="dp-section">
        <div style="font-size:11px;color:var(--info-text);background:var(--info-light);padding:8px 10px;border-radius:6px">This group has sub-groups. Sites can only be assigned to leaf groups (groups with no sub-groups).</div>
      </div>`}
      <div class="dp-section">
        <div class="dp-section-label">Organize</div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button class="btn btn-sm btn-outline" onclick="openMoveGroupModal('${g.id}')">Move under...</button>
          ${g.parent_id ? `<button class="btn btn-sm btn-outline" onclick="moveGroupToRoot('${g.id}')">Make root level</button>` : ''}
        </div>
        ${g.parent_id ? `<div style="font-size:11px;color:var(--text-tertiary);margin-top:6px">Currently under: ${getGroup(g.parent_id).name}</div>` : '<div style="font-size:11px;color:var(--text-tertiary);margin-top:6px">Currently at root level</div>'}
      </div>
      <div class="dp-section">
        <div class="dp-section-label" style="color:var(--danger)">Danger Zone</div>
        <button class="btn btn-danger btn-sm" onclick="showToast('${gLabel} deleted')">Delete ${gLabel}</button>
      </div>`;
  }
}

// ===== CREATE GROUP MODAL =====
function openCreateGroupModal() {
  const cg = currentGroup();
  document.getElementById("create-group-title").textContent = cg ? "Add Sub-group under " + cg.name : "Add Group";
  document.getElementById("create-group-name").value = "";
  document.getElementById("create-group-name").placeholder = "e.g., Telangana, UP West, Maharashtra...";
  if (cg) {
    document.getElementById("create-group-parent-row").classList.remove("hidden");
    document.getElementById("create-group-parent").value = cg.name + " (" + getGroupLabel(cg) + ")";
  } else {
    document.getElementById("create-group-parent-row").classList.add("hidden");
  }
  openModal("create-group-modal");
}

function handleCreateGroup() {
  const name = document.getElementById("create-group-name").value.trim();
  if (!name) return;
  const cg = currentGroup();
  const manager = document.getElementById("create-group-manager").value || "Unassigned";
  GROUPS.push({ id: "g_" + Date.now(), name, parent_id: cg?.id || null, manager });
  closeModal("create-group-modal");
  showToast("Group '" + name + "' created");
  renderAll();
}

// ===== MOVE TO GROUP (leaf groups only) =====
function openMoveToGroupModal() {
  const sel = document.getElementById("move-cluster-target");
  const leafGroups = getAllLeafGroups();
  sel.innerHTML = '<option value="">Select a leaf group...</option>' +
    leafGroups.map(g => {
      const bc = getBreadcrumbPath(g.id).map(x => x.name).join(" > ");
      return `<option value="${g.id}">${g.name} (${bc})</option>`;
    }).join("");
  document.getElementById("move-cluster-preview").innerHTML =
    `<strong>${selectedSites.length}</strong> site${selectedSites.length > 1 ? 's' : ''} will be moved to the selected leaf group`;
  openModal("move-to-cluster-modal");
}

function handleMoveToCluster() {
  const targetId = document.getElementById("move-cluster-target").value;
  if (!targetId) return;
  const target = getGroup(targetId);
  selectedSites.forEach(siteId => {
    const site = SITES.find(s => s.id === siteId);
    if (site) site.group_id = targetId;
  });
  closeModal("move-to-cluster-modal");
  showToast(selectedSites.length + " site" + (selectedSites.length > 1 ? "s" : "") + " moved to " + target.name);
  selectedSites = [];
  renderAll();
}

// ===== MOVE GROUP UNDER ANOTHER GROUP =====
let movingGroupId = null;

function openMoveGroupModal(gid) {
  movingGroupId = gid;
  const g = getGroup(gid);
  const validParents = getValidParents(gid);

  const sel = document.getElementById("move-group-target");
  sel.innerHTML = '<option value="">Select a parent group...</option>' +
    validParents.map(p => {
      const bc = getBreadcrumbPath(p.id).map(x => x.name).join(" > ");
      return `<option value="${p.id}">${p.name} (${bc})</option>`;
    }).join("");

  document.getElementById("move-group-name").textContent = g.name;
  const sitesInGroup = getSitesUnder(gid);
  let warning = "";
  if (sitesInGroup.length > 0) {
    // Check if target would become non-leaf with sites
    warning = "This group and its " + sitesInGroup.length + " site(s) will move under the selected parent.";
  }
  document.getElementById("move-group-info").textContent = warning || "Choose where to place this group in the hierarchy.";

  openModal("move-group-modal");
}

function handleMoveGroup() {
  const targetId = document.getElementById("move-group-target").value;
  if (!targetId || !movingGroupId) return;
  const g = getGroup(movingGroupId);
  const target = getGroup(targetId);

  // Check: if target is a leaf with sites, those sites need to stay — moving a group under it makes it non-leaf
  const targetDirectSites = getSitesInGroup(targetId);
  if (targetDirectSites.length > 0) {
    if (!confirm(target.name + " has " + targetDirectSites.length + " site(s) assigned directly. Moving a group under it will make it a non-leaf, and those sites will become unassigned. Continue?")) {
      return;
    }
    // Unassign sites from target since it's becoming non-leaf
    targetDirectSites.forEach(s => { s.group_id = null; });
  }

  g.parent_id = targetId;
  closeModal("move-group-modal");
  closeDetailPanel();
  showToast(g.name + " moved under " + target.name);
  renderAll();
}

function moveGroupToRoot(gid) {
  const g = getGroup(gid);
  g.parent_id = null;
  closeDetailPanel();
  showToast(g.name + " moved to root level");
  renderAll();
}
