const currency = new Intl.NumberFormat("da-DK", {
  style: "currency",
  currency: "DKK",
  maximumFractionDigits: 0,
});

const state = {
  bootstrap: null,
  activeExperienceId: localStorage.getItem("billet-experience") || "",
  sessionId: localStorage.getItem("billet-session") || "",
  selectedShowtimeId: "",
  selectedSeatCodes: [],
  seatMap: [],
  experienceRequirements: [],
  notice: null,
  form: {
    customerName: "Demo Gæst",
    customerEmail: "demo@example.com",
    paymentMethod: "MobilePay",
    ticketType: "standard",
    createMembership: false,
    membershipTier: "Årskort",
    selectedMemberId: "",
    posCustomerName: "Skrankesalg",
    posCustomerEmail: "desk@example.com",
    posPaymentMethod: "Kort",
    selectedReservationRef: "",
    scanCode: "QR-ORD-2026-104",
    membershipName: "Ny Medlem",
    membershipEmail: "nytmedlem@example.com",
    membershipTierForm: "Årskort",
  },
};

const els = {
  heroMetrics: document.querySelector("#heroMetrics"),
  experienceCards: document.querySelector("#experienceCards"),
  workspaceTitle: document.querySelector("#workspaceTitle"),
  workspaceBadge: document.querySelector("#workspaceBadge"),
  workspaceContent: document.querySelector("#workspaceContent"),
  requirementsPanel: document.querySelector("#requirementsPanel"),
  kpiGrid: document.querySelector("#kpiGrid"),
  channelChart: document.querySelector("#channelChart"),
  revenueChart: document.querySelector("#revenueChart"),
  occupancyChart: document.querySelector("#occupancyChart"),
  requirementsSummary: document.querySelector("#requirementsSummary"),
  eventFeed: document.querySelector("#eventFeed"),
  noticeArea: document.querySelector("#noticeArea"),
  resetExperienceButton: document.querySelector("#resetExperienceButton"),
};

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function setNotice(type, message) {
  state.notice = { type, message };
  renderNotice();
  window.clearTimeout(setNotice.timeout);
  setNotice.timeout = window.setTimeout(() => {
    state.notice = null;
    renderNotice();
  }, 5000);
}

function activeExperience() {
  return state.bootstrap?.experiences?.find((item) => item.id === state.activeExperienceId) || null;
}

function activeShowtime() {
  return state.bootstrap?.showtimes?.find((item) => item.id === state.selectedShowtimeId) || null;
}

function selectedMember() {
  return state.bootstrap?.members?.find((item) => item.id === state.form.selectedMemberId) || null;
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "Noget gik galt");
  }
  return payload;
}

async function refreshBootstrap() {
  state.bootstrap = await request("/api/bootstrap");
  if (!state.selectedShowtimeId && state.bootstrap.showtimes.length) {
    state.selectedShowtimeId = state.bootstrap.showtimes[0].id;
  }
}

async function loadSeatMap(showtimeId) {
  const payload = await request(`/api/showtimes/${showtimeId}/seats`);
  state.seatMap = payload.seats;
}

async function loadRequirements() {
  if (!state.activeExperienceId) {
    state.experienceRequirements = [];
    return;
  }
  const payload = await request(`/api/requirements?experience=${encodeURIComponent(state.activeExperienceId)}`);
  state.experienceRequirements = payload.items;
}

async function refreshAll() {
  await refreshBootstrap();
  if (state.selectedShowtimeId) {
    await loadSeatMap(state.selectedShowtimeId);
  }
  await loadRequirements();
  render();
}

async function ensureExperienceSelection(experienceId) {
  const payload = await request("/api/experience", {
    method: "POST",
    body: JSON.stringify({ experienceId }),
  });
  state.activeExperienceId = experienceId;
  state.sessionId = payload.sessionId;
  state.selectedSeatCodes = [];
  localStorage.setItem("billet-experience", experienceId);
  localStorage.setItem("billet-session", payload.sessionId);
  await loadRequirements();
  render();
}

