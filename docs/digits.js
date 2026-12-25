"use strict";
const $ = (id) => document.getElementById(id);
const policies = ["adaptive", "fixed", "novelty"];
const galleries = ["uji", "pen"];
const names = { adaptive: "Adaptive", fixed: "Fixed", novelty: "Novelty", random: "Random" };
const signed = (v) => (v > 0 ? "+" : "") + Number(v.toFixed(2));
const distance = (a, b) => a.x.reduce((sum, x, i) => sum + (x - b.x[i]) ** 2, 0);
const validLabel = (s) => s === null || (typeof s === "string" && /^[0-9]$/.test(s));
const labels = Array.from("0123456789");
const base = (r, g) => String(r[g].indexOf(Math.min(...r[g])));
const drafts = new Map();
let example = false,
  exampleStep = 0,
  resume = "#desk/D06/uji/adaptive";
let page,
  gallery,
  policy,
  key,
  answers,
  pending,
  mode = "reference";

// Reconstruct the current prediction and nearest rival from one query prefix.
function describe(r, g, history) {
  const ds = r[g].slice();
  let best = Number(base(r, g)),
    source = null;
  for (const [item, label] of history) {
    if (label === null) continue;
    const d = distance(r, item);
    if (d < ds[best]) {
      best = Number(label);
      source = item.sample;
    }
    ds[Number(label)] = Math.min(ds[Number(label)], d);
  }
  const other = ds.map((d, i) => (i === best ? Infinity : d));
  const second = Math.min(...other);
  return {
    row: r,
    prediction: String(best),
    rival: String(other.indexOf(second)),
    source,
    margin: Math.floor(((second - ds[best]) * 1000000) / Math.max(1, second)),
    d: ds[best],
  };
}

function ask(pool, g, rule, history) {
  const seen = new Set(history.map(([r]) => r.sample));
  let winner = null,
    value = Infinity;
  for (const r of pool) {
    if (seen.has(r.sample)) continue;
    const q = describe(r, g, rule === "adaptive" ? history : []);
    const priority = rule === "novelty" ? -q.d : q.margin;
    if (priority < value) {
      winner = q;
      value = priority;
    }
  }
  return rule === "adaptive" ? winner : describe(winner.row, g, history);
}
function change(r, orig, next) {
  const effect =
    next.prediction === r.truth ? "Fixed" : orig === r.truth ? "Broke" : "Still wrong";
  return { r, orig, after: next.prediction, source: next.source, effect };
}
function score(p, g, history) {
  const changes = [];
  let before = 0,
    after = 0;
  for (const r of p.targets) {
    const orig = base(r, g);
    const next = describe(r, g, history);
    before += Number(orig === r.truth);
    after += Number(next.prediction === r.truth);
    if (orig !== next.prediction) changes.push(change(r, orig, next));
  }
  return { before, after, changes };
}

