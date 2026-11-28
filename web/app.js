"use strict";

const statuses = {
  open: "待修复",
  in_progress: "修复中",
  review: "待验收",
  closed: "已关闭",
};
const nextStatuses = {
  open: ["in_progress"],
  in_progress: ["review"],
  review: ["closed", "in_progress", "open"],
  closed: ["open"],
};
const pages = {
  defects: { name: "缺陷管理", item: "缺陷", icon: "ticket", unit: "条缺陷" },
  projects: { name: "项目管理", item: "项目", icon: "folder", unit: "个项目" },
  users: { name: "用户管理", item: "用户", icon: "user", unit: "位用户" },
  tokens: { name: "Token管理" },
};
const defectDetails = [
  ["reproduction_steps", "复现步骤", "按顺序记录如何复现问题"],
  ["expected_result", "预期结果", "操作后应该发生什么"],
  ["actual_result", "实际结果", "实际发生了什么"],
];
const imageTypes = ["image/png", "image/jpeg", "image/gif", "image/webp"];
const maxImageBytes = 2 * 1024 * 1024;
const maxImages = 9;
const commentImageDrafts = new Set();
const main = document.querySelector("#main");
const authView = document.querySelector("#auth-view");
const workspaceView = document.querySelector("#workspace-view");
const detail = document.querySelector("#detail");
const editor = document.querySelector("#editor");
const confirmation = document.querySelector("#confirmation");
const toast = document.querySelector("#toast");
const emptyFilters = { search: "", status: "", project: "", assignee: "", environment: "" };
const suggestedEnvironments = ["开发环境", "测试环境", "预发布环境", "生产环境"];
const dateFormat = new Intl.DateTimeFormat("zh-CN", {
  year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
let filters = { ...emptyFilters };
let account;
let data;
let currentDefect;
let requestedDefectId;
let toastTimer;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function icon(name) {
  return `<span class="icon icon-${name}" aria-hidden="true"></span>`;
}

function date(value) {
  return dateFormat.format(new Date(`${value.replace(" ", "T")}Z`));
}

function issueCode(id) {
  return `DEF-${String(id).padStart(4, "0")}`;
}

function person(id, name) {
  if (id === null) return `<span class="cell-muted">未指派</span>`;
  return `<span class="person"><span class="avatar avatar-${id % 4}" aria-hidden="true">${esc([...name][0])}</span>${esc(name)}</span>`;
}

function pageName() {
  const page = location.hash.slice(1);
  return Object.hasOwn(pages, page) ? page : "defects";
}

async function request(path, { method = "GET", payload } = {}) {
  const requestingAccount = account;
  const options = { method };
  if (payload !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(payload);
  }
  const response = await fetch(`/api/${path}`, options);
  const result = await response.json();
  if (response.status === 401 && requestingAccount && account === requestingAccount && path !== "auth/login") {
    showLogin("登录已过期，请重新登录。");
  }
  if (!response.ok) throw Object.assign(new Error(result.error), { status: response.status });
  return result;
}

function authBrand() {
  return `<div class="auth-brand">
    <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
    <strong>Traceit</strong>
  </div>`;
}

function showLogin(message = "") {
  account = undefined;
  data = undefined;
  currentDefect = undefined;
  requestedDefectId = undefined;
  filters = { ...emptyFilters };
  for (const dialog of [detail, editor, confirmation]) {
    if (dialog.open) dialog.close();
    dialog.replaceChildren();
  }
  main.replaceChildren();
  toast.textContent = "";
  workspaceView.hidden = true;
  authView.hidden = false;
  authView.setAttribute("aria-busy", "false");
  document.title = "登录 · Traceit";
  authView.innerHTML = `<section class="auth-card" aria-labelledby="login-title">
    ${authBrand()}
    <h1 id="login-title">登录 Traceit</h1>
    <form id="login-form" class="form-fields">
      <label class="field">账号<input name="username" autocomplete="username" maxlength="40" required></label>
      <label class="field">密码<input type="password" name="password" autocomplete="current-password" maxlength="128" required></label>
      <p class="form-error" role="alert">${esc(message)}</p>
      <button class="button primary" type="submit">登录</button>
    </form>
  </section>`;
  const form = authView.querySelector("#login-form");
  form.elements.username.focus();
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const errorMessage = form.querySelector(".form-error");
    button.disabled = true;
    errorMessage.textContent = "";
    try {
      const result = await request("auth/login", { method: "POST", payload: Object.fromEntries(new FormData(form)) });
      form.reset();
      showAccount(result);
    } catch (error) {
      errorMessage.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
}

function showAccount(result) {
  account = result;
  authView.replaceChildren();
  authView.setAttribute("aria-busy", "false");
  authView.hidden = true;
  workspaceView.hidden = false;
  document.querySelector("#account-name").textContent = account.username;
  render();
}

async function renderTokenPage() {
  const currentAccount = account;
  main.setAttribute("aria-busy", "false");
  main.innerHTML = `<div class="page-heading"><h1 id="token-title">${pages.tokens.name}</h1></div>
  <section class="panel token-card panel-header" aria-labelledby="token-title">
    <p class="auth-description">用你的账号连接 Codex，查询缺陷、开始修复和提交验收。</p>
    <div id="token-panel" aria-live="polite"><p class="loading">正在读取 Token 状态…</p></div>
  </section>`;
  const panel = main.querySelector("#token-panel");
  try {
    const status = await request("auth/mcp-token");
    if (account === currentAccount && panel.isConnected) renderTokenControls(panel, status);
  } catch (error) {
    if (account !== currentAccount) return;
    panel.innerHTML = `<p class="form-error" role="alert">${esc(error.message)}</p><button class="button" type="button">重试</button>`;
    panel.querySelector("button").addEventListener("click", renderTokenPage);
  }
}

function renderTokenControls(panel, status) {
  const hasToken = Boolean(status.expires_at);
  panel.innerHTML = `<p class="token-status">${hasToken ? `有效期至 ${date(status.expires_at)}` : "尚无有效 Token"}</p>
    ${status.token ? `<label class="field token-value">新 Token<input type="text" readonly spellcheck="false" value="${esc(status.token)}"></label>
      <p class="auth-description">请现在复制 Token。这段文本仅在生成时显示。</p>` : ""}
    <div class="token-actions">
      <button class="button primary" type="button" data-token-create>${hasToken ? "重新生成 Token" : "生成 Token"}</button>
      ${status.token ? '<button class="button" type="button" data-token-copy>复制 Token</button>' : ""}
      ${hasToken ? '<button class="text-button is-danger" type="button" data-token-revoke>撤销 Token</button>' : ""}
    </div>
    ${hasToken ? '<p class="auth-description">重新生成或撤销后，旧 Token 会立即失效。</p>' : ""}
    <p class="form-error" role="alert"></p>`;
  async function changeToken(method) {
    const controls = [...panel.querySelectorAll("button")];
    const alert = panel.querySelector(".form-error");
    for (const control of controls) control.disabled = true;
    alert.textContent = "";
    try {
      const result = await request("auth/mcp-token", { method });
      if (panel.isConnected) renderTokenControls(panel, method === "POST" ? result : {});
    } catch (error) {
      alert.textContent = error.message;
    } finally {
      for (const control of controls) control.disabled = false;
    }
  }
  panel.querySelector("[data-token-create]").addEventListener("click", () => changeToken("POST"));
  panel.querySelector("[data-token-revoke]")?.addEventListener("click", () => changeToken("DELETE"));
  panel.querySelector("[data-token-copy]")?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(status.token);
      notify("已复制 Token");
    } catch {
      const input = panel.querySelector(".token-value input");
      input.focus();
      input.select();
      notify("请手动复制已选中的 Token");
    }
  });
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-sign-out]");
  if (!button) return;
  button.disabled = true;
  try {
    await request("auth/logout", { method: "POST" });
    showLogin();
  } catch (error) {
    notify(error.message);
  } finally {
    button.disabled = false;
  }
});