function renderHeroMetrics() {
  const kpis = state.bootstrap?.dashboard?.kpis;
  if (!kpis) {
    els.heroMetrics.innerHTML = "";
    return;
  }
  els.heroMetrics.innerHTML = `
    <div class="metric-card fade-in">
      <div class="metric-label">Omsætning i demo</div>
      <div class="metric-value">${currency.format(kpis.revenue)}</div>
      <div class="metric-subtext">Ordrer og reservationer gemt i SQLite på serveren</div>
    </div>
    <div class="metric-card fade-in">
      <div class="metric-label">Dagens aktivitet</div>
      <div class="metric-value">${kpis.orders} ordrer</div>
      <div class="metric-subtext">${kpis.reservations} aktive reservationer og ${kpis.members} medlemmer i demoen</div>
    </div>
  `;
}

function renderExperienceCards() {
  const cards = state.bootstrap?.experiences || [];
  els.experienceCards.innerHTML = cards
    .map(
      (experience) => `
        <article class="experience-card fade-in ${experience.id === state.activeExperienceId ? "active" : ""}" style="background-image: linear-gradient(180deg, rgba(255,255,255,.94), rgba(255,255,255,.82)), linear-gradient(135deg, ${experience.accent}22, transparent); border-color: ${experience.id === state.activeExperienceId ? `${experience.accent}55` : "var(--line)"}">
          <div>
            <div class="screen-label"><span class="dot" style="background:${experience.accent}"></span>${escapeHtml(experience.name)}</div>
            <div class="metric-pair">
              <strong>${escapeHtml(experience.heroValue)}</strong>
              <span>${escapeHtml(experience.heroMetric)}</span>
            </div>
            <h3>${escapeHtml(experience.headline)}</h3>
            <p>${escapeHtml(experience.description)}</p>
          </div>
          <button type="button" data-action="choose-experience" data-experience-id="${experience.id}">
            ${experience.id === state.activeExperienceId ? "Aktiv frontend" : "Åbn denne frontend"}
          </button>
        </article>
      `
    )
    .join("");
}

function renderNotice() {
  if (!state.notice) {
    els.noticeArea.innerHTML = "";
    return;
  }
  els.noticeArea.innerHTML = `
    <div class="notice ${state.notice.type}">
      ${escapeHtml(state.notice.message)}
    </div>
  `;
}

function renderRequirementsPanel() {
  const experience = activeExperience();
  if (!experience) {
    els.requirementsPanel.innerHTML = `
      <div class="empty-state">
        Vælg først en frontend, så viser demoen de kravark og brugsscenarier der er mest relevante.
      </div>
    `;
    return;
  }

  els.requirementsPanel.innerHTML = `
    <section class="panel fade-in">
      <div class="panel-head">
        <div>
          <p class="eyebrow">Kravspec</p>
          <h3>Udvalgte krav for ${escapeHtml(experience.name)}</h3>
        </div>
        <span class="chip">${state.experienceRequirements.length} kort</span>
      </div>
      <div class="requirements-grid">
        ${state.experienceRequirements
          .map(
            (item) => `
              <article class="requirement-card">
                <div class="meta-row">
                  <span class="chip accent">${escapeHtml(item.code || "REQ")}</span>
                  <span class="chip">${escapeHtml(item.sheet)}</span>
                </div>
                <strong>${escapeHtml(item.title || item.category)}</strong>
                <p>${escapeHtml(item.value || item.category || "Kravet er importeret fra Excel-arket.")}</p>
              </article>
            `
          )
          .join("")}
      </div>
    </section>
  `;
}

function renderProgramPanel() {
  const showtimes = state.bootstrap?.showtimes || [];
  return `
    <section class="panel fade-in">
      <div class="panel-head">
        <div>
          <p class="eyebrow">Program</p>
          <h3>Visninger og live tilgængelighed</h3>
        </div>
        <span class="chip blue">${showtimes.length} aktive visninger</span>
      </div>
      <div class="showtime-grid">
        ${showtimes
          .map(
            (showtime) => `
              <article class="showtime-card ${showtime.id === state.selectedShowtimeId ? "active" : ""}">
                <div class="meta-row">
                  <span class="chip accent">${escapeHtml(showtime.hall)}</span>
                  <span class="chip">${formatDate(showtime.startsAt)}</span>
                </div>
                <h3>${escapeHtml(showtime.title)}</h3>
                <p>${escapeHtml(showtime.tagline)}</p>
                <div class="stats-row">
                  <span class="chip">Ledige ${showtime.available}</span>
                  <span class="chip teal">Reserverede ${showtime.reserved}</span>
                  <span class="chip blue">Solgte ${showtime.sold}</span>
                </div>
                <div class="order-summary-row">
                  <strong>${currency.format(showtime.priceStandard)}</strong>
                  <span class="hint">medlemspris ${currency.format(showtime.priceMember)}</span>
                </div>
                <button class="secondary-button" type="button" data-action="select-showtime" data-showtime-id="${showtime.id}">
                  Åbn sædekort
                </button>
              </article>
            `
          )
          .join("")}
      </div>
    </section>
  `;
}

