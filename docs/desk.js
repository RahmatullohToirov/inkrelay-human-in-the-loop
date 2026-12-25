"use strict";

const $ = (id) => document.getElementById(id);
const policies = {
  learned: "Learned gain prioritizes letters predicted to help on the next page.",
  margin: "Uncertainty puts the closest calls between competing labels first.",
  novelty: "Novelty puts the most unfamiliar letter shapes first.",
};
const pad = (n) => String(n).padStart(2, "0");
const signed = (n) => (n > 0 ? "+" : "") + Number(n.toFixed(1));
let page, queue, policy, answers, key, selected, finished;

function image(glyph, mini = false) {
  const points = glyph.ink.flat();
  const xs = points.map((p) => p[0]),
    ys = points.map((p) => p[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
  const mid = (Math.min(...ys) + Math.max(...ys)) / 2;
  const h = mini
    ? Math.max(50, Math.max(...ys) - Math.min(...ys), Math.max(...xs) - Math.min(...xs)) * 1.35
    : Math.max(
        144,
        2.25 * Math.max(...ys.map((y) => Math.abs(y - 101))),
        2.1 * Math.max(...xs.map((x) => Math.abs(x - cx))),
      );
  const y = (mini ? mid : 101) - h / 2;
  const paths = glyph.ink
    .map((stroke) => {
      const d = stroke.length === 1 ? "M" + stroke[0] + "l0.1 0" : "M" + stroke.join(" L");
      return '<path pathLength="1" d="' + d + '"/>';
    })
    .join("");
  return (
    '<svg aria-hidden="true" viewBox="' +
    [cx - h / 2, y, h, h].join(" ") +
    '" fill="none" stroke="currentColor" stroke-width="' +
    (mini ? h * 0.051 : 3.5) +
    '" stroke-linecap="round" stroke-linejoin="round">' +
    paths +
    "</svg>"
  );
}

function loadDesk() {
  policy = $("policy").value;
  page = pages.find((p) => p.writer === $("writer").value);
  queue = page.order[policy].slice(0, 8);
  key = "inkrelay/1/" + page.writer + "/" + policy;
  answers = {};
  finished = false;
  try {
    const stored = JSON.parse(sessionStorage.getItem(key));
    if (
      stored &&
      stored.answers &&
      queue.every((i) => {
        const a = stored.answers[i];
        return (
          a === undefined || a === null || (typeof a === "string" && /^[a-zA-Z]$/.test(a))
        );
      })
    ) {
      for (const i of queue) if (i in stored.answers) answers[i] = stored.answers[i];
      finished = stored.finished === true && queue.every((i) => i in answers);
    }
  } catch {
    /* Storage is optional for file URLs. */
  }
  selected = queue.find((i) => !(i in answers));
  $("policyNote").textContent = policies[policy] + " Your decisions stay in this tab.";
  if (finished) outcome();
  else render();
}

function save() {
  try {
    sessionStorage.setItem(key, JSON.stringify({ answers, finished }));
  } catch {
    $("policyNote").textContent =
      "Tab storage is unavailable. Download your answers before leaving.";
  }
}

function render() {
  $("work").hidden = false;
  $("outcome").hidden = true;
  const ready = selected === undefined;
  const count = Object.keys(answers).length;
  const i = ready ? queue.at(-1) : selected;
  const item = page.first[i];
  $("number").textContent = count + " of 8 reviewed";
  $("pips").innerHTML = queue
    .map(
      (k) => '<span class="' + (k in answers ? "done" : k === i ? "here" : "") + '"></span>',
    )
    .join("");
  $("strip").innerHTML = queue
    .map(
      (k, j) =>
        '<button data-index="' +
        k +
        '" aria-label="Review letter ' +
        (j + 1) +
        '" aria-pressed="' +
        (selected === k) +
        '">' +
        image(page.first[k], true) +
        "<small>" +
        (k in answers ? (answers[k] ?? "–") : pad(j + 1)) +
        "</small></button>",
    )
    .join("");
  $("specimen").textContent = page.writer + "  /  Letter " + pad(queue.indexOf(i) + 1);
  $("strokeCount").textContent =
    item.ink.length + (item.ink.length === 1 ? " stroke" : " strokes");
  $("ink").innerHTML = image(item);
  $("question").hidden = ready;
  $("ready").hidden = !ready;
  $("stamp").textContent = item.pred;
  $("guess").textContent =
    (item.pred.toUpperCase() === item.pred ? "Uppercase " : "Lowercase ") + item.pred;
  $("confirmText").textContent = "Confirm “" + item.pred + "”";
  $("letter").value = "";
  $("note").textContent = ready
    ? "All eight letters reviewed."
    : i in answers
      ? "Your reading · " + (answers[i] ?? "Can’t tell")
      : "";
}

document.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" || $("desk").hidden || finished || selected === undefined) return;
  if (e.repeat && (e.target === $("yes") || e.target === document.body)) e.preventDefault();
  else if (e.target === document.body) {
    e.preventDefault();
    decide(page.first[selected].pred);
  }
});
function decide(label) {
  if (selected === undefined || finished) return;
  answers[selected] = label;
  selected = queue.find((i) => !(i in answers));
  save();
  render();
  if (selected === undefined) $("finish").focus({ preventScroll: true });
  else $("yes").focus({ preventScroll: true });
}

