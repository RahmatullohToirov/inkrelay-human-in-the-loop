"use strict";
const $ = (id) => document.getElementById(id);
const labels = Object.values(shift.groups).join("");
const names = {
  transferred: "Transferred",
  refitted: "Refitted",
  margin: "Uncertainty",
  novelty: "Novelty",
};
const clean = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const display = (x) => (x == null ? "Skip" : clean(x));
const number = (n) => Number(n.toFixed(2));
const gain = (n) => (n > 0 ? "+" : "") + number(n);
const queue = (p, policy) => p.order[policy].slice(0, 8);
const byId = (w) => shift.pages.find((p) => p.writer === w);
const known = (k) => Object.hasOwn(names, k);
for (const [k, v] of Object.entries(names)) {
  for (const id of ["tracePolicy", "policy"]) $(id).add(new Option(v, k));
}
for (const p of shift.pages) $("writer").add(new Option(p.writer, p.writer));

function score(p, policy, answers) {
  const source = queue(p, policy);
  const before = p.second.filter((b) => b.pred === b.truth).length;
  const changes = [];
  let net = 0;
  p.second.forEach((b, j) => {
    const pos = source.indexOf(b.owner);
    if (pos < 0 || b.gap <= 0) return;
    const a = p.first[b.owner];
    const label = answers ? answers[pos] : a.truth;
    if (label == null || label === b.pred) return;
    const delta = Number(label === b.truth) - Number(b.pred === b.truth);
    changes.push({
      p,
      a,
      b,
      j,
      label,
      delta,
      kind: delta > 0 ? "fix" : delta < 0 ? "harm" : "other",
    });
    net += delta;
  });
  return { before, after: before + net, changes };
}

let current, policy, filter;
const pathFor = (c) => "#trace/" + policy + "/" + filter + "/" + c.p.writer + "/" + (c.j + 1);
function cases() {
  return shift.pages.flatMap((p) => score(p, policy).changes);
}
function trace(k, type, writer, position) {
  policy = known(k) ? k : "transferred";
  const all = cases();
  for (const opt of $("kind").options) {
    const n = all.filter((c) => opt.value === "all" || c.kind === opt.value).length;
    opt.disabled = !n;
    opt.textContent = opt.textContent.split(" (")[0] + " (" + n + ")";
  }
  filter = all.some((c) => c.kind === type) ? type : "all";
  const matches = all.filter((c) => filter === "all" || c.kind === filter);
  current =
    matches.find((c) => c.p.writer === writer && c.j + 1 === Number(position)) ||
    (!writer && matches.find((c) => c.p.writer === "W33" && c.kind === "harm")) ||
    matches[0];
  const index = matches.indexOf(current);
  $("tracePolicy").value = policy;
  $("kind").value = filter;
  $("prev").href = pathFor(matches[(index + matches.length - 1) % matches.length]);
  $("next").href = pathFor(matches[(index + 1) % matches.length]);
  for (const id of ["prev", "next"]) $(id).hidden = matches.length < 2;
  $("position").textContent = index + 1 + " / " + matches.length;
  $("byline").textContent = current.p.writer + " · " + names[policy];
  $("tryWriter").href = "#read/" + current.p.writer + "/" + policy;
  $("copy").textContent = "Copy case link";
  switchCase(true);
}
function switchCase(enabled) {
  const { a, b, j, label, delta } = current;
  const answer = enabled ? label : b.pred;
  $("off").setAttribute("aria-pressed", String(!enabled));
  $("on").setAttribute("aria-pressed", String(enabled));
  $("pair").innerHTML =
    "<div><span>Reviewed · " +
    (b.owner + 1) +
    "</span>" +
    image(a, true) +
    "<strong>" +
    clean(a.truth) +
    '</strong></div><span class="arrow">' +
    (enabled ? "→" : "×") +
    "</span><div><span>Next page · " +
    (j + 1) +
    "</span>" +
    image(b, true) +
    '<strong class="' +
    (answer === b.truth ? "positive" : "negative") +
    '">' +
    clean(answer) +
    "</strong></div>";
  $("caption").textContent =
    "The second character’s reference is “" + b.truth + "”. The agent reads “" + answer + "”.";
  $("changeTitle").textContent =
    delta > 0
      ? "A mistake disappears."
      : delta < 0
        ? "A correct reading is lost."
        : "A different mistake.";
  $("why").textContent =
    (a.truth === a.pred
      ? "The reviewer confirms “" + a.pred + "”. "
      : "The reviewer replaces “" + a.pred + "” with “" + a.truth + "”. ") +
    "On page two, that example is closer than the agent’s best training match. Using it changes “" +
    b.pred +
    "” to “" +
    label +
    "”.";
  $("detail").innerHTML =
    "<div>Training distance <b>" +
    b.d.toLocaleString("en-US") +
    "</b></div><div>Reviewed distance <b>" +
    (b.d - b.gap).toLocaleString("en-US") +
    "</b></div><small>Squared image distance · smaller is closer</small>";
}
$("on").onclick = () => switchCase(true);
$("off").onclick = () => switchCase(false);
$("tracePolicy").onchange = () => (location.hash = "trace/" + $("tracePolicy").value + "/all");
$("kind").onchange = () => (location.hash = "trace/" + policy + "/" + $("kind").value);
$("copy").onclick = async () => {
  const url = new URL(pathFor(current), location.href);
  try {
    await navigator.clipboard.writeText(url.href);
    $("copy").textContent = "Link copied";
  } catch {
    location.hash = url.hash;
    $("copy").textContent = "Copy the address above";
  }
};
function comparison() {
  const k = Number($("count").value),
    chance = Number($("percent").value);
  $("amount").textContent = k;
  $("chance").textContent = chance + "%";
  const rows = shift.curves.filter((r) => r.budget === k);
  $("ranking").innerHTML =
    "<table><tr><th>Policy</th><th>Page one</th><th>Page two</th></tr>" +
    rows
      .map(
        (r) =>
          "<tr><td>" +
          (names[r.policy] || "Random") +
          "</td><td>" +
          gain(r.direct) +
          "</td><td>" +
          gain(r.net) +
          "</td></tr>",
      )
      .join("") +
    "</table>";
  $("stress").innerHTML =
    "<table><tr><th>Policy</th><th>Page two</th><th>Worse</th></tr>" +
    shift.noise
      .filter((r) => r.unchecked === chance)
      .map(
        (r) =>
          "<tr><td>" +
          names[r.policy] +
          '</td><td class="' +
          (r.net < 0 ? "negative" : "") +
          '">' +
          gain(r.net) +
          "</td><td>" +
          number(r.worse) +
          "</td></tr>",
      )
      .join("") +
    "</table>";
}
$("count").oninput = $("percent").oninput = comparison;
comparison();

