function renderDashboard(container, topBar) {
  topBar.innerHTML = `<div><div style="font-size:18px;font-weight:600">Dashboard</div><div style="font-size:12px;color:var(--text-secondary)">Welcome back, Apurv</div></div>
    <div class="top-actions"><button class="btn btn-outline">Export</button><button class="btn btn-primary" onclick="openModal('create-job-modal')">+ Create Job</button></div>`;

  container.innerHTML = `<div class="main-inner">
    <div class="metrics-grid">
      <div class="metric-card accent-left mc-danger"><div class="metric-label">Overdue Jobs</div><div class="metric-value" style="color:var(--danger-text)">3</div><div class="metric-sub text-danger">Across 2 projects</div></div>
      <div class="metric-card accent-left mc-warning"><div class="metric-label">Awaiting Review</div><div class="metric-value" style="color:var(--warning-text)">4</div><div class="metric-sub" style="color:var(--warning)">Oldest: 2 days ago</div></div>
      <div class="metric-card accent-left mc-info"><div class="metric-label">In Rework</div><div class="metric-value" style="color:var(--info-text)">1</div><div class="metric-sub">Kistampet - blurry photos</div></div>
      <div class="metric-card"><div class="metric-label">Active Sites</div><div class="metric-value">26</div><div class="metric-sub">Across ${GROUPS.filter(g=>g.level==="cluster").length} clusters</div></div>
    </div>

    <div class="grid-2col">
      <div>
        <div class="section-header"><div class="section-title">Workflow Templates</div><span class="section-link" onclick="navigate('projects')">View all</span></div>
        <div class="grid-3cards">
          ${PROJECTS.map((p, i) => `<div class="project-card" onclick="navigate('projects');setTimeout(()=>showProjectDetail(${i}),50)">
            <div class="project-top"><div class="project-icon ${p.bg}">${p.icon}</div><div><div class="project-name">${p.name}</div><div class="project-type">${p.type} &middot; ${p.tasks} tasks</div></div></div>
            <div class="project-desc">${p.desc}</div>
            <div class="project-tags"><span class="tag tag-neutral">${p.jobs} jobs</span>${p.overdue > 0 ? `<span class="tag tag-red">${p.overdue} overdue</span>` : '<span class="tag tag-green">On track</span>'}</div>
          </div>`).join("")}
        </div>
      </div>

      <div>
        <div class="section-header"><div class="section-title">Review Queue</div><span style="font-size:12px;color:var(--warning);font-weight:600">4 awaiting</span></div>
        <div class="review-list mb-14">
          ${JOBS.filter(j => j.status === "submitted").slice(0, 4).map(j => `<div class="review-item">
            <div class="review-icon rv">\uD83D\uDD0D</div>
            <div class="review-body">
              <div class="review-title">${j.title}</div>
              <div class="review-sub">${j.project}</div>
              <div class="review-actions">
                <button class="btn btn-sm btn-success" onclick="event.stopPropagation();showToast('Job reviewed')">Approve</button>
                <button class="btn btn-sm btn-warning" onclick="event.stopPropagation();showToast('Sent for rework')">Rework</button>
              </div>
            </div>
          </div>`).join("")}
        </div>

        <div class="section-header"><div class="section-title">Overdue</div><span style="font-size:12px;color:var(--danger);font-weight:600">3 jobs</span></div>
        <div class="review-list mb-14">
          ${JOBS.filter(j => j.overdue).map(j => `<div class="review-item">
            <div class="review-icon od">\u23F0</div>
            <div class="review-body">
              <div class="review-title">${j.title}</div>
              <div class="review-sub">${j.project} &middot; Due ${j.due} &middot; ${j.assignee}</div>
              <div class="review-actions">
                <button class="btn btn-sm btn-danger" onclick="event.stopPropagation();showToast('Reminder sent')">Resend</button>
                <button class="btn btn-sm btn-outline" onclick="event.stopPropagation();showToast('Reassigned')">Reassign</button>
              </div>
            </div>
          </div>`).join("")}
        </div>

        <div class="section-header"><div class="section-title">Activity</div></div>
        <div class="activity-list">
          <div class="activity-item"><div class="activity-dot dot-green"></div><div><div class="activity-text"><strong>Saipet (T-48)</strong> submitted by Ravi Kumar</div><div class="activity-time">Today, 2:15 PM</div></div></div>
          <div class="activity-item"><div class="activity-dot dot-amber"></div><div><div class="activity-text"><strong>Kistampet (T-187)</strong> sent for rework</div><div class="activity-time">Yesterday, 11 AM</div></div></div>
          <div class="activity-item"><div class="activity-dot dot-blue"></div><div><div class="activity-text">26 sites imported to <strong>South India</strong></div><div class="activity-time">Mar 18, 10 AM</div></div></div>
          <div class="activity-item"><div class="activity-dot dot-purple"></div><div><div class="activity-text"><strong>North India</strong> circle created by Apurv</div><div class="activity-time">Mar 17, 3 PM</div></div></div>
        </div>
      </div>
    </div>
  </div>`;
}