async function restoreAccount() {
  try {
    showAccount(await request("auth/session"));
  } catch (error) {
    showLogin(error.status === 401 ? "" : "无法读取登录状态，请重试。");
  }
}

function notify(message) {
  clearTimeout(toastTimer);
  toast.textContent = message;
  toastTimer = setTimeout(() => { toast.textContent = ""; }, 4500);
}

function primaryButton(label, attributes) {
  return `<button class="button primary" type="button" ${attributes}>${icon("plus")}${label}</button>`;
}

function heading(page, summary) {
  const meta = pages[page];
  return `<div class="page-heading">
    <div><h1>${meta.name}</h1><p>${summary}</p></div>
    ${primaryButton(`新建${meta.item}`, `data-create="${page}"`)}
  </div>`;
}

function select(name, label, items, selected, placeholder, required = false) {
  const options = items.map(([value, text]) =>
    `<option value="${esc(value)}"${String(value) === String(selected) ? " selected" : ""}>${esc(text)}</option>`);
  return `<span class="select"><select name="${name}" aria-label="${label}" ${required ? "required" : ""}>
    <option value="">${placeholder}</option>${options.join("")}
  </select></span>`;
}

function itemOptions(items) {
  return items.map(({ id, name }) => [id, name]);
}

function renderDefects() {
  const environments = [...new Set(data.defects.map(({ environment }) => environment))];
  main.innerHTML = `
    ${heading("defects", `${data.defects.length} 条缺陷 · ${data.projects.length} 个项目`)}
    <section class="panel" aria-labelledby="list-title">
      <div class="panel-header board-toolbar">
        <div class="panel-title"><h2 id="list-title">缺陷看板</h2><span class="count" id="result-count" aria-live="polite"></span>
          <button type="button" class="button board-refresh" data-board-refresh>刷新</button>
        </div>
        <div class="filters" id="filters">
          <label class="filter-search">${icon("search")}<input name="search" type="search" aria-label="搜索缺陷" placeholder="搜索标题、复现内容或编号" value="${esc(filters.search)}"></label>
          ${select("project", "项目筛选", itemOptions(data.projects), filters.project, "全部项目")}
          ${select("status", "状态筛选", Object.entries(statuses), filters.status, "全部状态")}
          ${select("assignee", "处理人筛选", [["unassigned", "未指派"], ...itemOptions(data.users)], filters.assignee, "全部处理人")}
          ${select("environment", "环境筛选", environments.map((value) => [value, value]), filters.environment, "全部环境")}
          <button type="button" class="text-button" data-clear hidden>清除筛选</button>
        </div>
      </div>
      <div id="results"></div>
    </section>`;
  main.querySelector("#filters").addEventListener("input", (event) => {
    if (event.target.name === "search") setFilter(event.target);
  });
  main.querySelector("#filters").addEventListener("change", (event) => {
    if (event.target.tagName === "SELECT") setFilter(event.target);
  });
  updateResults();
}