$("yes").onclick = () => decide(page.first[selected].pred);
$("skip").onclick = () => decide(null);
$("change").onsubmit = (e) => {
  e.preventDefault();
  if (/^[A-Za-z]$/.test($("letter").value)) decide($("letter").value);
};
$("strip").onclick = (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  selected = Number(button.dataset.index);
  render();
  $("yes").focus({ preventScroll: true });
};
$("play").onclick = () => {
  const paths = [...$("ink").querySelectorAll("path")];
  for (const p of paths) p.getAnimations().forEach((a) => a.cancel());
  paths.forEach((p, i) => {
    p.animate(
      [
        { strokeDasharray: "1", strokeDashoffset: 1 },
        { strokeDasharray: "1", strokeDashoffset: 0 },
      ],
      { duration: 900 / paths.length, delay: (900 * i) / paths.length, fill: "backwards" },
    );
  });
};
$("finish").onclick = () => {
  finished = true;
  save();
  outcome();
};
function outcome() {
  $("work").hidden = true;
  $("outcome").hidden = false;
  const total = page.second.filter((b) => b.pred === b.truth).length;
  const changes = [];
  let net = 0;
  for (const [index, b] of page.second.entries()) {
    const label = answers[b.owner];
    if (b.gap <= 0 || label == null || label === b.pred) continue;
    const delta = Number(label === b.truth) - Number(b.pred === b.truth);
    net += delta;
    changes.push(
      "<tr><td>" +
        pad(index + 1) +
        "</td><td>" +
        image(page.first[b.owner], true) +
        " <b>" +
        label +
        "</b></td><td>" +
        image(b, true) +
        "</td><td>" +
        b.pred +
        " → " +
        label +
        "</td><td>" +
        b.truth +
        '</td><td class="' +
        (delta > 0 ? "positive" : delta < 0 ? "negative" : "") +
        '">' +
        (delta > 0 ? "Fixed" : delta < 0 ? "Broke" : "Still wrong") +
        "</td></tr>",
    );
  }
  const matched = queue.filter((i) => answers[i] === page.first[i].truth).length;
  $("outcome").innerHTML =
    '<div class="article wide"><div class="mono">Page two &nbsp; / &nbsp; ' +
    page.writer +
    "</div><h2>" +
    total +
    " → " +
    (total + net) +
    " correct out of 52</h2><p>" +
    changes.length +
    " readings changed. Your first-page readings matched " +
    matched +
    " of eight reference letters, with " +
    queue.filter((i) => answers[i] === null).length +
    " abstentions.</p>" +
    (changes.length
      ? '<div class="scroll"><table><thead><tr><th>No.</th><th>Your example</th><th>New ink</th><th>Reading</th><th>Target</th><th>Effect</th></tr></thead><tbody>' +
        changes.join("") +
        "</tbody></table></div>"
      : "<p>No reviewed label replaced a different prediction. A match must be closer than the frozen model’s example.</p>") +
    '<h3>Your readings and the references</h3><div class="answers">' +
    queue
      .map(
        (i) =>
          "<div>" +
          image(page.first[i], true) +
          "<span>" +
          (answers[i] ?? "–") +
          " / " +
          page.first[i].truth +
          "</span></div>",
      )
      .join("") +
    "</div>" +
    '<div class="actions"><button id="export" class="primary">Download decisions ↓</button><button class="outline" id="revise">Revise answers</button><button class="link" id="reset">Start over</button></div></div>';
  $("export").onclick = () => {
    const data = {
      schema: "inkrelay/1",
      writer: page.writer,
      policy,
      budget: 8,
      answers: queue.map((i) => [i, answers[i]]),
    };
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    a.download = "review.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  $("revise").onclick = () => {
    finished = false;
    selected = queue[0];
    save();
    render();
  };
  $("reset").onclick = () => {
    finished = false;
    answers = {};
    selected = queue[0];
    save();
    render();
  };
}

