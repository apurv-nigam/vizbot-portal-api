let projectDetailIdx = null;

function renderProjects(container, topBar) {
  if (projectDetailIdx !== null) {
    renderProjectDetail(container, topBar);
    return;
  }

  topBar.innerHTML = `<div><div style="font-size:18px;font-weight:600">Workflow Templates</div><div style="font-size:12px;color:var(--text-secondary)">Reusable workflows for field operations</div></div>
    <div class="top-actions"><button class="btn btn-primary">+ New Workflow</button></div>`;

  container.innerHTML = `<div class="main-inner"><div class="grid-3cards">
    ${PROJECTS.map((p, i) => `<div class="project-card" onclick="showProjectDetail(${i})">
      <div class="project-top"><div class="project-icon ${p.bg}">${p.icon}</div><div><div class="project-name">${p.name}</div><div class="project-type">${p.type} &middot; ${p.tasks} tasks</div></div></div>
      <div class="project-desc">${p.desc}</div>
      <div class="project-tags">
        <span class="tag tag-neutral">${p.jobs} jobs</span>
        ${p.overdue > 0 ? `<span class="tag tag-red">${p.overdue} overdue</span>` : '<span class="tag tag-green">On track</span>'}
      </div>
      <div class="progress-bar"><div class="progress-fill ${p.overdue > 0 ? 'fill-amber' : 'fill-green'}" style="width:${p.overdue > 0 ? 45 : 100}%"></div></div>
    </div>`).join("")}
  </div></div>`;
}

function showProjectDetail(idx) {
  projectDetailIdx = idx;
  currentPage = "projects";
  renderAll();
}

function renderProjectDetail(container, topBar) {
  const p = PROJECTS[projectDetailIdx];
  topBar.innerHTML = `<div class="breadcrumb">
    <span style="cursor:pointer;display:flex;padding:4px 6px;border-radius:6px;color:var(--text-secondary)" onclick="projectDetailIdx=null;renderAll()">${SVG.back}</span>
    <span class="breadcrumb-item" onclick="projectDetailIdx=null;renderAll()">Workflows</span>
    <span class="breadcrumb-sep">/</span>
    <span class="breadcrumb-item current">${p.name}</span>
  </div><div></div>`;

  container.innerHTML = `<div class="main-inner">
    <div class="detail-header">
      <div class="detail-icon ${p.bg}">${p.icon}</div>
      <div><div class="detail-title">${p.name}</div><div class="detail-sub">${p.type} &middot; ${p.tasks} tasks &middot; ${p.desc}</div></div>
    </div>
    <div class="info-grid" style="margin-bottom:24px">
      <div><div class="info-label">Jobs</div><div class="info-value">${p.jobs}</div></div>
      <div><div class="info-label">Overdue</div><div class="info-value ${p.overdue > 0 ? 'text-danger' : ''}">${p.overdue}</div></div>
    </div>
    <div class="section-header"><div class="section-title">Workflow &mdash; ${p.tasks} Tasks</div></div>
    ${p.taskList.map(t => `<div class="workflow-task">
      <div class="workflow-task-header">
        <span>${t.icon}</span>
        <span class="workflow-task-name">${t.name}</span>
        <span class="workflow-task-count">${t.fields.length} fields</span>
      </div>
      <div style="padding:0 16px 12px">
        ${t.fields.map(f => {
          const m = f.match(/^(.+)\s\((\w+)\)$/);
          return `<div class="workflow-field"><span>${m ? m[1] : f}</span><span class="workflow-field-type">${m ? m[2] : 'text'}</span></div>`;
        }).join("")}
      </div>
    </div>`).join("")}
  </div>`;
}