function setFilter(input) {
  filters[input.name] = input.value;
  updateResults();
}

function empty(iconName, title, text, action = "") {
  return `<div class="empty"><span class="empty-icon">${icon(iconName)}</span><h3>${title}</h3>
    <p>${text}</p>${action}</div>`;
}

function updateResults() {
  const search = filters.search.trim().toLowerCase();
  const active = Boolean(search || filters.status || filters.project || filters.assignee || filters.environment);
  const filtered = data.defects.filter((item) => {
    const text = [issueCode(item.id), item.title, ...defectDetails.map(([key]) => item[key])]
      .join(" ").toLowerCase();
    const assignee = item.assignee_id === null ? "unassigned" : String(item.assignee_id);
    return (!search || text.includes(search))
      && (!filters.status || item.status === filters.status)
      && (!filters.project || String(item.project_id) === filters.project)
      && (!filters.assignee || assignee === filters.assignee)
      && (!filters.environment || item.environment === filters.environment);
  });
  main.querySelector("[data-clear]").hidden = !active;
  main.querySelector("#result-count").textContent = active
    ? `${filtered.length ? `显示 ${filtered.length} 条` : "没有匹配的缺陷"} · 共 ${data.defects.length} 条`
    : "";
  const panel = main.querySelector("#results");
  const columns = Object.entries(statuses).map(([status, label]) => {
    const items = filtered.filter((item) => item.status === status);
    const cards = items.map((item) => `<li><button class="board-card" type="button" data-open="${item.id}">
      <span class="defect-id">${issueCode(item.id)}</span>
      <strong class="board-card-title">${esc(item.title)}</strong>
      <span class="board-card-meta"><span>${esc(item.project_name)}</span><span>${esc(item.environment)}</span></span>
      <span class="board-card-assignee">${person(item.assignee_id, item.assignee_name)}</span>
    </button></li>`);
    return `<section class="board-column" aria-labelledby="lane-${status}">
      <div class="board-column-header"><span class="board-count" aria-label="${items.length} 条缺陷">${items.length}</span>
        <h3 id="lane-${status}">${label}</h3></div>
      <ul class="board-items">${cards.join("")}</ul>
    </section>`;
  });
  panel.innerHTML = `<div class="board-scroll" role="region" aria-label="按状态排列的缺陷" tabindex="0">
    <div class="defect-board">${columns.join("")}</div>
  </div>`;
}

