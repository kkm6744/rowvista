(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const icons = {
    plus: "M5 12h14M12 5v14",
    minus: "M5 12h14",
    edit: "M4 16 16 4q2-2 4 0t0 4L8 20H4zM14 6l4 4",
    columns: "M3 5h18v14H3zM9 5v14M15 5v14",
    search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6",
    left: "m15 6-6 6 6 6",
    right: "m9 6 6 6-6 6",
    down: "m6 9 6 6 6-6",
    close: "M6 6l12 12M18 6 6 18",
    arrow: "M3 12h18m-6-6 6 6-6 6",
    go: "M5 19 19 5M7 5h12v12",
    rows: "M3 4h18v16H3ZM3 9h18M3 14h18M9 4v16",
    folder: "M3 18V5h7l3 3h7v3M3 19l3-8h16l-3 8H3Z",
    globe: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2q-9 10 0 20 9-10 0-20",
    shield: "M12 2 3 6q0 12 9 16 9-4 9-16ZM8 12l3 3 5-6",
    download: "M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5",
  };
  const icon = (name, size = 16) =>
    `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
  const escape = (value) =>
    String(value).replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const num = (v) => v.toLocaleString("en-US");
  const query = new URLSearchParams(location.search);
  let zh = (query.get("lang") || navigator.language).startsWith("zh");
  const t = (en, cn) => (zh ? cn : en);
  const names = () => ({
    added: t("Added", "新增"),
    removed: t("Removed", "删除"),
    changed: t("Changed", "修改"),
    schema: t("Schema", "列变动"),
  });
  const metrics = { added: "plus", removed: "minus", changed: "edit", schema: "columns" };
  let demo = document.body.dataset.mode === "demo";
  let doc = checkedDocument(JSON.parse($("payload").textContent));
  let index = doc.reports.length - 1,
    filter = "",
    column = "",
    page = 0;
  let report,
    visible = [];
  const pageSize = 8;
  const across = () => t("Before", "变更前");
  const after = () => t("After", "变更后");
  const label = (id) => {
    const rev = doc.versions.find((r) => r.id === id);
    return rev?.label ? `v${id} · ${rev.label}` : "v" + id;
  };
  const rangeName = (r) =>
    r.range.length ? r.range.map(label).join("   →   ") : across() + "   →   " + after();
  const arrow = (name, id, title, off) =>
    `<button class="quiet" id="${id}" aria-label="${title}" ${off ? "disabled" : ""}>${icon(name)}</button>`;
  function switchReview(i, metric = "") {
    index = i;
    filter = metric;
    column = "";
    page = 0;
    $("search").value = "";
    render();
  }
  function drawRange() {
    if (!doc.series) {
      $("range").innerHTML = `<span class="rangeText">${escape(rangeName(report))}</span>`;
      return;
    }
    $("range").innerHTML =
      arrow("left", "earlier", t("Previous comparison", "上一期"), index === 0) +
      `<label class="choice"><select aria-label="${t("Revisions", "选择版本")}" id="period">${doc.reports.map((r, i) => `<option value="${i}" ${i === index ? "selected" : ""}>${escape(rangeName(r))}</option>`).join("")}</select>${icon("down")}</label>` +
      arrow("right", "later", t("Next comparison", "下一期"), index === doc.reports.length - 1);
    $("earlier").onclick = () => switchReview(index - 1);
    $("later").onclick = () => switchReview(index + 1);
    $("period").onchange = (e) => switchReview(Number(e.target.value));
  }
  function chart() {
    const series = doc.versions,
      values = series.map((v) => v.rows);
    const min = Math.min(...values),
      max = Math.max(...values);
    const step = Math.max(1, Math.ceil((max - min) / 8));
    const low = Math.max(0, Math.floor(min / step) * step - step);
    const high = low + Math.ceil((max - low + 1) / 2 / step) * step * 2;
    const x = (i) => (1000 * i) / (series.length - 1);
    const y = (value) => (100 * (high - value)) / (high - low);
    const line = values.map((v, i) => `${x(i)},${y(v)}`).join(" ");
    const axes = [high, (high + low) / 2, low]
      .map((v, i) => `<span class="axis" style="top:${50 * i}%">${num(v)}</span>`)
      .join("");
    const points = series
      .map((v, i) => {
        const txt = label(v.id) + " · " + num(v.rows);
        const display = demo ? v.label.replace("May ", "") : "v" + v.id;
        const pointLabel =
          demo && i === 0 && window.innerWidth >= 661 ? t("May 1", "5月1日") : display;
        const dense =
          series.length > 14 && i % Math.ceil(series.length / 10) !== 0 && i !== series.length - 1;
        return `<button class="point ${i === index + 1 ? "selected" : ""}" aria-label="${escape(txt)}" style="left:${x(i) / 10}%;width:${Math.min(60, 98 / (series.length - 1))}%;--ratio:${y(v.rows) / 100}" data-i="${i}">
      <span class="dot"></span><span class="pointLabel">${dense ? "" : escape(pointLabel)}</span><span class="tip">${escape(txt)}</span></button>`;
      })
      .join("");
    return `<div class="chart"><div class="grid">${axes}</div><div class="curve"><svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">
   <defs><linearGradient id="fade" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#6672ef" stop-opacity=".21"/><stop offset="1" stop-color="#6672ef" stop-opacity=".015"/></linearGradient></defs>
   <polygon points="0,100 ${line} 1000,100" fill="url(#fade)"/>
   <polyline points="${line}" fill="none" stroke="#5668ee" stroke-width="2.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>
  </svg></div><div class="chartButtons">${points}</div></div>`;
  }
  function drawTrend() {
    const a = report.before.rows,
      b = report.after.rows;
    const change = `<span class="pill ${b >= a ? "good" : "removed"}">${b > a ? "+" : ""}${num(b - a)}</span>`;
    const total = `<div class="total"><div class="eyebrow">${icon("rows")}${t("Total rows", "总行数")}</div>
    <div class="big">${num(b)}</div><div class="legend">${change}<span class="muted">${t("from", "上期")} ${num(a)}</span></div></div>`;
    const pair = () =>
      `<div class="pair">${[a, b].map((n, i) => `<span>${i ? after() : across()}</span><span class="track"><span class="bar" style="width:${(n * 100) / Math.max(1, a, b)}%"></span></span><b>${num(n)}</b>`).join("")}</div>`;
    $("trend").innerHTML = total + (doc.series ? chart() : pair());
    $("trend")
      .querySelectorAll(".point")
      .forEach((btn) => {
        btn.onclick = () => switchReview(Math.max(0, Number(btn.dataset.i) - 1));
      });
  }
  // The same comparison can cross more than one limit. Visit it only once.
  function drawBreaches() {
    const panel = $("breaches");
    panel.replaceChildren();
    panel.hidden = !doc.series || !doc.reports.some((r) => Object.keys(r.policy.max).length);
    if (panel.hidden) return;

    const first = new Map();
    const stops = [];
    doc.reports.forEach((r, i) => {
      const over = Object.keys(r.policy.max).filter((k) => r.counts[k] > r.policy.max[k]);
      if (over.length) stops.push(i);
      for (const k of over) if (!first.has(k)) first.set(k, i);
    });
    if (!stops.length) {
      panel.textContent = t("No limits exceeded in this timeline.", "时间线内没有超限记录。");
      return;
    }

    const previous = stops.filter((i) => i < index).at(-1);
    const next = stops.find((i) => i > index);
    panel.innerHTML = `<div class="line"><h2>${t("First over limit", "首次超限")}</h2>
      <div class="controls">${arrow("left", "prevBreach", t("Previous breach", "上次超限"), previous === undefined)}
      <span aria-live="polite">${t("Over limit", "超限")} ${stops.includes(index) ? stops.indexOf(index) + 1 + " / " : ""}${stops.length}</span>
      ${arrow("right", "nextBreach", t("Next breach", "下次超限"), next === undefined)}</div></div>
      <div class="firsts"></div>`;
    for (const [key, i] of first) {
      const r = doc.reports[i];
      const button = document.createElement("button");
      button.dataset.first = key;
      button.innerHTML = `<b>${names()[key]}</b><span>v${r.range[0]} → v${r.range[1]}</span><span>${num(r.counts[key])} &gt; ${num(r.policy.max[key])}</span>`;
      button.onclick = () => {
        switchReview(i, key);
        panel.querySelector(`[data-first="${key}"]`).focus({ preventScroll: true });
      };
      panel.querySelector(".firsts").append(button);
    }
    for (const [id, other, target, shortcut] of [
      ["prevBreach", "nextBreach", previous, "["],
      ["nextBreach", "prevBreach", next, "]"],
    ]) {
      const button = $(id);
      button.title = button.getAttribute("aria-label") + " (" + shortcut + ")";
      button.setAttribute("aria-keyshortcuts", shortcut);
      button.onclick = () => {
        switchReview(target);
        ($(id).disabled ? $(other) : $(id)).focus({ preventScroll: true });
      };
    }
  }

  function setFilter(type = "", field = "") {
    filter = type;
    column = field;
    page = 0;
    $("search").value = "";
    drawMetrics();
    drawFields();
    drawRows();
  }
  function drawMetrics() {
    $("metrics").innerHTML = Object.entries(metrics)
      .map(([k, symbol]) => {
        const limit = report.policy.max[k],
          exceeded = report.exceeded.includes(k);
        return `<button class="metric ${k}" data-metric="${k}" aria-pressed="${filter === k}">
      <span class="symbol">${icon(symbol, 19)}</span><span class="label">${names()[k]}</span><strong>${num(report.counts[k])}</strong>
      ${limit === undefined ? "" : `<span class="cap ${exceeded ? "alert" : ""}">${exceeded ? "↑ " : ""}${t("Limit", "上限")} ${num(limit)}</span>`}</button>`;
      })
      .join("");
    $("metrics")
      .querySelectorAll("button")
      .forEach(
        (btn) =>
          (btn.onclick = () =>
            setFilter(filter === btn.dataset.metric && !column ? "" : btn.dataset.metric)),
      );
  }
  function drawFields() {
    const columns = Object.entries(report.by_column).sort((a, b) => b[1] - a[1]);
    $("fields").innerHTML =
      `<h2>${t("Changed columns", "修改涉及的列")}</h2><p class="muted">${t("Edited rows per column", "每列涉及的修改行数")}</p>` +
      (columns
        .map(
          (
            [k, n],
            i,
          ) => `<button class="field" data-field="${i}" aria-pressed="${column === k}" title="${escape(k)}">
    <span>${escape(k)}</span><span class="track"><span class="bar" style="width:${(100 * n) / Math.max(1, columns[0][1])}%"></span></span><span>${num(n)}</span></button>`,
        )
        .join("") || `<p class="empty">${t("No cell edits", "没有单元格修改")}</p>`);
    $("fields")
      .querySelectorAll("button")
      .forEach(
        (btn) =>
          (btn.onclick = () => {
            const name = columns[Number(btn.dataset.field)][0];
            if (column === name) setFilter();
            else setFilter("changed", name);
          }),
      );
  }
  function drawPolicy() {
    const p = report.policy,
      n = report.exceeded.length;
    const limits = Object.entries(p.max);
    const status = n
      ? zh
        ? `${n} 项超限`
        : `${n} over limit`
      : limits.length
        ? t("Passed", "通过")
        : t("No limits", "无上限");
    const line = (name, values) =>
      values.length ? `<dt>${name}</dt><dd>${values.map(escape).join(" · ")}</dd>` : "";
    $("policy").innerHTML =
      `<div class="line"><h2>${t("Review rules", "核对规则")}</h2><span class="pill ${n ? "warn" : limits.length ? "good" : ""}">${status}</span></div>
    <dl>${line(t("Key", "主键"), p.key)}${line(t("Ignored", "忽略"), p.ignore)}${line(t("Masked", "脱敏"), p.mask)}
    ${line(
      t("Tolerance", "容差"),
      Object.entries(p.tolerance).map(([k, v]) => k + " ±" + v),
    )}
    ${limits.map(([k, v]) => line(names()[k], [num(report.counts[k]) + " / " + num(v) + (report.exceeded.includes(k) ? " ↑" : "")])).join("")}</dl>`;
  }
  function cell(value, cls) {
    if (value === null) return '<span class="muted">—</span>';
    return `<span class="cell ${cls}">${value === "" ? t("(empty)", "（空值）") : escape(value)}</span>`;
  }
  function keyText(e) {
    return report.policy.key.map((k) => (Object.hasOwn(e.key, k) ? e.key[k] : "")).join(" · ");
  }
  function rowHTML(e, i) {
    const field = e.fields.find((f) => f.name === column) || e.fields[0];
    let name = field ? escape(field.name) : "—";
    if (e.fields.length > 1) name += ` <small class="muted">+${e.fields.length - 1}</small>`;
    const key = filter === "schema" ? t("Table", "表结构") : escape(keyText(e));
    return `<tr data-row="${i}"><td><span class="tag ${e.kind}">${icon(metrics[e.kind], 12)}${names()[e.kind]}</span></td>
    <td><button class="key" title="${key}">${key}</button></td><td>${name}</td>
    <td>${cell(field?.before ?? null, "old")}</td><td>${icon("arrow", 14)}</td><td>${cell(field?.after ?? null, "new")}</td><td>${icon("right", 14)}</td></tr>`;
  }
  function show(title, html) {
    $("modalTitle").textContent = title;
    $("content").innerHTML = html;
    $("modal").showModal();
    $("modal").scrollTop = 0;
  }
  function detail(e) {
    const keys =
      filter === "schema"
        ? ""
        : report.policy.key
            .map(
              (k) =>
                `<dt>${escape(k)}</dt><dd>${escape(Object.hasOwn(e.key, k) ? e.key[k] : "")}</dd>`,
            )
            .join("");
    const fields = e.fields
      .map(
        (f) =>
          `<div class="detail"><strong>${escape(f.name)}</strong><div class="values">${cell(f.before, "old")}${icon("arrow")}${cell(f.after, "new")}</div></div>`,
      )
      .join("");
    show(
      filter === "schema" ? t("Schema change", "列变动") : t("Row details", "行详情"),
      `<div class="line"><span class="tag ${e.kind}">${names()[e.kind]}</span><span class="muted">${escape(rangeName(report))}</span></div><dl>${keys}</dl><br><div class="line muted">${across()}<span>${after()}</span></div>${fields}`,
    );
    if (
      doc.series &&
      filter !== "schema" &&
      !report.policy.key.some((k) => report.policy.mask.includes(k))
    ) {
      const key = report.policy.key;
      const matches = [];
      for (const [i, r] of doc.reports.entries()) {
        if (i === index || key.some((k) => r.policy.mask.includes(k))) continue;
        const event = r.events.find((v) =>
          key.every((k) => Object.hasOwn(v.key, k) && v.key[k] === e.key[k]),
        );
        if (event) matches.push({ i, event });
      }
      if (matches.length) {
        const block = document.createElement("section");
        block.className = "detail";
        block.innerHTML =
          "<strong>" + t("Same key in other samples", "其他版本样本中的同一主键") + "</strong>";
        for (const match of matches) {
          const button = document.createElement("button");
          button.className = "jump outlined";
          button.textContent = rangeName(doc.reports[match.i]) + " · " + names()[match.event.kind];
          button.onclick = () => {
            $("modal").close();
            switchReview(match.i);
            detail(match.event);
          };
          block.append(button);
        }
        $("content").append(block);
      }
    }
  }
  function drawRows() {
    const schema = filter === "schema";
    const q = $("search").value.toLocaleLowerCase();
    const c = report.counts;
    const total = filter ? c[filter] : c.added + c.removed + c.changed;
    const source = schema
      ? ["added", "removed"].flatMap((kind) =>
          report.schema[kind].map((name) => ({
            kind,
            key: {},
            fields: [
              {
                name,
                before: kind === "removed" ? name : null,
                after: kind === "added" ? name : null,
              },
            ],
          })),
        )
      : report.events;
    visible = source.filter(
      (e) =>
        (schema || !filter || filter === e.kind) &&
        (!column || e.fields.some((f) => f.name === column)) &&
        (!q ||
          [...Object.values(e.key), ...e.fields.flatMap((f) => [f.name, f.before, f.after])].some(
            (v) => v !== null && v.toLocaleLowerCase().includes(q),
          )),
    );
    const n = visible.length;
    const truncated =
      !schema && (filter ? report.counts[filter] > report.sample_limit : report.truncated);
    $("reviewTitle").textContent = schema
      ? t("Column changes", "列变动")
      : t("Row changes", "行变动");
    $("reset").hidden = !filter && !q;
    $("reset").style.display = filter || q ? "inline-flex" : "none";
    $("reset").innerHTML =
      escape(column || names()[filter] || t("Clear", "清除")) + icon("close", 13);
    const hint = truncated
      ? `<div class="sample">${zh ? `本报告每类至多展示 ${report.sample_limit} 行，筛选和搜索仅覆盖样本。全量变动 ${num(total)} 行。` : `Up to ${report.sample_limit} samples per type. Filters search samples only. ${num(total)} total changes.`}</div>`
      : "";
    const head = [
      t("Type", "类型"),
      t("Key", "主键"),
      t("Column", "列名"),
      across(),
      "",
      after(),
      "",
    ]
      .map((name, i) => `<th style="width:${[18, 23, 17, 16, 5, 16, 5][i]}%">${name}</th>`)
      .join("");
    const start = page * pageSize;
    const table = `<table><thead><tr>${head}</tr></thead><tbody>${visible
      .slice(start, start + pageSize)
      .map((e, i) => rowHTML(e, start + i))
      .join("")}</tbody></table>`;
    const empty =
      q || column
        ? t("No matching entries", "没有匹配结果")
        : truncated
          ? t("No samples included", "未包含样本")
          : t("No changes in this view", "此视图中没有变化");
    $("rows").innerHTML = hint + (n ? table : `<div class="empty">${empty}</div>`);
    $("rows")
      .querySelectorAll("tr[data-row]")
      .forEach((tr) => (tr.onclick = () => detail(visible[Number(tr.dataset.row)])));
    $("pager").innerHTML =
      `<span>${n ? num(start + 1) + "–" + num(Math.min(n, start + pageSize)) + " / " : ""}${num(n)} ${schema ? t("columns", "列") : t("rows", "行")}</span>
   <div class="controls">${arrow("left", "back", t("Previous page", "上一页"), !page)}${page + 1} / ${Math.max(1, Math.ceil(n / pageSize))}${arrow("right", "forward", t("Next page", "下一页"), start + pageSize >= n)}</div>`;
    $("back").onclick = () => {
      page--;
      drawRows();
    };
    $("forward").onclick = () => {
      page++;
      drawRows();
    };
  }
  function render() {
    document.documentElement.lang = zh ? "zh-CN" : "en";
    report = doc.reports[index];
    $("source").innerHTML = demo
      ? t("Nursery inventory", "苗圃库存") + `<span class="pill">${t("Sample", "示例")}</span>`
      : t("Local report", "本地报告");
    $("open").innerHTML = icon("folder") + `<span>${t("Open JSON", "打开报告")}</span>`;
    $("open").title = t(
      "Open a RowVista JSON file locally (up to 25 MiB)",
      "在本地打开 RowVista JSON 文件（最大 25 MiB）",
    );
    $("open").setAttribute("aria-label", $("open").title);
    $("lang").innerHTML = icon("globe") + t("中文", "EN");
    $("start").innerHTML = t("Get started", "开始使用") + icon("go", 15);
    $("close").innerHTML = icon("close", 19);
    $("close").setAttribute("aria-label", t("Close", "关闭"));
    $("title").textContent = t("Change review", "变更核对");
    const n = report.counts.same;
    $("description").textContent =
      (doc.series ? num(doc.versions.length) + t(" snapshots   ·   ", " 个版本   ·   ") : "") +
      num(n) +
      t(" unchanged rows   ·   ", " 行无有效改动   ·   ") +
      t("Keyed by ", "主键 ") +
      report.policy.key.join(" + ");
    $("lens").innerHTML = icon("search");
    $("search").placeholder = t("Search keys or values", "搜索主键或值");
    $("search").setAttribute("aria-label", $("search").placeholder);
    $("privacy").innerHTML =
      icon("shield") +
      t("This report runs locally. No data is uploaded.", "报告在本地运行，不上传数据。");
    drawRange();
    drawTrend();
    drawBreaches();
    drawMetrics();
    drawFields();
    drawPolicy();
    drawRows();
  }
  function start() {
    const base = "https://github.com/kkm6744/rowvista";
    show(
      t("Try RowVista locally", "本地使用 RowVista"),
      `<p>${t("Download the single file below. In the same folder, run these commands with Python 3.10+ and SQLite enabled.", "下载下方单文件工具，在同一目录使用带 SQLite 的 Python 3.10 或更高版本运行。")}</p>
  <a class="primary" href="${base}/releases/latest/download/rowvista.pyz" target="_blank" rel="noreferrer">${icon("download")} rowvista.pyz</a>
  <p></p><p>${t("Choose two files in the desktop picker (requires Tk), or explore a synthetic example.", "第一条命令启动文件选择窗口（需要 Tk），第二条生成模拟示例。")}</p>
  <pre>python3 rowvista.pyz desktop --lang ${t("en", "zh")}
python3 rowvista.pyz demo nursery</pre>
  <p>${t("Open nursery/report.html. To compare your own files, replace id with a unique column name.", "打开 nursery/report.html。核对自己的文件时，把 id 换成唯一标识一行的列名。")}</p>
  <pre>python3 rowvista.pyz diff old.csv new.csv --key id --html review.html</pre>
  <p>${t("On Windows, use py -3 instead of python3. Reports contain sampled values. Mask sensitive fields with --mask or use --limit 0.", "Windows 下将 python3 换为 py -3。报告包含样本值，用 --mask 遮盖敏感列或用 --limit 0 关闭行样本。")}</p>
  <a class="outlined" target="_blank" rel="noreferrer" href="${base}${t("#readme", "/blob/main/README.zh-CN.md")}">${t("Read the guide", "阅读中文指南")} ${icon("go")}</a>`,
    );
  }
  document.addEventListener("keydown", (e) => {
    if (e.key !== "[" && e.key !== "]") return;
    if (
      e.ctrlKey ||
      e.metaKey ||
      e.altKey ||
      e.isComposing ||
      e.defaultPrevented ||
      $("modal").open ||
      e.target.closest("input,textarea,select,[contenteditable]")
    )
      return;
    $(e.key === "[" ? "prevBreach" : "nextBreach")?.click();
  });
  $("close").onclick = () => $("modal").close();
  $("start").onclick = start;
  $("open").onclick = () => $("file").click();
  $("lang").onclick = () => {
    zh = !zh;
    $("error").hidden = true;
    render();
  };
  $("search").oninput = () => {
    page = 0;
    drawRows();
  };
  $("reset").onclick = () => setFilter();
  $("file").onchange = async () => {
    const file = $("file").files[0];
    if (!file) return;
    $("file").value = "";
    try {
      if (file.size > 25 * 1024 * 1024) throw new Error("Too large");
      const next = checkedDocument(JSON.parse(await file.text()));
      doc = next;
      demo = false;
      $("error").hidden = true;
      switchReview(doc.reports.length - 1);
    } catch {
      $("error").textContent = t(
        "Choose a valid RowVista JSON report smaller than 25 MiB.",
        "请选择有效的 RowVista JSON 报告，文件需小于 25 MiB。",
      );
      $("error").hidden = false;
    }
  };
  render();
})();
