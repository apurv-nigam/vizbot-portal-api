let jobDetailIdx = null;
let jobSearch = "";
let jobProjectFilter = "";
let jobStatusFilter = "";

function renderJobs(container, topBar) {
  if (jobDetailIdx !== null) {
    renderJobDetail(container, topBar);
    return;
  }

  topBar.innerHTML = `<div><div style="font-size:18px;font-weight:600">Jobs</div><div style="font-size:12px;color:var(--text-secondary)">All field assignments</div></div>
    <div class="top-actions"><button class="btn btn-primary" onclick="openModal('create-job-modal')">+ Create Job</button></div>`;

  const filtered = JOBS.filter(j => {
    if (jobSearch && !j.title.toLowerCase().includes(jobSearch.toLowerCase()) && !j.site.toLowerCase().includes(jobSearch.toLowerCase())) return false;
    if (jobProjectFilter && j.project !== jobProjectFilter) return false;
    if (jobStatusFilter && j.status !== jobStatusFilter) return false;
    return true;
  });

  container.innerHTML = `<div class="main-inner">
    <div class="table-container">
      <div class="table-toolbar">
        <input type="text" class="search-input" placeholder="Search jobs..." value="${jobSearch}" oninput="jobSearch=this.value;renderAll()">
        <select class="filter-select" onchange="jobProjectFilter=this.value;renderAll()">
          <option value="">All Workflows</option>
          ${PROJECTS.map(p => `<option value="${p.name}" ${jobProjectFilter === p.name ? 'selected' : ''}>${p.name}</option>`).join("")}
        </select>
        <select class="filter-select" onchange="jobStatusFilter=this.value;renderAll()">
          <option value="">All Status</option>
          <option value="pending" ${jobStatusFilter === 'pending' ? 'selected' : ''}>Pending</option>
          <option value="in_progress" ${jobStatusFilter === 'in_progress' ? 'selected' : ''}>In Progress</option>
          <option value="submitted" ${jobStatusFilter === 'submitted' ? 'selected' : ''}>Submitted</option>
          <option value="reviewed" ${jobStatusFilter === 'reviewed' ? 'selected' : ''}>Reviewed</option>
        </select>
      </div>
      <table>
        <thead><tr><th>Title</th><th>Site</th><th>Project</th><th>Assigned To</th><th>Status</th><th>Due Date</th></tr></thead>
        <tbody>
          ${filtered.map((j, i) => `<tr onclick="showJobDetail('${j.id}')">
            <td><strong>${j.title}</strong>${j.rework ? '<span class="tag tag-amber" style="margin-left:6px;font-size:10px">Rework</span>' : ''}</td>
            <td style="font-size:12px;color:var(--text-secondary)">${j.site} <span class="font-mono">${j.siteCode}</span></td>
            <td style="font-size:12px;color:var(--text-secondary)">${j.project}</td>
            <td style="font-size:12px;color:var(--text-secondary)">${j.assignee}</td>
            <td><span class="status ${j.overdue ? 'status-overdue' : 'status-' + j.status}">${j.overdue ? 'Overdue' : j.status.replace('_', ' ')}</span></td>
            <td style="font-size:12px;color:var(--text-secondary)">${j.due}</td>
          </tr>`).join("")}
          ${!filtered.length ? '<tr><td colspan="6" style="text-align:center;color:var(--text-tertiary);padding:32px">No jobs found</td></tr>' : ''}
        </tbody>
      </table>
    </div>
  </div>`;
}

function showJobDetail(jobId) {
  jobDetailIdx = jobId;
  currentPage = "jobs";
  renderAll();
}