let page, items, key, first, last, stage;
const valid = (a) =>
  Array.isArray(a) &&
  a.length <= 8 &&
  a.every(
    (x) => x === null || (typeof x === "string" && x.length === 1 && labels.includes(x)),
  );
const active = () => (stage === 1 ? first : last);
const exportsFor = () => ({
  schema: "inkrelay/2",
  task: "transfer",
  writer: page.writer,
  policy,
  budget: 8,
  answers: items.map((i, j) => [i, first[j], last[j]]),
});
function save() {
  try {
    sessionStorage.setItem(key, JSON.stringify({ first, last, stage }));
    $("status").textContent = "Saved in this tab";
  } catch {
    $("status").textContent = "Storage unavailable. Finish before leaving.";
  }
}
function start(writer, k) {
  page = byId(writer) || byId("W14");
  policy = known(k) ? k : "transferred";
  $("writer").value = page.writer;
  $("policy").value = policy;
  items = queue(page, policy);
  key = "inkrelay/2/" + page.writer + "/" + policy;
  first = [];
  last = [];
  stage = 1;
  $("status").textContent = "Private practice";
  try {
    const draft = JSON.parse(sessionStorage.getItem(key));
    if (
      draft &&
      valid(draft.first) &&
      valid(draft.last) &&
      ((draft.stage === 1 && !draft.last.length) ||
        (draft.first.length === 8 &&
          (draft.stage === 2 || (draft.stage === 3 && draft.last.length === 8))))
    ) {
      ({ first, last, stage } = draft);
      $("status").textContent = "Restored in this tab";
    }
  } catch {
    /* Browsers may restrict storage for local pages. */
  }
  render();
}
function choose(x) {
  if (stage === 3 || active().length >= 8) return;
  active().push(x);
  save();
  render();
}
function render() {
  $("draft").hidden = stage === 3;
  $("summary").hidden = stage !== 3;
  if (stage === 3) {
    result();
    return;
  }
  const n = active().length,
    done = n === 8;
  const a = page.first[items[Math.min(n, 7)]];
  $("pass").textContent = stage === 1 ? "Pass 1 · Your reading" : "Pass 2 · With hints";
  $("index").textContent = done ? "8 complete" : n + 1 + " / 8";
  $("symbol").innerHTML = image(a);
  $("steps").innerHTML = items
    .map(
      (i, j) =>
        '<span class="' +
        (j === n ? "here" : "") +
        '">' +
        (j < n ? display(active()[j]) : j + 1) +
        "</span>",
    )
    .join("");
  $("back").disabled = n === 0;
  $("abstain").hidden = done;
  $("keyboard").hidden = done;
  $("prompt").textContent = done
    ? stage === 1
      ? "Ready for hints?"
      : "Ready to compare?"
    : stage === 1
      ? "What do you see?"
      : "Your final reading?";
  const hint = $("hint");
  hint.replaceChildren();
  if (done) {
    hint.innerHTML =
      "<p>" +
      (stage === 1
        ? "Your first readings will lock. You’ll see one proposal per character and can keep or change each reading."
        : "See both passes next to the reference answers and compare their effects on page two.") +
      '</p><button class="primary" id="advance">' +
      (stage === 1 ? "Reveal suggestions" : "Compare both passes") +
      " →</button>";
    $("advance").onclick = () => {
      stage++;
      save();
      render();
    };
  } else if (stage === 2) {
    hint.innerHTML =
      '<button class="outline" id="keep">Keep mine · ' +
      display(first[n]) +
      '</button><button class="outline" id="take">Use agent · ' +
      clean(a.pred) +
      "</button>";
    $("keep").onclick = () => choose(first[n]);
    $("take").onclick = () => choose(a.pred);
  }
}
for (const [group, chars] of Object.entries(shift.groups)) {
  const row = document.createElement("div");
  row.setAttribute("role", "group");
  row.setAttribute("aria-label", group);
  for (const ch of chars) {
    const b = document.createElement("button");
    b.textContent = ch;
    b.onclick = () => choose(ch);
    row.appendChild(b);
  }
  $("keyboard").appendChild(row);
}
$("back").onclick = () => {
  active().pop();
  save();
  render();
};
$("abstain").onclick = () => choose(null);
$("writer").onchange = $("policy").onchange = () =>
  (location.hash = "read/" + $("writer").value + "/" + $("policy").value);

