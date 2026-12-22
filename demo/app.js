(function () {
  "use strict";
  const { matches, roster, model } = window.DEMO;
  const players = new Set(roster);
  const $ = (id) => document.getElementById(id);
  const COLORS = ["var(--home)", "var(--away)"];
  let match;

  function node(name, attributes, parent, text) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [k, v] of Object.entries(attributes)) el.setAttribute(k, v);
    if (text !== undefined) el.textContent = text;
    if (parent) parent.append(el);
    return el;
  }

  function showTip(x, y, title, rows) {
    const tip = $("tip");
    tip.replaceChildren();
    tip.append(Object.assign(document.createElement("b"), { textContent: title }));
    for (const [text, color] of rows) {
      const row = Object.assign(document.createElement("div"), { textContent: text });
      if (color) row.style.setProperty("--key", color);
      tip.append(row);
    }
    tip.hidden = false;
    const { width, height } = tip.getBoundingClientRect();
    tip.style.left = `${Math.max(8, Math.min(x + 14, innerWidth - width - 8))}px`;
    tip.style.top = `${y - height - 12 < 8 ? y + 18 : y - height - 12}px`;
  }
  const hideTip = () => { $("tip").hidden = true; };

  const sides = () => [match.home, match.away];
  const minuteOf = (shot) => `${Math.floor(shot[1])}'`;

  function drawMap() {
    const svg = node("svg", { viewBox: "-1 -1 107 74", role: "group", "aria-label": "Shot map. Every shot is in the table below." });
    const field = node("g", { class: "line" }, svg);
    node("rect", { x: 0, y: 0, width: 105, height: 68 }, field);
    node("path", { d: "M52.5 0V68" }, field);
    node("circle", { cx: 52.5, cy: 34, r: 9.15 }, field);
    for (const [box, six] of [[0, 0], [88.5, 99.5]]) {
      node("rect", { x: box, y: 13.84, width: 16.5, height: 40.32 }, field);
      node("rect", { x: six, y: 24.84, width: 5.5, height: 18.32 }, field);
    }
    const big = [...match.shots].sort((a, b) => a[5] - b[5] || b[4] - a[4]);  // goals on top, small shots over big ones
    for (const shot of big) {
      const [side, , x, y, xg, goal, player] = shot;
      const text = `${player}, ${sides()[side].name}, minute ${Math.floor(shot[1])}, xG ${xg.toFixed(2)}, ${goal ? "goal" : "no goal"}`;
      const g = node("g", { class: "shot", tabindex: 0, role: "img", "aria-label": text }, svg);
      node("circle", { class: "dot", cx: x, cy: 68 - y, r: 0.7 + 3.6 * Math.sqrt(xg), fill: COLORS[side],
        "fill-opacity": goal ? 1 : 0.3, stroke: goal ? "var(--ink)" : COLORS[side], "stroke-width": goal ? 0.6 : 0.3 }, g);
      node("circle", { class: "hit", cx: x, cy: 68 - y, r: 3 }, g);
      const show = () => {
        const box = g.firstChild.getBoundingClientRect();
        showTip(box.x + box.width / 2, box.y, `xG ${xg.toFixed(2)}${goal ? ", goal" : ""}`,
          [[`${player}, ${minuteOf(shot)}`, COLORS[side]]]);
      };
      g.addEventListener("pointerenter", show);
      g.addEventListener("focus", show);
      g.addEventListener("pointerleave", hideTip);
      g.addEventListener("blur", hideTip);
    }
    const label = { y: 72.2, style: "font-size:3.1px" };
    node("text", { x: 0, ...label }, svg, `← ${match.away.name} attack`);
    node("text", { x: 105, ...label, "text-anchor": "end" }, svg, `${match.home.name} attack →`);
    $("map").replaceChildren(svg);
  }

  function drawTimeline() {
    const W = 480, H = 311, left = 34, right = 12, top = 12, bottom = 40;
    const end = Math.max(90, ...match.shots.map((s) => Math.ceil(s[1])));
    const lines = [0, 1].map((side) => {
      let sum = 0;
      return match.shots.filter((s) => s[0] === side).map((s) => ({ minute: s[1], total: (sum += s[4]), goal: s[5], player: s[6] }));
    });
    const totalAt = (side, minute) => lines[side].filter((p) => p.minute <= minute).at(-1)?.total ?? 0;
    const highest = Math.max(0.5, totalAt(0, end), totalAt(1, end));
    const step = highest > 2.5 ? 1 : highest > 1 ? 0.5 : 0.25;
    const max = Math.ceil(highest / step) * step;
    const x = (m) => left + (m / end) * (W - left - right);
    const y = (v) => H - bottom - (v / max) * (H - top - bottom);
    const summary = sides().map((s, i) => `${s.name} ${totalAt(i, end).toFixed(2)}`).join(", ");
    const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `xG over the match. Final totals: ${summary}.` });
    for (let v = 0; v <= max + 1e-9; v += step) {
      node("path", { d: `M${left} ${y(v)}H${W - right}`, stroke: v ? "var(--grid)" : "var(--axis)" }, svg);
      node("text", { x: left - 7, y: y(v) + 4, "text-anchor": "end" }, svg, String(v));
    }
    for (let m = 0; m <= end; m += 15) node("text", { x: x(m), y: H - bottom + 18, "text-anchor": "middle" }, svg, String(m));
    node("text", { x: (left + W - right) / 2, y: H - 5, "text-anchor": "middle" }, svg, "Minute");
    lines.forEach((points, side) => {
      let d = `M${x(0)} ${y(0)}`;
      for (const p of points) d += `H${x(p.minute)}V${y(p.total)}`;
      node("path", { d: `${d}H${x(end)}`, fill: "none", stroke: COLORS[side], "stroke-width": 2, "stroke-linejoin": "round" }, svg);
    });
    lines.forEach((points, side) => {
      for (const p of points.filter((q) => q.goal)) {
        node("circle", { cx: x(p.minute), cy: y(p.total), r: 5, fill: COLORS[side], stroke: "var(--ink)", "stroke-width": 1.5 }, svg);
      }
    });
    const cross = node("path", { stroke: "var(--muted)", visibility: "hidden" }, svg);
    svg.addEventListener("pointermove", (event) => {
      const box = svg.getBoundingClientRect();
      const at = ((event.clientX - box.x) / box.width) * W;
      const minute = Math.round(Math.min(end, Math.max(0, ((at - left) / (W - left - right)) * end)));
      cross.setAttribute("d", `M${x(minute)} ${top}V${H - bottom}`);
      cross.setAttribute("visibility", "visible");
      showTip(event.clientX, event.clientY, `Minute ${minute}`,
        sides().map((s, i) => [`${totalAt(i, minute + 0.999).toFixed(2)} ${s.name}`, COLORS[i]]));
    });
    svg.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
    $("timeline").replaceChildren(svg);
  }

  function fillTable() {
    const rows = [["Minute", "Team", "Player", "xG", "Result"]];
    for (const s of match.shots) rows.push([minuteOf(s), sides()[s[0]].name, s[6], s[4].toFixed(2), s[5] ? "Goal" : "No goal"]);
    $("shots").replaceChildren(...rows.map((cells, i) => {
      const tr = document.createElement("tr");
      tr.append(...cells.map((c) => Object.assign(document.createElement(i ? "td" : "th"), { textContent: c })));
      return tr;
    }));
  }

  function check() {
    const text = $("report").value;
    const problems = window.checkGrounding(text, match.facts, players, [match.home.name, match.away.name]);
    const box = $("verdict");
    const empty = !text.trim();
    box.className = problems.length || empty ? "no" : "ok";
    const title = document.createElement("strong");
    title.textContent = empty ? "There is no text to check." : problems.length
      ? "✗ The check rejects this report."
      : "✓ The check passes. Each number and player name is in the facts.";
    const list = document.createElement("ul");
    list.append(...problems.map((p) => Object.assign(document.createElement("li"), { textContent: p[0].toUpperCase() + p.slice(1) })));
    box.replaceChildren(title, ...(problems.length ? [list] : []));
  }

  function open(id) {
    match = matches.find((m) => String(m.id) === id) || matches[0];
    $("match").value = match.id;
    const { home, away } = match;
    $("score").textContent = `${home.name} ${home.score} - ${away.score} ${away.name}`;
    $("date").textContent = new Date(`${match.date}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
    $("legend").replaceChildren(...sides().map((s, i) => {
      const item = document.createElement("span");
      const key = document.createElement("i");
      key.style.background = COLORS[i];
      item.append(key, `${s.name}: ${s.xg.toFixed(2)} xG, ${s.shots} shots, ${s.on_target} on target, ${s.pass_share}% of passes`);
      return item;
    }));
    const drawn = match.shots.filter((s) => s[5]).length;
    const other = home.score + away.score - drawn;
    $("missing").textContent = other > 0 ? `${other} of the ${home.score + away.score} goals ${other > 1 ? "are" : "is"} not drawn: penalties and own goals are not in the shot data.` : "";
    drawMap();
    drawTimeline();
    fillTable();
    $("facts").textContent = match.facts;
    $("report").value = match.report;
    check();
  }

  for (const m of matches) {
    $("match").append(new Option(`${m.home.name} ${m.home.score} - ${m.away.score} ${m.away.name}`, m.id));
  }
  $("model").textContent = model;
  $("match").addEventListener("change", (e) => {
    history.replaceState(null, "", `#${e.target.value}`);
    open(e.target.value);
  });
  $("report").addEventListener("input", check);
  $("buttons").addEventListener("click", (event) => {
    const kind = event.target.dataset.edit;
    if (!kind) return;
    $("report").value = window.plantMistake(kind, $("report").value, match);
    check();
  });
  addEventListener("scroll", hideTip, { passive: true });
  open(location.hash.slice(1));
})();