function renderJobDetail(container, topBar) {
  const j = JOBS.find(job => job.id === jobDetailIdx);
  if (!j) { jobDetailIdx = null; renderAll(); return; }

  topBar.innerHTML = `<div class="breadcrumb">
    <span style="cursor:pointer;display:flex;padding:4px 6px;border-radius:6px;color:var(--text-secondary)" onclick="jobDetailIdx=null;renderAll()">${SVG.back}</span>
    <span class="breadcrumb-item" onclick="jobDetailIdx=null;renderAll()">Jobs</span>
    <span class="breadcrumb-sep">/</span>
    <span class="breadcrumb-item current">${j.title}</span>
  </div>
  <div class="top-actions">
    <span class="status ${j.overdue ? 'status-overdue' : 'status-' + j.status}" style="font-size:13px;padding:6px 14px">${j.overdue ? 'Overdue' : j.status.replace('_', ' ')}</span>
    ${j.status === 'submitted' ? `<button class="btn btn-success" onclick="showToast('Job reviewed')">Approve</button><button class="btn btn-warning" onclick="showToast('Sent for rework')">Rework</button>` : ''}
    ${j.status === 'pending' ? `<button class="btn btn-danger" onclick="showToast('Reminder sent')">Resend</button><button class="btn btn-outline" onclick="showToast('Reassigned')">Reassign</button>` : ''}
  </div>`;

  let reworkHTML = '';
  if (j.rework && j.reworkComments) {
    reworkHTML = `<div class="rework-banner"><div class="rework-banner-title">\u26A0\uFE0F Sent for rework</div>
      ${Object.entries(j.reworkComments).map(([k, v]) => `<div class="rework-banner-item">\u2022 <strong>${k}</strong>: ${v}</div>`).join("")}
    </div>`;
  }

  const mockChecklist = [
    { name: "Overall Condition", icon: "\uD83C\uDFD7\uFE0F", fields: [
      { label: "Site Photo", type: "image", value: "\uD83D\uDCF7" },
      { label: "Vegetation", value: "Clean" },
      { label: "Dry grass", value: "Ok" },
      { label: "Diesel spillages", value: "Ok" },
    ]},
    { name: "SPS", icon: "\u26A1", fields: [
      { label: "SPS Photo", type: "image", value: "\uD83D\uDCF7" },
      { label: "Cable connections", value: "Tight" },
      { label: "Mains R-Y", value: "440 V" },
      { label: "Mains R-B", value: "455 V" },
      { label: "Output Voltage", value: "235 V" },
      { label: "Automation", value: "Yes" },
    ]},
    { name: "DG (Diesel Generator)", icon: "\uD83C\uDFED", fields: [
      { label: "DG Photo", type: "image", value: "\uD83D\uDCF7" },
      { label: "Battery Voltage", value: "12.5 V" },
      { label: "V-Belt", value: "Not OK", bad: true },
      { label: "Fuel Balance", value: "172.5 L" },
    ]},
  ];

  const hasSubmission = j.status === "submitted" || j.status === "reviewed" || j.rework;

  container.innerHTML = `<div class="main-inner">
    <div class="info-grid mb-24">
      <div><div class="info-label">Due Date</div><div class="info-value ${j.overdue ? 'text-danger' : ''}">${j.due}</div></div>
      <div><div class="info-label">Status</div><div class="info-value">${j.status.replace('_', ' ')}</div></div>
      <div><div class="info-label">Assigned To</div><div class="info-value">${j.assignee}</div></div>
      <div><div class="info-label">Site</div><div class="info-value">${j.site} (${j.siteCode})</div></div>
    </div>
    ${reworkHTML}
    ${hasSubmission ? `<div class="section-header"><div class="section-title">Submission Data</div></div>
      ${mockChecklist.map(sec => `<div class="checklist-section">
        <div class="checklist-header"><span>${sec.icon}</span><span class="checklist-header-name">${sec.name}</span><span class="checklist-header-status">${sec.fields.length}/${sec.fields.length}</span></div>
        ${sec.fields.map(f => `<div class="checklist-field">
          <div class="checklist-field-label">${f.label}</div>
          <div class="checklist-field-value" ${f.bad ? 'style="color:var(--danger)"' : ''}>${f.type === 'image' ? '<div class="photo-thumb">' + f.value + '</div>' : f.value}</div>
        </div>`).join("")}
      </div>`).join("")}` : `<div style="text-align:center;color:var(--text-tertiary);padding:48px">No submission data yet</div>`}
  </div>`;
}
