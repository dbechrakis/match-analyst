// The grounding check of app/grounding.py, line for line, so that it runs in the browser.
// tests/demo.test.js compares it with the results of the Python version.
(function (root) {
  "use strict";
  // Python's \w and \b know every alphabet, JavaScript's do not, so both are spelled out here.
  const W = "[\\p{L}\\p{N}_]";
  const B = `(?:(?<=${W})(?!${W})|(?<!${W})(?=${W}))`;
  const re = (source, flags) => new RegExp(source.replaceAll("\\b", B), flags + "u");

  const NUMBER = /\d+(?:\.\d+)?/g;
  const WORD = /[\p{L}\p{Nl}\p{No}]+/gu;
  const UNSUPPORTED_TERMS = ["possession"];
  const DATA_LACKS = re("\\b(?:data|facts)\\b.*\\b(?:does\\s+not|doesn't|do\\s+not|don't|cannot|can't|can\\s+not)\\s+" +
    "(?:show|contain|include|have|measure|record|determine|tell|give)\\b", "i");
  const COMMON_WORD_SURNAMES = ["Given", "Grant", "Long", "Rose", "Young"];
  const SENTENCE_START = /(?:^|[.!?]\s+|\n\s*)([\p{L}\p{Nl}\p{No}]+)/gu;
  const COUNT_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen " +
    "fifteen sixteen seventeen eighteen nineteen twenty").split(" ");
  const WORD_VALUES = Object.fromEntries(COUNT_WORDS.map((w, i) => [w, i]));
  WORD_VALUES.twice = 2;
  WORD_VALUES.thrice = 3;
  const COUNTED = "(?:goals?|shots?|chances?|passes|attempts?|saves?)";
  const WORDS = COUNT_WORDS.join("|");
  const NUMBER_WORD = re(`\\b(${WORDS})\\b(?=\\s+(?:[\\p{L}\\p{N}_\\-]+\\s+)?${COUNTED}\\b)|\\b(twice|thrice)\\b`, "gi");
  const CLAUSE_SPLIT = re("(?<!\\b[A-Za-z])[.!?;:]\\s+|,\\s+|\\s*\\n\\s*" +
    "|\\s+(?:vs\\.?|versus|compared (?:to|with)|than|while|whereas|but|and|against)\\s+" +
    "|(?<=[\\d%])\\s+to\\s+(?=\\d)" +
    "|\\s+(?:outpaced|outperformed|outshot|outscored|outnumbered|exceeded|surpassed|dwarfed|trailed|lagged)\\s+", "i");
  const BRACKET_PAIR = /\(\s*[\d.]+%?\s*(?:vs\.?|versus|to|and|-|–)\s*[\d.]+%?\s*\)/giu;
  const CHANCE_COUNT = re(`\\b(?:\\d+|${WORDS})\\s+(?:[\\p{L}\\p{N}_\\-]+\\s+)?chances?\\b`, "gi");
  const SIGNED = /(?<=[ (=:])(?<![\d%] )([-+−])(\d+(?:\.\d+)?)/gu;
  const DIFFERENCES = /^Differences \(.+ minus (.+?)\): (.*)$/mu;
  const COMPARED_PAIR = /\(\s*([\d.]*\d)%?\s*(?:vs\.?|versus|to|-|–)\s*([\d.]*\d)%?\s*\)/giu;
  const COMPARATIVE = re("\\b(?:more|fewer|less|higher|lower|greater|better|worse)\\b", "i");
  const SENTENCE = re("(?<!\\b[A-Z])[.!?]\\s+|\\s*\\n\\s*", "");

  const wordsOf = (text) => new Set(text.match(WORD) || []);
  const decimalsOf = (token) => (token.includes(".") ? token.split(".")[1].length : 0);

  // [token, value, decimals] for every number in the text: digits, and number words if `words`
  function numbers(text, words = true) {
    const out = (text.match(NUMBER) || []).map((t) => [t, Number(t), decimalsOf(t)]);
    if (words) for (const m of text.matchAll(NUMBER_WORD)) out.push([m[0], WORD_VALUES[m[0].toLowerCase()], 0]);
    return out;
  }

  // Python rounds an exact half to the even digit (0.25 becomes 0.2)
  function round(value, decimals) {
    const scaled = value * 10 ** decimals;
    if (Number.isInteger(value * 1024) && scaled % 1 === 0.5) {
      const low = Math.floor(scaled);
      return (low % 2 === 0 ? low : low + 1) / 10 ** decimals;
    }
    return Number(value.toFixed(decimals));
  }

  function isGrounded(value, decimals, facts) {
    for (const fact of facts) {
      if (decimals === 0 ? value === fact : Math.abs(round(fact, decimals) - value) < 1e-9) return true;
    }
    return false;
  }

  function badSigns(text, facts) {
    const lines = facts.match(DIFFERENCES);
    const [second, listed] = lines ? [lines[1], lines[2]] : ["", ""];
    const differences = [...listed.matchAll(/([-+])(\d+(?:\.\d+)?)/g)].map((m) => Number(m[1] + m[2]));
    const unsigned = numbers(listed ? facts.replaceAll(listed, "") : facts, false).map((n) => n[1]);
    const bad = [];
    for (const sentence of text.split(SENTENCE)) {
      for (const [, sign, number] of sentence.matchAll(SIGNED)) {
        const plus = sign === "+";
        const token = (plus ? "+" : "-") + number;
        const decimals = decimalsOf(number);
        const value = Number(number);
        const wanted = differences.filter((d) => (d > 0) === plus).map(Math.abs);
        const other = differences.filter((d) => (d < 0) === plus).map(Math.abs);
        if (value === 0 || isGrounded(value, decimals, wanted)) continue;
        if (isGrounded(value, decimals, other)) {
          if (!(second && sentence.includes(second))) bad.push(token);
        } else if (!plus && isGrounded(value, decimals, unsigned)) bad.push(token);
      }
    }
    return bad;
  }

  function factEntities(facts, teamNames, roster) {
    const lines = facts.split("\n");
    const lineWords = lines.map(wordsOf);
    const teams = [...new Set(teamNames)].filter((t) => t && facts.includes(t));
    const teamWords = new Set(teams.flatMap((t) => [...wordsOf(t)]));
    const players = [...wordsOf(facts)].filter((w) => roster.has(w) && !teamWords.has(w));
    const values = (hit) => new Set(lines.flatMap((line, i) => (hit(line, i) ? numbers(line, false).map((n) => n[1]) : [])));
    return [
      new Map(teams.map((t) => [t, values((line) => line.includes(t))])),
      new Map(players.map((p) => [p, values((line, i) => lineWords[i].has(p))])),
    ];
  }

  function badAttributions(text, facts, teamNames, roster) {
    const [teams, players] = factEntities(facts, teamNames, roster);
    const key = (set) => [...set].sort((a, b) => a - b).join(" ");
    const bad = [];
    for (const sentence of text.split(SENTENCE)) {
      if (sentence.toLowerCase().includes("respectively")) continue;
      for (const clause of sentence.replace(BRACKET_PAIR, "").replace(CHANCE_COUNT, "").split(CLAUSE_SPLIT)) {
        if (!clause || !clause.trim()) continue;
        const words = wordsOf(clause);
        const namedPlayers = [...players.keys()].filter((p) => words.has(p)).sort();
        const namedTeams = [...teams.keys()].filter((t) => clause.includes(t));
        let entity, allowed;
        if (new Set(namedPlayers.map((p) => key(players.get(p)))).size === 1) {
          entity = namedPlayers.join(" ");
          allowed = players.get(namedPlayers[0]);
        } else if (!namedPlayers.length && namedTeams.length === 1) {
          entity = namedTeams[0];
          allowed = teams.get(entity);
        } else continue;
        for (const [token, value, decimals] of numbers(clause)) {
          if (!isGrounded(value, decimals, allowed)) bad.push(`${token} (${entity})`);
        }
      }
    }
    return bad;
  }

  function badPairs(text, facts, teamNames, roster) {
    const [teams, players] = factEntities(facts, teamNames, roster);
    const bad = [];
    for (const sentence of text.split(SENTENCE)) {
      for (const m of sentence.matchAll(COMPARED_PAIR)) {
        const clause = sentence.slice(0, m.index).split(CLAUSE_SPLIT).at(-1);
        const named = [...teams.keys()].filter((t) => clause.includes(t));
        if (named.length !== 1 || !COMPARATIVE.test(clause) || [...wordsOf(clause)].some((w) => players.has(w))) continue;
        const [[first, value, decimals], [, other, otherDecimals]] = numbers(m[0], false);
        const allowed = teams.get(named[0]);
        if (!isGrounded(value, decimals, allowed) && isGrounded(other, otherDecimals, allowed)) bad.push(`${first} (${named[0]})`);
      }
    }
    return bad;
  }

  function badTeams(text, facts, teamNames, roster) {
    const [teams, players] = factEntities(facts, teamNames, roster);
    const own = new Map([...players.keys()].map((p) => [p, new Set()]));
    for (const line of facts.split("\n")) {
      if (!line.startsWith("- ") && !line.startsWith("Best chance")) continue;
      const listed = [...teams.keys()].filter((t) => line.includes(t));
      for (const word of wordsOf(line)) if (own.has(word)) listed.forEach((t) => own.get(word).add(t));
    }
    const L = "[\\p{L}\\p{Nl}\\p{No}]";
    const bad = [];
    for (const team of [...teams.keys()].sort()) {
      const name = team.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const after = [...text.matchAll(re(`\\b${name}['’]s?\\s+(?:${L}\\.\\s*)*(${L}+)(?:[\\s\\-](${L}+))?`, "g"))];
      const before = [...text.matchAll(re(`(${L}+)\\s+\\(${name}\\)`, "g"))].map((m) => m[1]);
      const found = after.map(([, word, next]) => (own.has(word) ? word : /^\p{Lu}/u.test(word) ? next : "")).concat(before);
      for (const p of new Set(found)) if (own.get(p)?.size === 1 && !own.get(p).has(team)) bad.push(`${p} (${team})`);
    }
    return bad;
  }

  // Short descriptions of every problem, in the words of the app. An empty list means the text passes.
  function checkGrounding(text, facts, roster, teamNames) {
    const factValues = numbers(facts, false).map((n) => n[1]);
    const badNumbers = numbers(text).filter(([, v, d]) => !isGrounded(v, d, factValues)).map((n) => n[0]);
    badNumbers.push(...badSigns(text, facts).filter((t) => !badNumbers.includes(t)));
    const textWords = wordsOf(text);
    const starts = [...text.matchAll(SENTENCE_START)].map((m) => m[1]);
    for (const word of COMMON_WORD_SURNAMES) {
      const atStart = starts.filter((s) => s === word).length;
      if (atStart && (text.match(re(`\\b${word}\\b`, "g")) || []).length === atStart) textWords.delete(word);
    }
    const factWords = wordsOf(facts);
    const badNames = [...textWords].filter((w) => roster.has(w) && !factWords.has(w)).sort();
    const badTerms = UNSUPPORTED_TERMS.filter((t) => text.toLowerCase().includes(t) && !facts.toLowerCase().includes(t) &&
      !text.split(SENTENCE).filter((s) => s.toLowerCase().includes(t)).every((s) => DATA_LACKS.test(s)));
    const given = [...badAttributions(text, facts, teamNames, roster), ...badPairs(text, facts, teamNames, roster)];
    const teams = badTeams(text, facts, teamNames, roster);
    const wrong = [...new Set(given)].filter((a) => !badNumbers.includes(a.split(" (")[0]));
    const out = [];
    if (badNumbers.length) out.push(`numbers not in the facts: ${badNumbers.join(", ")}`);
    if (badNames.length) out.push(`players not in the facts: ${badNames.join(", ")}`);
    if (badTerms.length) out.push(`terms the data cannot support: ${badTerms.join(", ")}`);
    if (wrong.length) out.push(`numbers given to the wrong team or player: ${wrong.join(", ")}`);
    if (teams.length) out.push(`players given to the wrong team: ${teams.join(", ")}`);
    return out;
  }

  root.checkGrounding = checkGrounding;
})(typeof window === "undefined" ? globalThis : window);