function renderDirectory(page) {
  const meta = pages[page];
  const list = data[page];
  const project = page === "projects";
  const rows = list.map((item) => `<tr>
    <td class="cell-wrap">${project ? esc(item.name) : person(item.id, item.name)}</td>
    ${project ? "" : `<td class="cell-wrap"><span class="project-code">${esc(item.username)}</span></td>`}
    <td class="cell-muted cell-wrap">${project ? `<span class="project-code">${esc(item.code)}</span>` : esc(item.email || "未填写")}</td>
    <td>${item.defect_count}</td>
    <td><div class="row-actions">
      <button class="text-button" type="button" data-edit="${item.id}" aria-label="编辑${esc(item.name)}">编辑</button>
      <button class="text-button is-danger" type="button" data-delete="${item.id}" aria-label="删除${esc(item.name)}">删除</button>
    </div></td>
  </tr>`);
  const body = list.length ? `<div class="table-scroll" tabindex="0" role="region" aria-label="${meta.item}列表">
    <table class="management-table"><thead><tr><th scope="col">${project ? "项目名称" : "姓名"}</th>${project ? "" : '<th scope="col">账号</th>'}<th scope="col">${project ? "项目代号" : "邮箱"}</th><th scope="col">关联缺陷</th><th scope="col">操作</th></tr></thead>
    <tbody>${rows.join("")}</tbody></table></div>` : empty(meta.icon, `还没有${meta.item}`,
    project ? "工单提交时需要选择所属项目。" : "添加用户后，即可将缺陷指派给该用户。");
  main.innerHTML = `${heading(page, `共 ${list.length} ${meta.unit}`)}
    <section class="panel" aria-labelledby="list-title">
      <div class="panel-header panel-title"><h2 id="list-title">${meta.item}列表</h2></div>${body}
    </section>`;
}

