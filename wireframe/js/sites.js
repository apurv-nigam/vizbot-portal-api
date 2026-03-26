// ===== SITES PAGE =====
let sitesPageSearch = "";
let sitesStateFilter = "";
let sitesAssignFilter = "";  // "all", "unassigned", "assigned"
let selectedSiteForDetail = null;

function renderSitesPage(container, topBar, bulkBar) {
  const unassigned = getUnassignedSites();

  topBar.innerHTML = `<div>
      <div style="font-size:18px;font-weight:600">Sites</div>
      <div style="font-size:12px;color:var(--text-secondary)">${SITES.length} sites &middot; ${unassigned.length} unassigned</div>
    </div>
    <div class="top-actions">
      <button class="btn btn-outline">Import CSV</button>
      <button class="btn btn-primary">+ Add Site</button>
    </div>`;

  // Bulk bar
  if (selectedSites.length) {
    bulkBar.classList.remove("hidden");
    bulkBar.innerHTML = `<span>${selectedSites.length} site${selectedSites.length > 1 ? 's' : ''} selected</span>
      <div style="flex:1"></div>
      <button class="btn" onclick="openMoveToGroupModal()">Assign to Group</button>
      <button class="btn" onclick="openModal('assign-modal')">Assign Technician</button>
      <button class="btn" onclick="clearSiteSelection()">Clear</button>`;
  }

  // Filter sites
  let filtered = [...SITES];
  if (sitesPageSearch) {
    const q = sitesPageSearch.toLowerCase();
    filtered = filtered.filter(s => s.name.toLowerCase().includes(q) || s.code.toLowerCase().includes(q) || (s.district || '').toLowerCase().includes(q));
  }
  if (sitesStateFilter) filtered = filtered.filter(s => s.state === sitesStateFilter);
  if (sitesAssignFilter === "unassigned") filtered = filtered.filter(s => !s.group_id);
  if (sitesAssignFilter === "assigned") filtered = filtered.filter(s => s.group_id);

  // Get unique states
  const states = [...new Set(SITES.map(s => s.state).filter(Boolean))].sort();

  let html = '<div class="main-inner">';

  // Unassigned banner
  if (unassigned.length) {
    html += `<div style="background:var(--warning-light);border:1px solid #F5D89A;border-radius:8px;padding:14px 16px;margin-bottom:20px;display:flex;align-items:center;gap:12px">
      <div style="font-size:20px">&#9888;&#65039;</div>
      <div style="flex:1">
        <div style="font-size:13px;font-weight:600;color:var(--warning-text)">${unassigned.length} site${unassigned.length > 1 ? 's' : ''} not assigned to any group</div>
        <div style="font-size:11px;color:var(--warning-text);opacity:0.8">Select sites below and use "Assign to Group" to organize them</div>
      </div>
      <button class="btn btn-sm btn-warning" onclick="sitesAssignFilter='unassigned';renderAll()">Show only unassigned</button>
    </div>`;
  }

  // Table
  html += `<div class="table-container">
    <div class="table-toolbar">
      <input type="text" class="search-input" placeholder="Search by name, code, district..." value="${sitesPageSearch}" oninput="sitesPageSearch=this.value;renderAll()">
      <select class="filter-select" onchange="sitesStateFilter=this.value;renderAll()">
        <option value="">All States</option>
        ${states.map(s => `<option value="${s}" ${sitesStateFilter === s ? 'selected' : ''}>${s}</option>`).join("")}
      </select>
      <select class="filter-select" onchange="sitesAssignFilter=this.value;renderAll()">
        <option value="" ${sitesAssignFilter === '' ? 'selected' : ''}>All Sites</option>
        <option value="unassigned" ${sitesAssignFilter === 'unassigned' ? 'selected' : ''}>Unassigned</option>
        <option value="assigned" ${sitesAssignFilter === 'assigned' ? 'selected' : ''}>Assigned</option>
      </select>
      <div style="margin-left:auto;font-size:12px;color:var(--text-secondary)">${filtered.length} of ${SITES.length}</div>
    </div>
    <table>
      <thead><tr>
        <th style="width:36px"></th>
        <th>Site</th>
        <th>State</th>
        <th>District</th>
        <th>Group</th>
        <th>Technician</th>
        <th>Type</th>
        <th>Status</th>
      </tr></thead>
      <tbody>`;

  filtered.forEach(s => {
    const sel = selectedSites.includes(s.id);
    const grp = s.group_id ? getGroup(s.group_id) : null;
    const grpPath = grp ? getBreadcrumbPath(grp.id).map(g => g.name).join(" > ") : null;
    html += `<tr class="${sel ? 'selected' : ''}" onclick="selectSiteForSitesPage(${s.id})">
      <td><div class="checkbox ${sel ? 'checked' : ''}" onclick="toggleSiteSelect(${s.id},event)">${sel ? SVG.check : ''}</div></td>
      <td><div style="font-weight:600">${s.name}</div><div class="font-mono" style="color:var(--text-tertiary);font-size:11px">${s.code}</div></td>
      <td style="font-size:12px;color:var(--text-secondary)">${s.state || ''}</td>
      <td style="font-size:12px;color:var(--text-secondary)">${s.district || ''}</td>
      <td style="font-size:12px">${grp
        ? `<span style="color:var(--primary);cursor:pointer" onclick="event.stopPropagation();drillInto('${grp.id}')" title="${grpPath}">${grp.name}</span>`
        : '<span style="color:var(--warning);font-weight:500">Unassigned</span>'}</td>
      <td style="font-size:12px;color:var(--text-secondary)">${s.tech || '<span style="color:var(--text-tertiary)">—</span>'}</td>
      <td style="font-size:12px;color:var(--text-secondary)">${s.type}</td>
      <td><span class="status ${statusBadgeClass(s.status)}">${s.status}</span></td>
    </tr>`;
  });

  if (!filtered.length) html += '<tr><td colspan="8" style="text-align:center;color:var(--text-tertiary);padding:32px">No sites match your filters</td></tr>';
  html += '</tbody></table></div></div>';
  container.innerHTML = html;
}

