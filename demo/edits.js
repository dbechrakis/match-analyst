// The mistakes that the buttons of the demo plant in a report.
(function (root) {
  "use strict";
  // Superstars of 2016 who did not play in the Euros, so they are in the dataset but in none of these matches
  const ABSENT = ["Messi", "Neymar"];
  root.plantMistake = function (kind, text, match) {
    const home = match.home.name, away = match.away.name;
    if (kind === "number") {
      const known = new Set((match.facts.match(/\d+(?:\.\d+)?/g) || []).map(Number));
      const isShotCount = (token, rest) => !token.includes(".") && /^\s+(?:[a-z-]+\s+)?shots?\b/.test(rest);
      const all = [...text.matchAll(/\d+(?:\.\d+)?/g)];
      const hit = all.find((m) => isShotCount(m[0], text.slice(m.index + m[0].length))) || all[0];
      if (!hit) return text;
      const step = hit[0].includes(".") ? 0.13 : 3;
      let value = Number(hit[0]);
      do value += step; while (known.has(Number(value.toFixed(2))));
      const shown = hit[0].includes(".") ? value.toFixed(2) : String(value);
      return text.slice(0, hit.index) + shown + text.slice(hit.index + hit[0].length);
    }
    if (kind === "swap") return text.replaceAll(home, "\0").replaceAll(away, home).replaceAll("\0", away);
    if (kind === "player") return `${text.trimEnd()} ${ABSENT.find((p) => !match.facts.includes(p))} was the most creative player.`;
    if (kind === "possession") return `${text.trimEnd()} ${home} also had more possession.`;
    return match.report;
  };
})(typeof window === "undefined" ? globalThis : window);