function renderSeatPanel() {
  const showtime = activeShowtime();
  if (!showtime) {
    return `
      <section class="panel">
        <div class="empty-state">Ingen aktiv visning valgt endnu.</div>
      </section>
    `;
  }

  const grouped = groupSeats(state.seatMap);
  return `
    <section class="panel fade-in">
      <div class="panel-head">
        <div>
          <p class="eyebrow">Sædekort</p>
          <h3>${escapeHtml(showtime.title)} · ${escapeHtml(showtime.hall)}</h3>
        </div>
        <span class="chip">${state.selectedSeatCodes.length} valgte sæder</span>
      </div>
      <div class="seat-legend">
        <div class="legend-row">
          <span class="payload-chip"><span class="legend-dot" style="background:rgba(37,99,235,.55)"></span>Ledig</span>
          <span class="payload-chip"><span class="legend-dot" style="background:#ef6c2f"></span>Valgt</span>
          <span class="payload-chip"><span class="legend-dot" style="background:rgba(245,158,11,.75)"></span>Holdt</span>
          <span class="payload-chip"><span class="legend-dot" style="background:rgba(15,118,110,.75)"></span>Reserveret</span>
          <span class="payload-chip"><span class="legend-dot" style="background:rgba(45,34,25,.45)"></span>Solgt</span>
        </div>
      </div>
      <div class="seat-map">
        ${Object.entries(grouped)
          .map(
            ([rowLabel, seats]) => `
              <div class="seat-row">
                <div class="seat-label">${escapeHtml(rowLabel)}</div>
                ${seats
                  .map((seat) => {
                    const selected = state.selectedSeatCodes.includes(seat.code);
                    const seatClass = selected ? "selected" : seat.status;
                    const disabled = !selected && seat.status !== "available";
                    return `
                      <button
                        type="button"
                        class="seat ${seatClass}"
                        data-action="toggle-seat"
                        data-seat-code="${seat.code}"
                        ${disabled ? "disabled" : ""}
                      >
                        ${seat.seatNumber}
                      </button>
                    `;
                  })
                  .join("")}
              </div>
            `
          )
          .join("")}
      </div>
      <div class="order-summary">
        <div class="order-summary-row">
          <span class="chip">Valgte: ${state.selectedSeatCodes.join(", ") || "Ingen endnu"}</span>
          <span class="chip blue">Holdetid: ${showtime.holdMinutes} min.</span>
        </div>
        <strong>${currency.format(orderTotal(showtime))}</strong>
        <p class="panel-copy">Sæder kan holdes, reserveres uden betaling eller købes direkte. Alle trin bliver skrevet til event-loggen.</p>
      </div>
    </section>
  `;
}