function result() {
  const one = score(page, policy, first),
    two = score(page, policy, last);
  const matched = (readings) =>
    items.filter((i, j) => page.first[i].truth === readings[j]).length;
  let improved = 0,
    lost = 0,
    changed = 0;
  const rows = items
    .map((i, j) => {
      const a = page.first[i];
      if (first[j] !== last[j]) {
        changed++;
        if (a.truth === last[j]) improved++;
        if (a.truth === first[j]) lost++;
      }
      return (
        "<tr><td>" +
        image(a, true) +
        "</td><td>" +
        display(first[j]) +
        "</td><td>" +
        clean(a.pred) +
        "</td><td>" +
        display(last[j]) +
        "</td><td>" +
        clean(a.truth) +
        "</td></tr>"
      );
    })
    .join("");
  $("summary").innerHTML =
    '<span class="mono">Your two passes · ' +
    page.writer +
    "</span><h2>" +
    matched(first) +
    " → " +
    matched(last) +
    " matches out of 8</h2><p>You revised " +
    changed +
    " readings. " +
    improved +
    " became correct and " +
    lost +
    ' lost a match. This comparison cannot separate the effect of the hints from a second look.</p><div class="counts"><strong>Page two</strong><span>Original <b>' +
    one.before +
    "</b></span><span>First pass <b>" +
    one.after +
    "</b></span><span>Final <b>" +
    two.after +
    '</b></span><span>out of 45</span></div><div class="actions"><button class="primary" id="export">Download both passes ↓</button><button class="link" id="restart">Start a new reading</button></div><div class="scroll"><table><tr><th>Ink</th><th>First reading</th><th>Suggestion</th><th>Final reading</th><th>Reference</th></tr>' +
    rows +
    "</table></div>";
  $("export").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(exportsFor(), null, 2)], { type: "application/json" }),
    );
    a.download = "two-pass.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  $("restart").onclick = () => {
    stage = 1;
    first = [];
    last = [];
    save();
    render();
  };
}
function navigate() {
  const [view, a, b, c, d] = location.hash.slice(1).split("/");
  $("trace").hidden = view === "read";
  $("read").hidden = view !== "read";
  if (view === "read") start(a, b);
  else trace(a, b, c, d);
  if (view === "results") $("results").scrollIntoView();
  else window.scrollTo(0, 0);
}
window.addEventListener("hashchange", navigate);
navigate();
