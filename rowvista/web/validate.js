// Validate imported JSON before changing the current view. Data is never treated as markup.
function checkedDocument(data) {
  const text = (v) => typeof v === "string";
  const count = (v) => Number.isSafeInteger(v) && v >= 0;
  const array = (v, test) => Array.isArray(v) && v.every(test);
  const map = (v, test) =>
    v && typeof v === "object" && !Array.isArray(v) && Object.values(v).every(test);
  const kind = (v) => ["added", "removed", "changed"].includes(v);
  const metric = (v) => kind(v) || v === "schema";
  const cell = (v) => text(v) || v === null;
  const field = (f) => text(f.name) && cell(f.before) && cell(f.after);
  const event = (e) => kind(e.kind) && map(e.key, text) && array(e.fields, field);
  const revision = (r) => count(r.id) && text(r.label) && count(r.rows) && text(r.created);
  const table = (t) => count(t.rows) && array(t.columns, text);
  const report = (r) =>
    r.format === "rowvista/1" &&
    table(r.before) &&
    table(r.after) &&
    ["added", "removed", "changed", "same", "schema"].every((k) => count(r.counts[k])) &&
    count(r.suppressed) &&
    count(r.sample_limit) &&
    typeof r.truncated === "boolean" &&
    array(r.policy.key, text) &&
    array(r.policy.ignore, text) &&
    array(r.policy.mask, text) &&
    map(r.policy.tolerance, text) &&
    map(r.policy.max, count) &&
    Object.keys(r.policy.max).every(metric) &&
    map(r.by_column, count) &&
    array(r.exceeded, metric) &&
    array(r.schema.added, text) &&
    array(r.schema.removed, text) &&
    array(r.range, count) &&
    [0, 2].includes(r.range.length) &&
    array(r.events, event);
  const series = data.format === "rowvista/timeline-1";
  const reports = series ? data.reports : [data];
  const versions = data.versions;
  if (
    !array(versions, revision) ||
    !array(reports, report) ||
    !reports.length ||
    (series &&
      (versions.length !== reports.length + 1 ||
        reports.length > 30 ||
        reports.some((r, i) => r.range[0] !== versions[i].id || r.range[1] !== versions[i + 1].id)))
  ) {
    throw new Error("Invalid RowVista report");
  }
  return { reports, versions, series };
}