function renderCheckoutPanel() {
  const showtime = activeShowtime();
  if (!showtime) {
    return "";
  }
  const member = selectedMember();
  const isMemberFlow = state.activeExperienceId === "member";
  return `
    <section class="panel fade-in">
      <div class="panel-head">
        <div>
          <p class="eyebrow">${isMemberFlow ? "Loyalitet + checkout" : "Checkout"}</p>
          <h3>${isMemberFlow ? "Medlemspris, points og billetkøb" : "Gæstekøb og reservation"}</h3>
        </div>
        <span class="chip ${isMemberFlow ? "teal" : "accent"}">${isMemberFlow ? "Member flow" : "Guest flow"}</span>
      </div>
      ${isMemberFlow ? renderMemberSelector(member) : ""}
      <div class="form-grid">
        <div class="field">
          <label for="customerName">Navn</label>
          <input id="customerName" name="customerName" value="${escapeHtml(state.form.customerName)}" />
        </div>
        <div class="field">
          <label for="customerEmail">E-mail</label>
          <input id="customerEmail" name="customerEmail" value="${escapeHtml(state.form.customerEmail)}" />
        </div>
        <div class="field">
          <label for="paymentMethod">Betaling</label>
          <select id="paymentMethod" name="paymentMethod">
            ${["MobilePay", "Kort", "Gavekort"].map(option => `<option value="${option}" ${state.form.paymentMethod === option ? "selected" : ""}>${option}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label for="ticketType">Billettype</label>
          <select id="ticketType" name="ticketType">
            ${[
              ["standard", "Standard"],
              ["member", "Medlem"],
              ["child", "Barn"],
            ].map(([value, label]) => `<option value="${value}" ${state.form.ticketType === value ? "selected" : ""}>${label}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="toggle-row">
        <input id="createMembership" name="createMembership" type="checkbox" ${state.form.createMembership ? "checked" : ""} />
        <label for="createMembership">Opret medlemskab som del af købet</label>
        <select name="membershipTier">
          ${["Årskort", "Plus", "Studie"].map(option => `<option value="${option}" ${state.form.membershipTier === option ? "selected" : ""}>${option}</option>`).join("")}
        </select>
      </div>
      <div class="action-row">
        <button class="secondary-button" type="button" data-action="hold-seats">Hold sæder</button>
        <button class="secondary-button" type="button" data-action="reserve-seats">Reserver uden betaling</button>
        <button class="primary-button" type="button" data-action="purchase-order">Køb billet nu</button>
      </div>
      <p class="hint">Beløbet opdateres efter valgt billettype. Hvis medlem findes eller oprettes, registreres det i backend.</p>
    </section>
  `;
}

function renderMemberSelector(selected) {
  const members = state.bootstrap?.members || [];
  return `
    <div class="member-grid" style="margin-bottom: 16px;">
      ${members
        .map(
          (member) => `
            <article class="member-card ${member.id === state.form.selectedMemberId ? "active" : ""}">
              <div class="meta-row">
                <span class="chip teal">${escapeHtml(member.tier)}</span>
                <span class="chip">${member.points} point</span>
              </div>
              <strong>${escapeHtml(member.name)}</strong>
              <p>${escapeHtml(member.email)}</p>
              <button class="secondary-button" type="button" data-action="pick-member" data-member-id="${member.id}">
                ${selected?.id === member.id ? "Valgt medlem" : "Brug dette medlem"}
              </button>
            </article>
          `
        )
        .join("")}
    </div>
  `;
}

function renderPosPanel() {
  const reservations = state.bootstrap?.reservations || [];
  const selectedReservation = reservations.find((item) => item.reference === state.form.selectedReservationRef) || reservations[0];
  if (selectedReservation && !state.form.selectedReservationRef) {
    state.form.selectedReservationRef = selectedReservation.reference;
  }
  return `
    <section class="panel fade-in">
      <div class="panel-head">
        <div>
          <p class="eyebrow">Desk / POS</p>
          <h3>Skrankesalg, afhentning og scanning</h3>
        </div>
        <span class="chip blue">Driftsnær</span>
      </div>
      <div class="reservation-grid" style="margin-bottom: 16px;">
        ${reservations
          .map(
            (reservation) => `
              <article class="reservation-card ${reservation.reference === state.form.selectedReservationRef ? "active" : ""}">
                <div class="meta-row">
                  <span class="chip accent">${escapeHtml(reservation.reference)}</span>
                  <span class="chip">${escapeHtml(reservation.status)}</span>
                </div>
                <strong>${escapeHtml(reservation.customerName)}</strong>
                <p>${escapeHtml(reservation.title)} · ${formatDate(reservation.startsAt)}</p>
                <p>Sæder: ${escapeHtml(reservation.seatCodes.join(", "))}</p>
                <button class="secondary-button" type="button" data-action="pick-reservation" data-reference="${reservation.reference}">
                  Åbn reservation
                </button>
              </article>
            `
          )
          .join("")}
      </div>
      <div class="form-grid">
        <div class="field">
          <label for="posCustomerName">Kundenavn</label>
          <input id="posCustomerName" name="posCustomerName" value="${escapeHtml(state.form.posCustomerName)}" />
        </div>
        <div class="field">
          <label for="posCustomerEmail">E-mail</label>
          <input id="posCustomerEmail" name="posCustomerEmail" value="${escapeHtml(state.form.posCustomerEmail)}" />
        </div>
        <div class="field">
          <label for="posPaymentMethod">Betalingsform</label>
          <select id="posPaymentMethod" name="posPaymentMethod">
            ${["Kort", "Kontant", "MobilePay", "Gavekort"].map(option => `<option value="${option}" ${state.form.posPaymentMethod === option ? "selected" : ""}>${option}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label for="scanCode">QR-kode</label>
          <input id="scanCode" name="scanCode" value="${escapeHtml(state.form.scanCode)}" />
        </div>
      </div>
      <div class="action-row">
        <button class="primary-button" type="button" data-action="collect-reservation">Indløs reservation</button>
        <button class="secondary-button" type="button" data-action="scan-ticket">Scan billet</button>
      </div>
      <p class="hint">POS-flowet viser, hvordan reservationer kan findes, konverteres til køb og valideres ved indgangen.</p>
    </section>
  `;
}

function renderMembershipPanel() {
  if (state.activeExperienceId !== "member") {
    return "";
  }
  return `
    <section class="panel fade-in">
      <div class="panel-head">
        <div>
          <p class="eyebrow">Selvstændigt medlemsflow</p>
          <h3>Opret nyt medlemskab direkte</h3>
        </div>
        <span class="chip teal">Commerce & Identity</span>
      </div>
      <div class="form-grid">
        <div class="field">
          <label for="membershipName">Navn</label>
          <input id="membershipName" name="membershipName" value="${escapeHtml(state.form.membershipName)}" />
        </div>
        <div class="field">
          <label for="membershipEmail">E-mail</label>
          <input id="membershipEmail" name="membershipEmail" value="${escapeHtml(state.form.membershipEmail)}" />
        </div>
        <div class="field">
          <label for="membershipTierForm">Type</label>
          <select id="membershipTierForm" name="membershipTierForm">
            ${["Årskort", "Plus", "Studie"].map(option => `<option value="${option}" ${state.form.membershipTierForm === option ? "selected" : ""}>${option}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="action-row">
        <button class="primary-button" type="button" data-action="create-membership">Opret medlemskab</button>
      </div>
    </section>
  `;
}

function renderWorkspace() {
  const experience = activeExperience();
  if (!experience) {
    els.workspaceTitle.textContent = "Vælg en frontend for at starte demoen";
    els.workspaceBadge.textContent = "Afventer valg";
    els.workspaceContent.innerHTML = `
      <div class="empty-state fade-in">
        Demoen er klar. Vælg f.eks. <strong>Web Booking</strong>, <strong>Member Lounge</strong> eller
        <strong>Box Office / POS</strong> for at se hvordan samme backend kan drive flere frontends.
      </div>
    `;
    renderRequirementsPanel();
    return;
  }

  els.workspaceTitle.textContent = experience.headline;
  els.workspaceBadge.textContent = experience.name;

  const panels = [renderProgramPanel(), renderSeatPanel()];
  if (experience.id === "pos") {
    panels.push(renderPosPanel());
  } else {
    panels.push(renderCheckoutPanel());
  }
  if (experience.id === "member") {
    panels.push(renderMembershipPanel());
  }

  els.workspaceContent.innerHTML = panels.join("");
  renderRequirementsPanel();
}

function renderKpis() {
  const kpis = state.bootstrap?.dashboard?.kpis || {};
  els.kpiGrid.innerHTML = `
    <div class="kpi-card">
      <div class="label">Omsætning</div>
      <div class="value">${currency.format(kpis.revenue || 0)}</div>
    </div>
    <div class="kpi-card">
      <div class="label">Ordrer</div>
      <div class="value">${kpis.orders || 0}</div>
    </div>
    <div class="kpi-card">
      <div class="label">Reservationer</div>
      <div class="value">${kpis.reservations || 0}</div>
    </div>
    <div class="kpi-card">
      <div class="label">Medlemmer</div>
      <div class="value">${kpis.members || 0}</div>
    </div>
  `;
}

function renderChannelChart() {
  const items = state.bootstrap?.dashboard?.activityByChannel || [];
  const max = Math.max(...items.map((item) => item.count), 1);
  const colorMap = {
    web: "linear-gradient(90deg, #ef6c2f, #f59e0b)",
    member: "linear-gradient(90deg, #0f766e, #14b8a6)",
    pos: "linear-gradient(90deg, #2563eb, #60a5fa)",
  };
  els.channelChart.innerHTML = `
    <div class="bar-list">
      ${items
        .map(
          (item) => `
            <div class="bar-item">
              <div class="bar-head">
                <strong>${escapeHtml(item.channel)}</strong>
                <span>${item.count} events</span>
              </div>
              <div class="bar-track">
                <div class="bar-fill" style="width:${(item.count / max) * 100}%; background:${colorMap[item.channel] || colorMap.web};"></div>
              </div>
            </div>
          `
        )
        .join("")}
    </div>
  `;
}

function renderRevenueChart() {
  const points = state.bootstrap?.dashboard?.revenueSeries || [];
  if (!points.length) {
    els.revenueChart.innerHTML = '<div class="empty-state">Ingen omsætningsdata endnu.</div>';
    return;
  }
  const width = 620;
  const height = 160;
  const padding = 16;
  const values = points.map((item) => item.revenue);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(max - min, 1);
  const coords = points.map((point, index) => {
    const x = padding + (index / Math.max(points.length - 1, 1)) * (width - padding * 2);
    const y = height - padding - ((point.revenue - min) / span) * (height - padding * 2);
    return [x, y];
  });
  const line = coords.map(([x, y]) => `${x},${y}`).join(" ");
  const area = `M ${coords[0][0]} ${height - padding} L ${coords.map(([x, y]) => `${x} ${y}`).join(" L ")} L ${coords.at(-1)[0]} ${height - padding} Z`;

  els.revenueChart.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" class="sparkline-svg" role="img" aria-label="Omsætningstrend">
      <defs>
        <linearGradient id="revenueGradient" x1="0%" x2="0%" y1="0%" y2="100%">
          <stop offset="0%" stop-color="rgba(37,99,235,0.42)" />
          <stop offset="100%" stop-color="rgba(37,99,235,0.02)" />
        </linearGradient>
      </defs>
      <path d="${area}" fill="url(#revenueGradient)"></path>
      <polyline points="${line}" fill="none" stroke="#2563eb" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></polyline>
      ${coords.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="4" fill="#fff" stroke="#2563eb" stroke-width="2"></circle>`).join("")}
    </svg>
    <div class="meta-row">
      ${points.slice(-4).map((point) => `<span class="payload-chip">${escapeHtml(point.day)} · ${currency.format(point.revenue)}</span>`).join("")}
    </div>
  `;
}

function renderOccupancyChart() {
  const items = state.bootstrap?.dashboard?.occupancy || [];
  els.occupancyChart.innerHTML = `
    <div class="occupancy-list">
      ${items
        .map(
          (item) => `
            <div class="occupancy-item">
              <div class="occupancy-head">
                <strong>${escapeHtml(item.title)}</strong>
                <span>${item.occupancyPercent}% belagt</span>
              </div>
              <div class="occupancy-track">
                <div class="occupancy-fill" style="width:${item.occupancyPercent}%; background:linear-gradient(90deg, #0f766e, #14b8a6);"></div>
              </div>
              <div class="meta-row">
                <span class="payload-chip">${escapeHtml(item.hall)}</span>
                <span class="payload-chip">Solgte ${item.sold}</span>
                <span class="payload-chip">Reserverede ${item.reserved}</span>
                <span class="payload-chip">Ledige ${item.available}</span>
              </div>
            </div>
          `
        )
        .join("")}
    </div>
  `;
}

function renderRequirementsSummary() {
  const items = state.bootstrap?.dashboard?.requirementsSummary || [];
  const max = Math.max(...items.map((item) => item.count), 1);
  els.requirementsSummary.innerHTML = `
    <div class="requirements-summary">
      ${items
        .map(
          (item, index) => `
            <div class="requirement-summary-item">
              <div class="requirement-summary-head">
                <strong>${escapeHtml(item.sheet)}</strong>
                <span>${item.count}</span>
              </div>
              <div class="bar-track">
                <div class="bar-fill" style="width:${(item.count / max) * 100}%; background:${index % 3 === 0 ? "linear-gradient(90deg, #ef6c2f, #f59e0b)" : index % 3 === 1 ? "linear-gradient(90deg, #0f766e, #14b8a6)" : "linear-gradient(90deg, #2563eb, #60a5fa)"};"></div>
              </div>
            </div>
          `
        )
        .join("")}
    </div>
  `;
}

function renderEvents() {
  const items = state.bootstrap?.dashboard?.recentEvents || [];
  els.eventFeed.innerHTML = items
    .map(
      (event) => `
        <article class="event-item fade-in">
          <div class="event-head">
            <strong>${escapeHtml(event.actor)}</strong>
            <span>${formatTime(event.createdAt)}</span>
          </div>
          <span class="event-code">${escapeHtml(event.category)}:${escapeHtml(event.action)}</span>
          <p>${escapeHtml(renderPayloadSummary(event.payload))}</p>
          <div class="meta-row">
            <span class="payload-chip">${escapeHtml(event.channel)}</span>
            ${Object.entries(event.payload)
              .slice(0, 2)
              .map(([key, value]) => `<span class="payload-chip">${escapeHtml(key)}: ${escapeHtml(Array.isArray(value) ? value.join(", ") : value)}</span>`)
              .join("")}
          </div>
        </article>
      `
    )
    .join("");
}

function renderPayloadSummary(payload) {
  if (payload.reference) {
    return `Reference ${payload.reference} blev gemt.`;
  }
  if (payload.showtimeId) {
    return `Handling mod ${payload.showtimeId} med ${payload.seatCodes?.length || 0} sæder.`;
  }
  if (payload.memberId) {
    return `Medlem ${payload.memberId} blev opdateret.`;
  }
  return "Payload gemt i backend.";
}

function render() {
  renderHeroMetrics();
  renderExperienceCards();
  renderNotice();
  renderWorkspace();
  renderKpis();
  renderChannelChart();
  renderRevenueChart();
  renderOccupancyChart();
  renderRequirementsSummary();
  renderEvents();
}

function formatDate(value) {
  return new Intl.DateTimeFormat("da-DK", {
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function formatTime(value) {
  return new Intl.DateTimeFormat("da-DK", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(new Date(value));
}

function groupSeats(seats) {
  return seats.reduce((groups, seat) => {
    groups[seat.rowLabel] ||= [];
    groups[seat.rowLabel].push(seat);
    return groups;
  }, {});
}

function orderTotal(showtime) {
  const ticketType = state.form.ticketType || "standard";
  const price =
    ticketType === "member"
      ? showtime.priceMember
      : ticketType === "child"
        ? showtime.priceChild
        : showtime.priceStandard;
  return price * state.selectedSeatCodes.length;
}

function syncMemberToForm(memberId) {
  const member = state.bootstrap?.members?.find((item) => item.id === memberId);
  if (!member) {
    return;
  }
  state.form.selectedMemberId = member.id;
  state.form.customerName = member.name;
  state.form.customerEmail = member.email;
  state.form.ticketType = "member";
}

function updateField(name, value, checked = false, type = "text") {
  state.form[name] = type === "checkbox" ? checked : value;
}

async function handleAction(action, dataset) {
  try {
    switch (action) {
      case "choose-experience":
        await ensureExperienceSelection(dataset.experienceId);
        setNotice("success", `Frontend valgt: ${dataset.experienceId}. Valget er gemt i backend.`);
        await refreshAll();
        return;
      case "select-showtime":
        state.selectedShowtimeId = dataset.showtimeId;
        state.selectedSeatCodes = [];
        await loadSeatMap(dataset.showtimeId);
        render();
        return;
      case "toggle-seat":
        if (!state.activeExperienceId) {
          setNotice("error", "Vælg først en frontendoplevelse.");
          return;
        }
        if (state.selectedSeatCodes.includes(dataset.seatCode)) {
          state.selectedSeatCodes = state.selectedSeatCodes.filter((seat) => seat !== dataset.seatCode);
        } else {
          state.selectedSeatCodes = [...state.selectedSeatCodes, dataset.seatCode];
        }
        render();
        return;
      case "hold-seats":
        await request("/api/hold", {
          method: "POST",
          body: JSON.stringify({
            showtimeId: state.selectedShowtimeId,
            seatCodes: state.selectedSeatCodes,
            sessionId: state.sessionId,
            channel: state.activeExperienceId,
          }),
        });
        setNotice("success", "Sæderne er nu holdt og handlingen kan ses i backend-loggen.");
        break;
      case "reserve-seats":
        await request("/api/reserve", {
          method: "POST",
          body: JSON.stringify({
            showtimeId: state.selectedShowtimeId,
            seatCodes: state.selectedSeatCodes,
            customerName: state.form.customerName,
            customerEmail: state.form.customerEmail,
            sessionId: state.sessionId,
            channel: state.activeExperienceId,
          }),
        });
        setNotice("success", "Reservation oprettet og gemt til skrankesalg.");
        state.selectedSeatCodes = [];
        break;
      case "purchase-order":
        const order = await request("/api/purchase", {
          method: "POST",
          body: JSON.stringify({
            showtimeId: state.selectedShowtimeId,
            seatCodes: state.selectedSeatCodes,
            customerName: state.form.customerName,
            customerEmail: state.form.customerEmail,
            paymentMethod: state.form.paymentMethod,
            ticketType: state.form.ticketType,
            createMembership: state.form.createMembership,
            membershipTier: state.form.membershipTier,
            sessionId: state.sessionId,
            channel: state.activeExperienceId,
          }),
        });
        state.selectedSeatCodes = [];
        state.form.scanCode = order.qrCode;
        setNotice("success", `Ordren ${order.reference} er gennemført og QR-koden er klar til scanning.`);
        break;
      case "pick-member":
        syncMemberToForm(dataset.memberId);
        render();
        return;
      case "create-membership":
        await request("/api/membership", {
          method: "POST",
          body: JSON.stringify({
            name: state.form.membershipName,
            email: state.form.membershipEmail,
            tier: state.form.membershipTierForm,
            channel: "member",
          }),
        });
        setNotice("success", "Nyt medlemskab oprettet og synligt i medlemsdatabasen.");
        break;
      case "pick-reservation":
        state.form.selectedReservationRef = dataset.reference;
        render();
        return;
      case "collect-reservation":
        const collect = await request("/api/pos/collect", {
          method: "POST",
          body: JSON.stringify({
            reference: state.form.selectedReservationRef,
            paymentMethod: state.form.posPaymentMethod,
            customerName: state.form.posCustomerName,
            customerEmail: state.form.posCustomerEmail,
            sessionId: state.sessionId,
            channel: "pos",
          }),
        });
        state.form.scanCode = collect.qrCode;
        setNotice("success", `Reservation indløst til ordre ${collect.reference}.`);
        break;
      case "scan-ticket":
        const result = await request("/api/scan", {
          method: "POST",
          body: JSON.stringify({
            qrCode: state.form.scanCode,
            channel: "pos",
          }),
        });
        setNotice("success", `Billet scannet for ${result.customerName}. Adgang registreret i backend.`);
        break;
      default:
        return;
    }
    await refreshAll();
  } catch (error) {
    setNotice("error", error.message);
  }
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) {
    return;
  }
  await handleAction(button.dataset.action, button.dataset);
});

document.addEventListener("input", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement)) {
    return;
  }
  updateField(target.name, target.value, target.checked, target.type);
});

els.resetExperienceButton.addEventListener("click", () => {
  state.activeExperienceId = "";
  state.sessionId = "";
  state.selectedSeatCodes = [];
  localStorage.removeItem("billet-experience");
  localStorage.removeItem("billet-session");
  loadRequirements().then(render);
  setNotice("success", "Frontend-valget er nulstillet lokalt. Vælg en ny oplevelse for at starte en ny session.");
});

async function init() {
  await refreshBootstrap();
  if (state.activeExperienceId && !state.sessionId) {
    await ensureExperienceSelection(state.activeExperienceId);
  } else if (state.activeExperienceId) {
    await loadRequirements();
  }
  if (state.selectedShowtimeId) {
    await loadSeatMap(state.selectedShowtimeId);
  }
  render();
  window.setInterval(async () => {
    try {
      await refreshBootstrap();
      if (state.selectedShowtimeId) {
        await loadSeatMap(state.selectedShowtimeId);
      }
      render();
    } catch (error) {
      console.error(error);
    }
  }, 6000);
}

init().catch((error) => {
  console.error(error);
  setNotice("error", "Kunne ikke starte demoen.");
});