function selectSiteForSitesPage(siteId) {
  selectedSiteForDetail = SITES.find(s => s.id === siteId);
  renderAll();
}

function renderSiteDetailPanel(panel) {
  if (!selectedSiteForDetail) { panel.classList.remove("open"); return; }
  panel.classList.add("open");
  const s = selectedSiteForDetail;
  const grp = s.group_id ? getGroup(s.group_id) : null;
  const bc = s.group_id ? getBreadcrumbPath(s.group_id) : [];

  panel.innerHTML = `
    <div class="dp-header">
      <div style="display:flex;justify-content:space-between">
        <div><div class="dp-title">${s.name}</div><div class="dp-subtitle">${s.code} &middot; ${s.state ? s.state + ', ' + s.district : ''}</div></div>
        <span class="dp-close" onclick="selectedSiteForDetail=null;renderAll()">&times;</span>
      </div>
      <div style="margin-top:8px;display:flex;gap:6px">
        <span class="status ${statusBadgeClass(s.status)}">${s.status}</span>
        <span class="tag tag-neutral">${s.type}</span>
      </div>
    </div>
    <div class="dp-section">
      <div class="dp-section-label">Group Assignment</div>
      ${s.group_id ? `
        <div class="dp-breadcrumb" style="margin-bottom:8px">
          ${bc.map((g, i) => `<a onclick="drillInto('${g.id}');selectedSiteForDetail=null;navigate('hierarchy')">${g.name}</a>${i < bc.length - 1 ? '<span> / </span>' : ''}`).join("")}
        </div>
        <div class="person-card">
          <span class="avatar-xs" style="${avatarColor(grp)}">${grp?.manager?.[0] || '?'}</span>
          <div><div class="person-name">${grp?.manager || 'None'}</div><div class="person-role">Manager of ${grp?.name}</div></div>
        </div>
        <button class="btn btn-sm btn-outline" style="margin-top:8px" onclick="selectedSites=[${s.id}];openMoveToGroupModal()">Change Group</button>
      ` : `
        <div style="background:var(--warning-light);border-radius:8px;padding:10px 12px">
          <div style="font-size:12px;font-weight:600;color:var(--warning-text)">Not assigned to any group</div>
          <button class="btn btn-sm btn-warning" style="margin-top:8px" onclick="selectedSites=[${s.id}];openMoveToGroupModal()">Assign to Group</button>
        </div>
      `}
    </div>
    <div class="dp-section">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
        <div class="dp-section-label" style="margin:0">Technician</div>
        <span style="font-size:11px;color:var(--primary);cursor:pointer;font-weight:500">Change</span>
      </div>
      ${s.tech
        ? `<div class="person-card"><span class="avatar-xs" style="background:var(--primary-light);color:var(--primary-text)">${s.tech[0]}</span><div><div class="person-name">${s.tech}</div><div class="person-role">Field Technician</div></div></div>`
        : '<div style="font-size:12px;color:var(--text-tertiary);padding:8px">No technician assigned</div>'}
    </div>
    <div class="dp-section">
      <div class="dp-section-label">Details</div>
      <div class="dp-row"><span class="dp-row-label">State</span><span class="dp-row-value">${s.state || '—'}</span></div>
      <div class="dp-row"><span class="dp-row-label">District</span><span class="dp-row-value">${s.district || '—'}</span></div>
      <div class="dp-row"><span class="dp-row-label">Type</span><span class="dp-row-value">${s.type}</span></div>
      <div class="dp-row"><span class="dp-row-label">Status</span><span class="dp-row-value">${s.status}</span></div>
    </div>`;
}