function restore(raw) {
  const history = [];
  if (!Array.isArray(raw) || raw.length > 8) return history;
  for (const pair of raw) {
    const q = ask(page.pool, gallery, policy, history);
    if (
      !Array.isArray(pair) ||
      pair.length !== 2 ||
      pair[0] !== String(q.row.sample) ||
      !validLabel(pair[1])
    )
      return [];
    history.push([q.row, pair[1]]);
  }
  return history;
}
function pairs() {
  return answers.map(([r, label]) => [String(r.sample), label]);
}
function save() {
  drafts.set(key, pairs());
  try {
    sessionStorage.setItem(key, JSON.stringify(pairs()));
    $("saveState").textContent = "Saved in this tab";
  } catch {
    $("saveState").textContent = "Storage unavailable. Finish before leaving.";
  }
}
function openDesk(demo = false, step = 0) {
  example = demo;
  exampleStep = Number.isInteger(step) && step >= 1 && step <= 8 ? step : 0;
  page = penData.pages.find((p) => p.writer === $("writer").value);
  gallery = $("gallery").value;
  policy = $("policy").value;
  key = "inkrelay/3/" + page.writer + "/" + gallery + "/" + policy;
  answers = [];
  if (example) {
    for (let i = 0; i < 8; i++) {
      const q = ask(page.pool, gallery, policy, answers);
      answers.push([q.row, q.row.truth]);
    }
    $("saveState").textContent = "Read-only example";
  } else {
    resume = "#desk/" + page.writer + "/" + gallery + "/" + policy;
    try {
      answers = restore(drafts.get(key) ?? JSON.parse(sessionStorage.getItem(key)));
    } catch {
      /* Storage is optional. */
    }
    $("saveState").textContent = answers.length ? "Restored in this tab" : "Local practice";
  }
  render();
  plot();
}
function render() {
  const n = answers.length;
  $("review").hidden = n === 8;
  $("out").hidden = n !== 8;
  if (n === 8) {
    pending = null;
    showResults();
    return;
  }
  pending = ask(page.pool, gallery, policy, answers);
  $("step").textContent = n + 1 + " / 8";
  $("label").textContent = page.writer + " · " + names[policy] + " review";
  $("glyph").innerHTML = image(pending.row, true);
  $("trail").innerHTML = Array.from(
    { length: 8 },
    (_, j) =>
      '<div class="' +
      (j === n ? "current" : "") +
      '">' +
      (j < n ? image(answers[j][0], true) + "<b>" + (answers[j][1] ?? "–") + "</b>" : j + 1) +
      "</div>",
  ).join("");
  $("back").disabled = n === 0;
  $("accept").innerHTML =
    "<span>Accept the agent’s “" + pending.prediction + "”</span><kbd>Enter</kbd>";
  const why = {
    adaptive: "The agent asks about its closest call.",
    fixed: "The initial ranking stays fixed.",
    novelty: "The agent asks about an unfamiliar shape.",
  };
  $("reason").textContent =
    why[policy] + " Its nearest competing digit is " + pending.rival + ".";
  if (n && policy === "adaptive") {
    const fixed = ask(page.pool, gallery, "fixed", answers);
    if (fixed.row.sample !== pending.row.sample)
      $("reason").textContent += " Your earlier answers changed this choice.";
  }
}
function answer(label) {
  if (!pending || answers.length === 8) return;
  answers.push([pending.row, label]);
  save();
  render();
}
for (const ch of labels) {
  const button = document.createElement("button");
  button.textContent = ch;
  button.onclick = () => answer(ch);
  $("pad").appendChild(button);
}
$("accept").onclick = () => answer(pending.prediction);
$("skip").onclick = () => answer(null);
function undo() {
  if (example || !answers.length) return;
  answers.pop();
  save();
  render();
  $("accept").focus();
}
$("back").onclick = undo;
window.addEventListener("keydown", (e) => {
  if (
    !pending ||
    e.ctrlKey ||
    e.altKey ||
    e.metaKey ||
    e.target.matches("select,input") ||
    (e.target !== document.body && !$("review").contains(e.target)) ||
    $("review").getBoundingClientRect().bottom <= 0
  )
    return;
  if (e.repeat) {
    if (e.key === "Enter") e.preventDefault();
    return;
  }
  if (/^[0-9]$/.test(e.key)) {
    e.preventDefault();
    answer(e.key);
  } else if (e.key === "Enter" && e.target === document.body) {
    e.preventDefault();
    answer(pending.prediction);
  }
});
// Score successive prefixes only after all eight responses are available.
// A later review can undo a temporary regression or take over a correct match.
function timeline(p, g, history) {
  const previous = p.targets.map((r) => base(r, g));
  return history.map(([item, answer], i) => {
    const prefix = history.slice(0, i);
    const q = describe(item, g, prefix);
    prefix.push([item, answer]);
    const changes = [];
    let after = 0,
      fixes = 0,
      losses = 0;
    p.targets.forEach((r, j) => {
      const orig = previous[j],
        next = describe(r, g, prefix);
      after += Number(next.prediction === r.truth);
      if (orig === next.prediction) return;
      const c = change(r, orig, next);
      changes.push(c);
      fixes += Number(c.effect === "Fixed");
      losses += Number(c.effect === "Broke");
      previous[j] = next.prediction;
    });
    return {
      step: i + 1,
      key: String(item.sample),
      prediction: q.prediction,
      answer,
      changes,
      fixes,
      losses,
      after,
    };
  });
}
function showResults() {
  const result = score(page, gallery, answers);
  const steps = timeline(page, gallery, answers);
  const matched = answers.filter(([r, v]) => v === r.truth).length;
  const actions = example
    ? '<a class="outline" id="return" href="#desk">Try a review →</a>'
    : '<button id="export" class="primary">Download decisions ↓</button><button class="outline" id="undo">Undo last</button><button class="link" id="reset">Start over</button>';
  $("out").innerHTML = `
    <span class="mono">${example ? "Simulated reference review" : "Eight reviews"} · ${page.writer} · ${names[policy]}</span>
    <h2>${result.before} → ${result.after} correct out of ${page.targets.length}</h2>
    <p>${example ? "All eight answers use reference labels. Your draft is separate." : "Your readings matched " + matched + " reference digits."} ${result.changes.length} evaluation predictions changed.</p>
    <div class="actions">${actions}</div>
    <h3>What changed at each step?</h3>
    <p class="tip">Select a review to inspect it. Each card shows the answer, the reference and the immediate change in correct predictions.</p>
    <div class="readings">${steps
      .map((s, i) => {
        const net = s.fixes - s.losses;
        return `<button data-step="${i}" aria-pressed="false" aria-label="Review ${i + 1}, answer ${s.answer ?? "skipped"}, reference ${answers[i][0].truth}, net ${signed(net)}">
        <span>Step ${i + 1}</span>${image(answers[i][0], true)}
        <span>${s.answer ?? "–"} / ${answers[i][0].truth}</span>
        <strong class="${net > 0 ? "positive" : net < 0 ? "negative" : ""}">${signed(net)}</strong>
        </button>`;
      })
      .join("")}</div>
    <div class="actions" id="scope" hidden>
      <div class="switch" role="group" aria-label="Comparison">
        <button id="now">At this step</button>
        <button id="final">At the end</button>
      </div>
      <button class="link" id="allSteps">Show all final changes</button>
    </div>
    <p id="impact" role="status"></p>
    <div id="effects" class="scroll"></div>`;
  let selected = example && exampleStep ? exampleStep - 1 : null,
    immediate = true;
  const buttons = document.querySelectorAll(".readings button");
  function effects() {
    const step = steps[selected];
    buttons.forEach((button, i) =>
      button.setAttribute("aria-pressed", String(i === selected)),
    );
    $("scope").hidden = !step;
    $("now").setAttribute("aria-pressed", String(immediate));
    $("final").setAttribute("aria-pressed", String(!immediate));
    let visible = result.changes;
    if (step) {
      const info = `Step ${step.step} · Sample ${step.key} · Agent suggested ${step.prediction}. `;
      if (immediate) {
        visible = step.changes;
        const previous = selected ? steps[selected - 1].after : result.before;
        $("impact").textContent =
          info +
          `${previous} → ${step.after} correct. Fixed ${step.fixes} and broke ${step.losses} compared with the previous step.`;
      } else {
        visible = result.changes.filter((c) => String(c.source) === step.key);
        $("impact").textContent =
          info +
          "Final changes where this review is the closest match, compared with the original gallery.";
      }
    } else {
      $("impact").textContent =
        "All final changes compared with the original gallery. The review number identifies the closest match after eight answers.";
    }
    $("effects").innerHTML = visible.length
      ? "<table><thead><tr><th>Review</th><th>Target</th><th>Before → after</th><th>Reference</th><th>Effect</th></tr></thead><tbody>" +
        visible
          .map((c) => {
            const j = answers.findIndex(([r]) => r.sample === c.source);
            return `<tr><td>${j + 1}</td><td>${image(c.r, true)} <span class="sample">#${c.r.sample}</span></td>
          <td>${c.orig} → ${c.after}</td><td>${c.r.truth}</td>
          <td class="${c.effect === "Fixed" ? "positive" : c.effect === "Broke" ? "negative" : ""}">${c.effect}</td></tr>`;
          })
          .join("") +
        "</tbody></table>"
      : "<p>No changed predictions for this selection.</p>";
  }
  buttons.forEach(
    (button, i) =>
      (button.onclick = () => {
        selected = selected === i ? null : i;
        immediate = true;
        effects();
      }),
  );
  $("now").onclick = () => {
    immediate = true;
    effects();
  };
  $("final").onclick = () => {
    immediate = false;
    effects();
  };
  $("allSteps").onclick = () => {
    selected = null;
    effects();
    buttons[0].focus();
  };
  effects();
  if (example) {
    $("return").href = resume;
    return;
  }
  $("undo").onclick = undo;
  $("reset").onclick = () => {
    answers = [];
    save();
    render();
    $("accept").focus();
  };
  $("export").onclick = () => {
    const data = {
      schema: "inkrelay/3",
      task: "digits",
      writer: page.writer,
      gallery,
      policy,
      budget: 8,
      answers: pairs(),
    };
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    a.download = "digit-review.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
}

const lines = [
  ["adaptive", "#214ec5", ""],
  ["fixed", "#be4920", "8 5"],
  ["novelty", "#14755e", "2 4"],
  ["random", "#736d77", "11 4 3 4"],
];
function plot() {
  const k = Number($("budget").value),
    data = penData.budgets.filter((r) => r.gallery === gallery && r.feedback === mode);
  const b = penData.summary[gallery];
  $("amount").textContent = k;
  $("base").textContent =
    (gallery === "uji" ? "UJI" : "Pen Digits") +
    " gallery · " +
    b.baseline +
    " of " +
    b.targets +
    " initially correct";
  $("swap").textContent =
    gallery === "uji" ? "Switch to Pen Digits gallery →" : "Switch to UJI gallery →";
  const values = data.map((r) => r.net);
  const tick = Math.ceil((Math.max(...values) - Math.min(...values)) / 5) || 1;
  const top = Math.ceil(Math.max(...values) / tick) * tick;
  const bottom = Math.floor(Math.min(...values) / tick) * tick;
  const x = (i) => 48 + i * 10;
  const y = (v) => 222 - ((v - bottom) * 198) / (top - bottom);
  let svg = "",
    rows = "";
  for (let v = bottom; v <= top; v += tick) {
    svg +=
      '<path d="M48 ' +
      y(v) +
      'H548" stroke="' +
      (v ? "#dad9d2" : "#575b65") +
      '"/><text x="39" text-anchor="end" y="' +
      (y(v) + 5) +
      '">' +
      v +
      "</text>";
  }
  for (let i = 0; i <= 50; i += 10)
    svg += '<text x="' + x(i) + '" text-anchor="middle" y="248">' + i + "</text>";
  svg += '<path d="M' + x(k) + ' 22V222" stroke="#575b65"/>';
  for (const [name, color, dash] of lines) {
    const points = data.filter((r) => r.policy === name),
      v = points[k];
    svg +=
      '<polyline points="' +
      points.map((r) => x(r.budget) + "," + y(r.net)).join(" ") +
      '" fill="none" stroke-width="2.8" stroke="' +
      color +
      '" stroke-dasharray="' +
      dash +
      '"/><circle r="4.5" stroke="white" fill="' +
      color +
      '" cx="' +
      x(k) +
      '" cy="' +
      y(v.net) +
      '"/>';
    rows +=
      '<tr><td style="color:' +
      color +
      '">' +
      names[name] +
      "</td><td>" +
      Number(v.rescued.toFixed(2)) +
      "</td><td>" +
      Number(v.broken.toFixed(2)) +
      "</td><td>" +
      signed(v.net) +
      "</td></tr>";
  }
  $("plot").innerHTML =
    '<svg viewBox="0 0 574 265" aria-label="Net correct digits by reviews per group">' +
    svg +
    "</svg>";
  $("stats").innerHTML =
    "<table><tr><th>Policy</th><th>Fixes</th><th>Losses</th><th>Net</th></tr>" +
    rows +
    "</table>";
  const batch = penData.checks.filter((c) => c.gallery === gallery);
  $("poolTitle").textContent =
    (gallery === "uji" ? "UJI" : "Pen Digits") +
    " gallery · Eight reference answers per group";
  $("finding").textContent =
    `Adaptive review changed the selected set for ${b.different_sets} of 14 groups. It gained ${batch[0].adaptive} correct readings. The fixed order gained ${batch[0].fixed}. The paired interval includes zero.`;
  $("rotation").textContent =
    (gallery === "uji"
      ? "All four alternative batches favored adaptive review."
      : "Across the four alternatives, adaptive review won once, tied once and lost twice.") +
    " These checks reuse groups and evaluation samples.";
  $("poolcheck").innerHTML =
    "<tr><th>Batch start</th><th>Adaptive gain</th><th>Fixed gain</th><th>Difference</th></tr>" +
    batch
      .map(
        (c) =>
          "<tr><td>" +
          (c.offset + 1) +
          "</td><td>" +
          signed(c.adaptive) +
          "</td><td>" +
          signed(c.fixed) +
          "</td><td>" +
          signed(c.difference) +
          "</td></tr>",
      )
      .join("");
}
$("budget").oninput = plot;
for (const id of ["ideal", "unchecked"])
  $(id).onclick = () => {
    mode = id === "ideal" ? "reference" : "unchecked";
    for (const key of ["ideal", "unchecked"])
      $(key).setAttribute("aria-pressed", String(id === key));
    plot();
  };
$("swap").onclick = () => {
  $("gallery").value = gallery === "uji" ? "pen" : "uji";
  history.replaceState(
    null,
    "",
    "#results/" + $("writer").value + "/" + $("gallery").value + "/" + policy,
  );
  openDesk();
};
for (const p of penData.pages) $("writer").add(new Option(p.writer, p.writer));
for (const id of ["writer", "gallery", "policy"])
  $(id).onchange = () => {
    history.replaceState(
      null,
      "",
      "#desk/" + $("writer").value + "/" + $("gallery").value + "/" + $("policy").value,
    );
    openDesk();
  };
function navigate() {
  const [tab, w, g, k, step] = location.hash.slice(1).split("/");
  if (penData.pages.some((p) => p.writer === w)) $("writer").value = w;
  if (galleries.includes(g)) $("gallery").value = g;
  if (policies.includes(k)) $("policy").value = k;
  openDesk(tab === "example", Number(step));
  if (tab === "results") $("results").scrollIntoView();
  else window.scrollTo(0, 0);
}
window.addEventListener("hashchange", navigate);
navigate();