const lines = [
  ["learned", "Learned gain", "#214ec5", ""],
  ["margin", "Uncertainty", "#c34d25", "7 4"],
  ["novelty", "Novelty", "#17755e", "2 3"],
  ["random", "Random mean", "#726d77", "11 5 3 5"],
];
function chart() {
  const k = Number($("budget").value),
    metric = $("assumption").value;
  $("amount").textContent = k;
  const rows = curves.filter((r) => r.budget === k);
  const step = metric === "accept_all" ? 3 : metric === "edits_only" ? 16 : 25;
  const x = (i) => 34 + i * 10;
  const y = (v) => 224 - (v * 47) / step;
  const axis =
    [0, 1, 2, 3, 4]
      .map((i) => i * step)
      .map(
        (v) =>
          '<path d="M34 ' +
          y(v) +
          'H554" stroke="#ddd9d0"/><text x="26" y="' +
          (y(v) + 5) +
          '" text-anchor="end">' +
          v +
          "</text>",
      )
      .join("") +
    [0, 8, 16, 24, 32, 40, 52]
      .map((i) => '<text x="' + x(i) + '" y="272" text-anchor="middle">' + i + "</text>")
      .join("");
  let svg = axis + '<path stroke="#353330" d="M' + x(k) + ' 24V246"/>';
  let table = "<tr><th>Selection</th><th>Page two gain</th></tr>";
  for (const [policy, name, color, dash] of lines) {
    const v = rows.find((r) => r.policy === policy)[metric];
    const path = curves
      .filter((r) => r.policy === policy)
      .map((r) => x(r.budget) + "," + y(r[metric]))
      .join(" ");
    svg +=
      '<polyline points="' +
      path +
      '" fill="none" stroke="' +
      color +
      '" stroke-width="2.8" stroke-dasharray="' +
      dash +
      '"/><circle cx="' +
      x(k) +
      '" cy="' +
      y(v) +
      '" r="5" stroke="white" stroke-width="2" fill="' +
      color +
      '"/>';
    table +=
      '<tr><td><span style="color:' +
      color +
      '">●</span> ' +
      name +
      "</td><td>" +
      signed(v) +
      "</td></tr>";
  }
  $("plot").innerHTML = '<svg aria-hidden="true" viewBox="0 0 574 288">' + svg + "</svg>";
  $("totals").innerHTML = "<table>" + table + "</table>";
  const best = rows.find((r) => r.policy === "oracle");
  $("interpret").textContent =
    metric === "net"
      ? "With hindsight, the best " +
        k +
        " reviews per writer could gain " +
        best.net +
        " letters. This bound uses the page-two labels."
      : metric === "edits_only"
        ? "The reviewer corrects every error, but the agent discards confirmations."
        : "Every proposal enters memory unchanged, even when it is wrong.";
}
$("budget").oninput = chart;
$("assumption").onchange = chart;
$("resetChart").onclick = () => {
  $("budget").value = 8;
  $("assumption").value = "net";
  chart();
};
for (const p of pages) {
  $("writer").add(new Option(p.writer, p.writer));
  function benefit(strategy) {
    const order = p.order[strategy].slice(0, 8);
    return p.second.reduce(
      (net, b) =>
        net +
        (b.gap > 0 && order.includes(b.owner)
          ? Number(p.first[b.owner].truth === b.truth) - Number(b.pred === b.truth)
          : 0),
      0,
    );
  }
  const d = benefit("learned") - benefit("margin");
  $("writers").insertAdjacentHTML(
    "beforeend",
    '<a class="' +
      (d > 0 ? "positive" : d < 0 ? "negative" : "") +
      '" href="#desk/' +
      p.writer +
      '/learned">' +
      p.writer +
      " <strong>" +
      signed(d) +
      "</strong></a>",
  );
}
function route() {
  const [view, w, mode] = location.hash.slice(1).split("/");
  const id = ["study", "method"].includes(view) ? view : "desk";
  for (const section of ["desk", "study", "method"]) $(section).hidden = section !== id;
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === "#" + id) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (id === "desk") {
    if (pages.some((p) => p.writer === w)) $("writer").value = w;
    if (Object.hasOwn(policies, mode)) $("policy").value = mode;
    loadDesk();
  } else if (id === "study") chart();
  window.scrollTo(0, 0);
}
$("writer").value = "W14";
$("writer").onchange = $("policy").onchange = () => {
  location.hash = "desk/" + $("writer").value + "/" + $("policy").value;
};
window.addEventListener("hashchange", route);
route();