function render() {
  if (!account) return;
  const page = pageName();
  document.querySelector("#breadcrumb").textContent = pages[page].name;
  document.title = `${pages[page].name} · Traceit`;
  for (const link of document.querySelectorAll("[data-nav]")) {
    if (link.dataset.nav === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (page === "tokens") {
    renderTokenPage();
    return;
  }
  if (!data) {
    main.setAttribute("aria-busy", "true");
    main.innerHTML = '<p class="loading" role="status">正在读取工单数据…</p>';
    load();
    return;
  }
  if (page === "defects") renderDefects();
  else renderDirectory(page);
}

async function refresh() {
  const currentAccount = account;
  const result = await request("workspace");
  if (account !== currentAccount) return;
  data = result;
  if (filters.project && !data.projects.some(({ id }) => String(id) === filters.project)) filters.project = "";
  if (filters.assignee && filters.assignee !== "unassigned" && !data.users.some(({ id }) => String(id) === filters.assignee)) filters.assignee = "";
  if (filters.environment && !data.defects.some(({ environment }) => environment === filters.environment)) filters.environment = "";
  main.setAttribute("aria-busy", "false");
  if (pageName() !== "tokens") render();
}

async function load() {
  try {
    await refresh();
  } catch {
    if (!account || pageName() === "tokens") return;
    main.setAttribute("aria-busy", "false");
    main.innerHTML = empty("ticket", "暂时无法读取数据", "请确认 Traceit 服务正在运行。",
      `<button class="button" type="button" data-retry>重试</button>`);
  }
}

function dialogHeader(id, title, actions = "") {
  return `<header class="dialog-header"><div><h2 id="${id}">${title}</h2></div>
    <div class="dialog-header-actions">${actions}
      <button class="button icon-button" type="button" data-close aria-label="关闭">${icon("close")}</button>
    </div></header>`;
}

function statusPicker(status) {
  const options = Object.entries(statuses).map(([target, label]) => {
    const allowed = nextStatuses[status].includes(target);
    const optionLabel = target === "open" && allowed ? "重新打开" : label;
    return `<li>
      <button class="popover-option" type="button" data-transition="${target}"
        ${allowed ? "" : "disabled"}
        ${target === status ? 'aria-current="true"' : ""}>
        ${optionLabel}${target === status ? '<span class="current-status">当前</span>' : ""}
      </button></li>`;
  });
  return `<details class="detail-popover" data-detail-popover>
    <summary class="pill tone-${status} status-trigger" aria-label="切换状态，当前${statuses[status]}" data-status-trigger>
      ${statuses[status]}
    </summary>
    <ul class="popover-list" aria-label="缺陷状态">${options.join("")}</ul>
  </details>`;
}

function defectImageUrl(defectId, imageId) {
  return `/api/defects/${defectId}/images/${imageId}`;
}

function imageGallery(images, baseUrl) {
  if (!images?.length) return "";
  return `<div class="defect-images">${images.map((image) => {
    const url = `${baseUrl}/${image.id}`;
    return `<a href="${url}" target="_blank" rel="noopener" title="${esc(image.name)}">
      <img src="${url}" alt="${esc(image.name)}" loading="lazy"></a>`;
  }).join("")}</div>`;
}

function renderDetail(item, { resetComment = false } = {}) {
  const savedForm = resetComment ? null : detail.querySelector(`#comment-form[data-defect-id="${item.id}"]`);
  const actions = `<details class="detail-popover" data-detail-popover>
    <summary class="button icon-button more-trigger" aria-label="更多操作"><span aria-hidden="true">⋯</span></summary>
    <ul class="popover-list header-popover-list" aria-label="更多操作">
      <li><button class="popover-option" type="button" data-detail-edit>编辑缺陷</button></li>
      <li><button class="popover-option is-danger" type="button" data-detail-delete>删除缺陷</button></li>
    </ul>
  </details>`;
  const history = item.history.map((event) => {
    const action = event.from_status
      ? `将${statuses[event.from_status]}转为${statuses[event.to_status]}`
      : "创建了缺陷";
    const summary = event.actor ? `${esc(event.actor)} ${action}` : `${action}（操作者未记录）`;
    return `<li><span>${summary}</span><time class="cell-muted">${date(event.created_at)}</time>
      ${event.note ? `<p class="history-note">${esc(event.note)}</p>` : ""}</li>`;
  });
  const fields = defectDetails.map(([key, label]) => {
    const images = (item.images ?? []).filter((image) => image.field === key);
    if (!item[key] && !images.length) return "";
    return `<div><h3>${label}</h3>${item[key] ? `<p class="description">${esc(item[key])}</p>` : ""}
      ${imageGallery(images, `/api/defects/${item.id}/images`)}</div>`;
  }).filter(Boolean);
  const comments = item.comments.map((comment) => `<li>
    <div class="comment-heading"><strong>${esc(comment.author)}${comment.source === "mcp" ? " · MCP" : ""}</strong>
      <time class="cell-muted">${date(comment.created_at)}</time></div>
    ${comment.body ? `<p class="description">${esc(comment.body)}</p>` : ""}
    ${imageGallery(comment.images, `/api/defects/${item.id}/comments/${comment.id}/images`)}
  </li>`);
  detail.innerHTML = `${dialogHeader("detail-title", `<span class="defect-id">${issueCode(item.id)}</span>${esc(item.title)}`, actions)}
    <div class="dialog-body">
      <dl class="details-list">
        <div><dt>项目</dt><dd>${esc(item.project_name)}</dd></div>
        <div><dt>环境</dt><dd>${esc(item.environment)}</dd></div>
        <div><dt>处理人</dt><dd>${person(item.assignee_id, item.assignee_name)}</dd></div>
        <div><dt>状态</dt><dd>${statusPicker(item.status)}<p class="form-error" data-status-error role="alert"></p></dd></div>
        <div><dt>创建时间</dt><dd>${date(item.created_at)}</dd></div>
        <div><dt>更新时间</dt><dd>${date(item.updated_at)}</dd></div>
      </dl>
      ${fields.length ? `<section class="defect-result-fields" aria-label="复现与结果">${fields.join("")}</section>` : ""}
      <section><h3>评论</h3>
        ${comments.length ? `<ol class="comments">${comments.join("")}</ol>` : '<p class="cell-muted">暂无评论</p>'}
        <form id="comment-form" class="comment-form" data-defect-id="${item.id}">
          <div class="field" data-comment-image-picker>
            <label for="comment-body">发表评论</label>
            <textarea id="comment-body" name="body" maxlength="5000" placeholder="补充复现信息、验收反馈或修复说明"></textarea>
            ${imagePickerControls("为评论插入图片")}
          </div>
          <p class="form-error" data-comment-error role="alert"></p>
          <button type="submit" class="button primary">发表评论</button>
        </form>
      </section>
      <section><h3>流转记录</h3><ol class="history">${history.join("")}</ol></section>
    </div>`;
  const newForm = detail.querySelector("#comment-form");
  if (savedForm) {
    newForm.replaceWith(savedForm);
  } else {
    clearImageDrafts(commentImageDrafts);
    bindImagePicker(newForm.querySelector("[data-comment-image-picker]"), detail, commentImageDrafts);
  }
}

async function showDetail(id) {
  requestedDefectId = id;
  const opening = !detail.open;
  if (opening) {
    clearImageDrafts(commentImageDrafts);
    detail.innerHTML = `${dialogHeader("detail-title", "缺陷详情")}<p class="dialog-body loading" role="status">正在读取详情…</p>`;
    detail.showModal();
  }
  try {
    const item = await request(`defects/${id}`);
    if (!detail.open || requestedDefectId !== id) return;
    currentDefect = item;
    renderDetail(item);
    if (opening) detail.querySelector("[data-close]").focus();
  } catch (error) {
    if (!detail.open || requestedDefectId !== id) return;
    currentDefect = undefined;
    clearImageDrafts(commentImageDrafts);
    detail.innerHTML = `${dialogHeader("detail-title", "缺陷详情")}<p class="dialog-body form-error" role="alert">${esc(error.message)}</p>`;
  }
}

function input(label, name, value, limit, attributes = "required") {
  return `<label class="field">${label}<input name="${name}" value="${esc(value)}" maxlength="${limit}" ${attributes}></label>`;
}

function editorFields(page, item) {
  if (page === "projects") return `
    ${input("项目名称", "name", item.name, 60)}
    <label class="field">项目代号<input name="code" value="${esc(item.code)}" maxlength="12" required pattern="[A-Za-z][A-Za-z0-9]{0,11}" placeholder="例如 APP">
    <small>以英文字母开头，最多 12 位字母或数字。</small></label>`;
  if (page === "users") return `
    ${input("姓名", "name", item.name, 40)}
    <label class="field">账号
      <input name="username" value="${esc(item.username)}" maxlength="16" autocomplete="off"
        ${item.id ? "readonly" : 'required pattern="[A-Za-z0-9][A-Za-z0-9_.\\-]{0,15}"'}>
      ${item.id ? "" : "<small>默认密码和账号相同。</small>"}
    </label>
    ${input("邮箱（选填）", "email", item.email, 254, 'type="email"')}`;
  const environments = [...new Set([...suggestedEnvironments, ...data.defects.map(({ environment }) => environment)])];
  return `
    ${input("缺陷标题", "title", item.title, 120)}
    ${defectDetails.map(([key, label, placeholder]) => `<div class="field" data-image-field="${key}">
      <label for="defect-${key}">${label}</label>
      <textarea id="defect-${key}" name="${key}" maxlength="5000" placeholder="${placeholder}">${esc(item[key])}</textarea>
      ${imagePickerControls(`为${label}插入图片`)}
    </div>`).join("")}
    <label class="field">项目${select("project_id", "项目", itemOptions(data.projects), item.project_id, "请选择项目", true)}</label>
    ${input("环境", "environment", item.environment, 40, 'list="environments" required placeholder="选择或输入环境"')}
    <datalist id="environments">${environments.map((value) => `<option value="${esc(value)}"></option>`).join("")}</datalist>
    <label class="field">处理人${select("assignee_id", "处理人", itemOptions(data.users), item.assignee_id, "未指派")}</label>`;
}

function imagePickerControls(label) {
  return `<div class="image-controls">
    <button class="button" type="button" data-image-picker aria-label="${label}">插入图片</button>
    <input type="file" accept="${imageTypes.join(",")}" multiple hidden>
    <small>也可直接粘贴图片，单张最多 2 MB。</small>
  </div>
  <div class="defect-images"></div>
  <p class="image-error" role="alert"></p>`;
}

function readImageData(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",", 2)[1]);
    reader.onerror = () => reject(new Error(`无法读取图片「${file.name}」。`));
    reader.readAsDataURL(file);
  });
}

function clearImageDrafts(drafts) {
  for (const draft of drafts) URL.revokeObjectURL(draft.preview);
  drafts.clear();
}

function encodeImageDrafts(drafts) {
  return Promise.all([...drafts].map(async ({ field, file }) => ({
    field, name: file.name, data: await readImageData(file),
  })));
}

function bindImagePicker(fieldset, dialog, added, { existingCount = () => 0 } = {}) {
  const field = fieldset.dataset.imageField;
  const picker = fieldset.querySelector('[type="file"]');
  const button = fieldset.querySelector("[data-image-picker]");
  const gallery = fieldset.querySelector(".defect-images");
  const error = fieldset.querySelector(".image-error");

  function addPreview(src, name, remove) {
    const figure = document.createElement("figure");
    figure.innerHTML = `<img src="${src}" alt="${esc(name)}"><figcaption>
      <button class="button" type="button" aria-label="移除图片 ${esc(name)}">移除</button></figcaption>`;
    figure.querySelector("button").addEventListener("click", () => {
      remove();
      figure.remove();
      error.textContent = "";
      button.focus();
    });
    gallery.append(figure);
  }

  function addFiles(files) {
    if (dialog.dataset.pending) return;
    error.textContent = "";
    for (const file of files) {
      if (existingCount() + added.size >= maxImages) {
        error.textContent = `最多插入 ${maxImages} 张图片。`;
        break;
      }
      if (file.type && !imageTypes.includes(file.type)) {
        error.textContent = "请选择 PNG、JPEG、GIF 或 WebP 图片。";
        continue;
      }
      if (!file.size || file.size > maxImageBytes) {
        error.textContent = "请选择大小不超过 2 MB 的有效图片。";
        continue;
      }
      const draft = { field, file, preview: URL.createObjectURL(file) };
      added.add(draft);
      addPreview(draft.preview, file.name, () => {
        URL.revokeObjectURL(draft.preview);
        added.delete(draft);
      });
    }
  }

  button.addEventListener("click", () => picker.click());
  picker.addEventListener("change", () => {
    addFiles(picker.files);
    picker.value = "";
  });
  fieldset.querySelector("textarea").addEventListener("paste", (event) => {
    const files = [...(event.clipboardData?.files ?? [])].filter((file) => file.type.startsWith("image/"));
    if (files.length) {
      if (!event.clipboardData.getData("text/plain")) event.preventDefault();
      addFiles(files);
    }
  });
  return addPreview;
}

function editDefectImages(form, item) {
  const existing = item.images ?? [];
  const added = new Set();
  const removed = [];
  editor.addEventListener("close", () => clearImageDrafts(added), { once: true });

  for (const fieldset of form.querySelectorAll("[data-image-field]")) {
    const addPreview = bindImagePicker(fieldset, editor, added, {
      existingCount: () => existing.length - removed.length,
    });
    for (const image of existing.filter((image) => image.field === fieldset.dataset.imageField)) {
      addPreview(defectImageUrl(item.id, image.id), image.name, () => removed.push(image.id));
    }
  }

  return async () => ({ images: await encodeImageDrafts(added), remove_image_ids: removed });
}

function openEditor(page, item = {}, afterSave) {
  if (page === "defects" && !data.projects.length) {
    openEditor("projects", {}, () => openEditor("defects"));
    return;
  }
  const title = `${item.id ? "编辑" : "新建"}${pages[page].item}`;
  editor.innerHTML = `${dialogHeader("editor-title", title)}<form>
    <div class="dialog-body"><div class="form-fields">${editorFields(page, item)}</div><p class="form-error" role="alert"></p></div>
    <div class="dialog-footer"><button class="button" type="button" data-close>取消</button>
      <button class="button primary" type="submit">${item.id ? "保存修改" : "创建"}</button></div>
  </form>`;
  const form = editor.querySelector("form");
  const imageChanges = page === "defects" ? editDefectImages(form, item) : null;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(form));
    if (page === "defects") {
      payload.project_id = Number(payload.project_id);
      payload.assignee_id = payload.assignee_id ? Number(payload.assignee_id) : null;
    }
    const saved = await mutate(editor, async () => {
      if (imageChanges) Object.assign(payload, await imageChanges());
      return request(item.id ? `${page}/${item.id}` : page, { method: item.id ? "PATCH" : "POST", payload });
    });
    if (!saved) return;
    editor.close();
    const refreshed = await refreshAfterChange(item.id ? "已保存修改" : `已新建${pages[page].item}`);
    if (afterSave && refreshed) afterSave();
    if (page === "defects") await showDetail(saved.id);
  });
  editor.showModal();
  editor.querySelector("input").focus();
}

async function mutate(dialog, operation, errorSelector = ".form-error") {
  if (dialog.dataset.pending) return null;
  const buttons = [...dialog.querySelectorAll("button")].filter((button) => !button.disabled);
  const alert = dialog.querySelector(errorSelector);
  alert.textContent = "";
  dialog.dataset.pending = "true";
  for (const button of buttons) button.disabled = true;
  try {
    return await operation();
  } catch (error) {
    alert.textContent = error.message;
    return null;
  } finally {
    delete dialog.dataset.pending;
    for (const button of buttons) button.disabled = false;
  }
}

async function refreshAfterChange(message) {
  try {
    await refresh();
    notify(message);
    return true;
  } catch {
    notify(`${message}，列表刷新失败，请重新加载页面。`);
    return false;
  }
}

function confirmDelete(page, item) {
  const title = `删除${pages[page].item}`;
  confirmation.innerHTML = `${dialogHeader("confirmation-title", title)}
    <div class="dialog-body"><p>确定删除「${esc(item.title || item.name)}」吗？</p><p class="form-error" role="alert"></p></div>
    <div class="dialog-footer"><button class="button" type="button" data-close>取消</button>
    <button class="button danger" type="button" data-confirm>删除</button></div>`;
  confirmation.querySelector("[data-confirm]").addEventListener("click", async () => {
    const deleted = await mutate(confirmation, () => request(`${page}/${item.id}`, { method: "DELETE" }));
    if (!deleted) return;
    confirmation.close();
    if (page === "defects") detail.close();
    await refreshAfterChange(`已删除${pages[page].item}`);
  });
  confirmation.showModal();
}

for (const dialog of [editor, detail, confirmation]) {
  dialog.addEventListener("click", (event) => {
    if (event.target.closest("[data-close]")) dialog.close();
  });
  dialog.addEventListener("cancel", (event) => {
    if (dialog.dataset.pending) event.preventDefault();
  });
}

detail.addEventListener("submit", async (event) => {
  if (event.target.id !== "comment-form" || !currentDefect) return;
  event.preventDefault();
  const { id } = currentDefect;
  const body = event.target.elements.body.value.trim();
  const updated = await mutate(detail, async () => {
    if (!body && !commentImageDrafts.size) throw new Error("请填写评论或插入图片。");
    const images = await encodeImageDrafts(commentImageDrafts);
    return request(`defects/${id}/comments`, { method: "POST", payload: { body, images } });
  }, "[data-comment-error]");
  if (updated && detail.open && requestedDefectId === id) {
    currentDefect = updated;
    renderDetail(updated, { resetComment: true });
    detail.querySelector("#comment-form textarea").focus();
    notify("评论已发布");
  }
});

detail.addEventListener("close", () => {
  if (!detail.open) clearImageDrafts(commentImageDrafts);
});

detail.addEventListener("cancel", (event) => {
  const menu = detail.querySelector("[data-detail-popover][open]");
  if (!menu) return;
  event.preventDefault();
  menu.open = false;
  menu.querySelector("summary").focus();
});

detail.addEventListener("click", (event) => {
  const selectedMenu = event.target.closest("[data-detail-popover]");
  for (const menu of detail.querySelectorAll("[data-detail-popover][open]")) {
    if (menu !== selectedMenu) menu.open = false;
  }
  if (detail.dataset.pending && selectedMenu) {
    event.preventDefault();
    return;
  }
  const button = event.target.closest("button");
  if (!button || !selectedMenu || !currentDefect) return;
  selectedMenu.open = false;
  selectedMenu.querySelector("summary").focus();
  if (button.hasAttribute("data-detail-edit")) openEditor("defects", currentDefect);
  if (button.hasAttribute("data-detail-delete")) confirmDelete("defects", currentDefect);
  if (button.dataset.transition) moveDefect(button.dataset.transition);
});

async function moveDefect(target) {
  const { id, status } = currentDefect;
  let conflict = false;
  const updated = await mutate(detail, async () => {
    try {
      return await request(`defects/${id}/transitions`, {
        method: "POST", payload: { from_status: status, to_status: target },
      });
    } catch (error) {
      conflict = error.status === 409;
      throw error;
    }
  }, "[data-status-error]");
  if (!detail.open || requestedDefectId !== id) return;
  if (updated) {
    currentDefect = updated;
    renderDetail(updated);
    const commentBox = detail.querySelector("#comment-form textarea");
    const focusTarget = updated.status === "open"
      ? commentBox
      : detail.querySelector("[data-status-trigger]");
    focusTarget.focus();
    await refreshAfterChange(`状态已更新为${statuses[updated.status]}`);
  } else if (conflict) {
    await showDetail(id);
    await refreshAfterChange("缺陷状态已更新，请按当前状态操作。");
    if (detail.open && requestedDefectId === id && currentDefect) {
      detail.querySelector("[data-status-error]").textContent = "缺陷状态已更新，请按当前状态操作。";
      detail.querySelector("[data-status-trigger]").focus();
    }
  }
}

main.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button?.hasAttribute("data-retry")) {
    load();
    return;
  }
  if (button?.hasAttribute("data-board-refresh")) {
    button.disabled = true;
    refreshAfterChange("看板已刷新").finally(() => {
      button.disabled = false;
      main.querySelector("[data-board-refresh]")?.focus();
    });
    return;
  }
  if (button?.dataset.create) openEditor(button.dataset.create);
  if (button?.hasAttribute("data-clear")) {
    filters = { ...emptyFilters };
    main.querySelectorAll("#filters input, #filters select").forEach((input) => { input.value = ""; });
    updateResults();
    main.querySelector('input[name="search"]').focus();
  }
  const openId = button?.dataset.open;
  if (openId) showDetail(Number(openId));
  if (button?.dataset.edit || button?.dataset.delete) {
    const page = pageName();
    const id = Number(button.dataset.edit || button.dataset.delete);
    const item = data[page].find((record) => record.id === id);
    if (button.dataset.edit) openEditor(page, item);
    else confirmDelete(page, item);
  }
});

window.addEventListener("hashchange", render);
restoreAccount();
