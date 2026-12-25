// Purple Desserts for Android: Purple Desserts Pairs, Purple Decoration, Comfy Cakes, Purple Dress Up Boutique,
// Purple Trivia Party, Purple Word Scramble, Purple Hangman and Purple Anagrams.
// 40 levels (data/content.json, made by tools/make_levels.py) and Easy, Medium, Hard in each game; players sign in, progress and a scoreboard are saved.
// Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU AGPL v3 or later.
"use strict";
const DIFFS = ["Easy", "Medium", "Hard"], MULT = { Easy: 1, Medium: 2, Hard: 3 }, MAX_LEVEL = 40;
const LV = window.PD_CONTENT.levels, levelName = g => n => `Level ${n}: ${g.levels[n - 1].name}`;
const main = $("main");
let round = 0, user = null, cur = null; // cur = {game, level, diff}
const timers = [];
function later(ms, fn) { const mine = round; timers.push(setTimeout(() => { if (mine === round) fn(); }, ms)); }
function stopTimers() { round++; while (timers.length) { const t = timers.pop(); clearTimeout(t); clearInterval(t); } }

// ---------- sounds: the same recorded-style effects as the desktop game ----------
const cache = {};
function play(name) {
  if (!prefs.sound) return;
  try { const a = (cache[name] = cache[name] || new Audio("sounds/" + name + ".wav")); a.currentTime = 0; a.play().catch(() => {}); }
  catch (e) { /* no sound available */ }
}

// ---------- players, progress, scores ----------
const data = Object.assign({ players: {}, scores: [], last: "" }, store.get("pd-data", {}));
const save = () => store.set("pd-data", data);
async function hashPw(pw, salt) {
  if (!pw) return "";
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: new TextEncoder().encode(salt), iterations: 100000 }, key, 256);
  return [...new Uint8Array(bits)].map(b => b.toString(16).padStart(2, "0")).join("");
}
function progress(game, diff) {
  const p = data.players[user].progress; p[game] = p[game] || {};
  return (p[game][diff] = p[game][diff] || { unlocked: 1, best: 0, played: 0, won: 0 });
}
function record(game, diff, level, won, score) {
  const pr = progress(game, diff); let unlocked = false;
  pr.played++;
  if (won) { pr.won++; if (level === pr.unlocked && level < MAX_LEVEL) { pr.unlocked++; unlocked = true; } }
  pr.best = Math.max(pr.best, score);
  if (score > 0) {
    data.scores.push({ player: data.players[user].name, game, score, level, difficulty: diff, date: today() });
    const keep = [];
    for (const g of new Set(data.scores.map(s => s.game))) keep.push(...data.scores.filter(s => s.game === g).sort((a, b) => b.score - a.score).slice(0, 50));
    data.scores = keep;
  }
  save(); return unlocked;
}
const today = () => { const d = new Date(), p = n => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };
const topScores = g => data.scores.filter(s => s.game === g).sort((a, b) => b.score - a.score).slice(0, 10);
const niceDate = iso => { const d = new Date(iso + "T12:00:00"); return isNaN(d) ? iso : d.toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" }); };

// ---------- page helpers ----------
function page(title, gameBar) {
  stopTimers(); main.textContent = ""; $("bar").hidden = !gameBar; $("nextBtn").hidden = true;
  $("title").textContent = title; $("title").focus();
}
function choice(label, items, parent) {
  const s = el("select", {}, ...items.map(i => el("option", { textContent: i, value: i })));
  (parent || main).append(el("label", {}, label, s)); return s;
}
function finish(won, score, msg) {
  cur.over = true;
  const { game, level, diff } = cur, unlocked = record(game.key, diff, level, won, score), pr = progress(game.key, diff);
  let t = msg + " ";
  if (won) {
    t += `Level passed! You scored ${score} points.`;
    if (score >= pr.best && pr.won > 1) t += " That is your best score!";
    if (unlocked) { later(2800, () => play("levelup")); t += ` Level ${level + 1} is now unlocked.`; }
    if (level < pr.unlocked) { $("nextBtn").hidden = false; t += " Tap Next level, or New game to play again."; }
    else t += " You finished the last level! Tap New game to play again.";
  } else t += "Level not passed. Tap New game to try again.";
  say(t);
}
const overMsg = () => say("This game is over. Tap New game.");

// ---------- Purple Desserts Pairs ----------
const Pairs = {
  key: "pairs", title: "Purple Desserts Pairs", levels: LV.pairs,
  diff: { Easy: [2500, 0], Medium: [1500, 3], Hard: [800, 2] },
  describe(d) { const [peek, per] = this.diff[d]; return `${d}: ${per ? per + " moves for each pair" : "no move limit"}. Cards that do not match stay up for ${peek / 1000} seconds.`; },
  play(level, diff) {
    const NAMES = ["Cupcake","Cookie","Donut","Brownie","Muffin","Pie","Lollipop","Ice cream","Pudding","Waffle","Macaron","Cherry tart",
      "Cheesecake","Eclair","Fudge","Jelly roll","Pancake","Sundae","Strudel","Toffee","Truffle"];
    const L = this.levels[level - 1], n = L.cards, pairs = n / 2, per = this.diff[diff][1], limit = pairs * per;
    const peek = L.quick ? Math.round(this.diff[diff][0] * 0.6) : this.diff[diff][0];
    const picked = shuffle([...NAMES]).slice(0, pairs), cards = shuffle([...picked, ...picked]), shown = new Set(), matched = new Set();
    let first = null, lock = false, moves = 0;
    const grid = el("div", { className: "grid4" }), btns = cards.map((_, i) => button("?", () => click(i)));
    grid.append(...btns); main.append(grid);
    const left = () => limit ? ` ${limit - moves} moves left.` : "";
    function refresh() {
      btns.forEach((b, i) => { const up = shown.has(i) || matched.has(i); b.textContent = up ? cards[i] : "?";
        b.className = "card " + (matched.has(i) ? "matched" : up ? "up" : "down");
        b.setAttribute("aria-label", `Card ${i+1}, row ${(i>>2)+1}, column ${i%4+1}, ` + (matched.has(i) ? "matched, " + cards[i] : up ? cards[i] : "face down")); });
    }
    function outOfMoves() { later(600, () => play("lose")); refresh(); finish(false, 0, `Out of moves. You found ${matched.size / 2} of ${pairs} pairs.`); }
    function click(i) {
      if (cur.over) return overMsg();
      if (lock || matched.has(i) || shown.has(i)) return;
      shown.add(i); play("flip");
      if (first === null) { first = i; say(`Card ${i+1} is ${cards[i]}. Pick another card.`); }
      else {
        const j = first; first = null; moves++;
        if (cards[i] === cards[j]) {
          for (const k of [i, j]) { matched.add(k); shown.delete(k); }
          if (matched.size === n) {
            play("win"); refresh();
            const score = (Math.max(pairs * 30, pairs * 100 - (moves - pairs) * 10) + level * 50) * MULT[diff];
            return finish(true, score, `You found all pairs in ${moves} moves!`);
          }
          play("match");
          if (limit && moves >= limit) return outOfMoves();
          say(`Match! ${cards[i]}. ${pairs - matched.size / 2} pairs left.${left()}`);
        } else {
          play("wrong"); lock = true;
          if (limit && moves >= limit) return outOfMoves();
          say(`Card ${i+1} is ${cards[i]}. No match with card ${j+1}, ${cards[j]}.${left()}`);
          later(peek, () => { shown.delete(i); shown.delete(j); lock = false; refresh(); });
        }
      }
      refresh();
    }
    refresh();
    return `Find the matching pairs. There are ${n} cards in ${n < 4 ? "one row of " + n : Math.floor(n / 4) + " rows of 4" + (n % 4 ? " and a last row of " + n % 4 : "")}.${limit ? ` You have ${limit} moves.` : ""}${L.quick ? " On this level the cards turn back faster." : ""} Tap a card to flip it. With TalkBack, double tap.`;
  }
};

// ---------- Comfy Cakes ----------
const Cakes = {
  key: "cakes", title: "Comfy Cakes", levels: LV.cakes,
  diff: { Easy: [0, .6, true], Medium: [90, .7, true], Hard: [45, .8, false] },
  describe(d) { const [s, need, h] = this.diff[d]; return `${d}: ${s ? s + " seconds for each order" : "No time limit"}. ${Math.round(need * 100)} percent of cakes must be perfect. ${h ? "You are told what was wrong." : "You are not told what was wrong."}`; },
  play(level, diff) {
    const ALL = { Flavor: ["Vanilla","Chocolate","Strawberry","Lemon","Red velvet","Carrot"], Shape: ["Round","Square","Heart","Star"],
      Icing: ["White","Pink","Brown","Yellow","Blue"], Topping: ["Cherry","Sprinkles","Candle","Nuts","Strawberries"], Layers: ["One layer","Two layers","Three layers"] };
    const { orders, parts, small } = this.levels[level - 1], [secs, needF, hints] = this.diff[diff], need = Math.ceil(orders * needF - 1e-9);
    const OPTS = {}; Object.keys(ALL).slice(0, parts).forEach(k => OPTS[k] = small ? ALL[k].slice(0, 4) : ALL[k]);
    let n = 0, score = 0, bonus = 0, left = 0, order = {}, text = "", tick = null;
    const label = el("p", { className: "info" }), timeP = el("p", { className: "info", hidden: !secs }); main.append(label, timeP);
    const sel = {}; for (const k in OPTS) sel[k] = choice(k, OPTS[k]);
    const timeText = () => secs && !cur.over ? ` ${left} seconds left.` : "";
    function next(prefix) {
      n++; for (const k in OPTS) { order[k] = pick(OPTS[k]); sel[k].selectedIndex = 0; }
      text = `Order ${n} of ${orders}: a ${order.Flavor} cake, ${order.Shape} shape` + (order.Icing ? `, ${order.Icing} icing` : "") +
        (order.Topping ? `, topped with ${order.Topping}` : "") + (order.Layers ? `, ${order.Layers.toLowerCase()}` : "") + ".";
      label.textContent = text;
      if (secs) {
        left = secs; timeP.textContent = `Time left: ${left} seconds`;
        clearInterval(tick); const mine = round;
        tick = setInterval(() => {
          if (mine !== round || cur.over) return clearInterval(tick);
          left--; timeP.textContent = `Time left: ${left} seconds`;
          if ((left === 30 || left === 10) && secs > left) say(`${left} seconds left.`);
          if (left > 0 && left <= 5) play("tick");
          if (left <= 0) { clearInterval(tick); play("timeout"); after("Time is up. The customer left without a cake. "); }
        }, 1000);
        timers.push(tick);
      }
      if (prefix !== undefined) say(prefix + text);
    }
    function after(msg) {
      if (n >= orders) {
        clearInterval(tick);
        const won = score >= need; later(2400, () => play(won ? "win" : "lose"));
        finish(won, won ? (score * 100 + bonus * 2 + level * 50) * MULT[diff] : 0,
          msg + `All orders done. You made ${score} perfect cakes out of ${orders}.` + (won ? "" : ` You needed ${need} to pass.`));
      } else next(msg);
    }
    main.append(button("Bake the cake", () => {
      if (cur.over) return overMsg();
      const wrong = Object.keys(OPTS).filter(k => sel[k].value !== order[k]);
      play("bake");
      if (wrong.length) later(1100, () => play("wrong")); else { score++; bonus += secs ? left : 0; later(1100, () => play("perfect")); }
      after(wrong.length ? (hints ? "Not quite. Wrong: " + wrong.join(", ").toLowerCase() + ". " : "Not quite. ") : "Perfect cake! ");
    }), button("Repeat the order", () => say(text + timeText())));
    next();
    return `Customers order cakes. Pick what matches the order, then tap Bake the cake. ${orders} orders. Make ${need} perfect cakes to pass.${secs ? ` You have ${secs} seconds for each order.` : ""} ${text}`;
  }
};

// ---------- shared parts of the five round games (content from content.js) ----------
const C = window.PD_CONTENT, PASS = { Easy: .6, Medium: .65, Hard: .8 };
const spell = w => w.split("").join(", ");
const passText = d => `${Math.round(PASS[d] * 100)} percent right to pass.`;
const timeRule = s => s ? `${s} seconds for each one.` : "No time limit.";
const ALL_WORDS = new Set([...Object.values(C.words).flat().map(w => w[0]), ...C.anagrams.flat().flatMap(p => [p[0], ...p[2]])]);
const sameLetters = (a, b) => [...a].sort().join("") === [...b].sort().join("");
const lettersOnly = s => s.toUpperCase().replace(/[^A-Z]/g, "");
// Runs a set of rounds (questions, words, customers). newRound(g) sets g.text; reveal() tells the answer.
function roundGame({ level, diff, total, secs, unit, newRound, reveal }) {
  const need = Math.ceil(total * PASS[diff] - 1e-9);
  const prompt = el("p", { className: "info" }), timeP = el("p", { className: "info", hidden: !secs });
  main.append(prompt, timeP);
  const g = { n: 0, right: 0, bonus: 0, left: 0, need, total, text: "", tick: null };
  g.timeText = () => secs && !cur.over ? ` ${g.left} seconds left.` : "";
  g.show = () => { prompt.textContent = g.text; };
  g.intro = rules => `${rules} Get ${need} of ${total} right to pass.${secs ? ` You have ${secs} seconds for each one.` : ""} ${g.text}`;
  g.next = prefix => {
    g.n++; newRound(g); g.show();
    if (secs) {
      g.left = secs; timeP.textContent = `Time left: ${g.left} seconds`;
      clearInterval(g.tick); const mine = round;
      g.tick = setInterval(() => {
        if (mine !== round || cur.over) return clearInterval(g.tick);
        g.left--; timeP.textContent = `Time left: ${g.left} seconds`;
        if ((g.left === 30 || g.left === 10) && secs > g.left) say(`${g.left} seconds left.`);
        if (g.left > 0 && g.left <= 5) play("tick");
        if (g.left <= 0) { clearInterval(g.tick); play("buzz"); g.done(false, "Time is up. " + reveal()); }
      }, 1000);
      timers.push(g.tick);
    }
    if (prefix !== undefined) say(prefix + g.text);
  };
  g.done = (ok, msg, pts) => {
    clearInterval(g.tick);
    if (ok) { g.right++; g.bonus += (pts || 0) + (secs ? g.left * 2 : 0); }
    if (g.n >= total) {
      const won = g.right >= need; later(1500, () => play(won ? "win" : "lose"));
      finish(won, won ? (g.bonus + level * 50) * MULT[diff] : 0,
        msg + `All done. You got ${g.right} of ${total} ${unit}.` + (won ? "" : ` You needed ${need} to pass.`));
    } else g.next(msg);
  };
  return g;
}
function wordInput(label, onEnter) {
  const i = el("input", { type: "text", maxLength: 12, autocomplete: "off", autocapitalize: "characters", spellcheck: false });
  i.addEventListener("keydown", e => { if (e.key === "Enter") onEnter(); });
  main.append(field(label, i)); return i;
}

// ---------- Purple Dress Up Boutique ----------
const DressUp = {
  key: "dressup", title: "Purple Dress Up Boutique", levels: LV.dressup, secs: { Easy: 0, Medium: 0, Hard: 60 },
  describe(d) {
    const h = { Easy: "Every piece says where it fits best.", Medium: "No labels, but you are told which pieces did not fit.", Hard: "No labels, and you are only told how many pieces fit." }[d];
    return `${d}: ${h} ${timeRule(this.secs[d])} ${passText(d)}`;
  },
  play(level, diff) {
    const D = C.dressup, { customers: total, parts: np } = this.levels[level - 1], parts = D.parts.slice(0, Math.min(np, D.parts.length)), useColor = np > D.parts.length;
    const place = t => D.themes[t].slice(2), names = shuffle([...D.names]).slice(0, total);
    let who = "", theme = "", color = "", loading = false;
    const g = roundGame({ level, diff, total, secs: this.secs[diff], unit: "happy customers", reveal: () => `${who} left the boutique. `,
      newRound(g) {
        who = names[g.n - 1]; theme = pick(Object.keys(D.themes)); color = pick(D.colors);
        loading = true; for (const s of Object.values(sel)) s.selectedIndex = 0; loading = false;
        g.text = `Customer ${g.n} of ${total}: ${who} is going to ${D.themes[theme]}.` + (useColor ? ` Her favorite color is ${color.toLowerCase()}.` : "");
      } });
    const sel = {};
    for (const [key, label, items] of parts)
      sel[key] = choice(label.replace("_", ""), ["No " + key + " chosen yet", ...items.map(([n, th]) => n + (diff === "Easy" ? ` (good for ${th.map(place).join(" and ")})` : ""))]);
    if (useColor) sel.color = choice("Color", ["No color chosen yet", ...D.colors]);
    for (const s of Object.values(sel)) s.addEventListener("change", () => { if (!loading) play("rustle"); });
    function chosen() {
      const out = {};
      for (const [key, , items] of parts) out[key] = sel[key].selectedIndex > 0 ? items[sel[key].selectedIndex - 1] : null;
      if (useColor) out.color = sel.color.selectedIndex > 0 ? D.colors[sel.color.selectedIndex - 1] : null;
      return out;
    }
    main.append(button("Show the outfit", () => {
      if (cur.over) return overMsg();
      const ch = chosen(), missing = Object.keys(ch).filter(k => !ch[k]);
      if (missing.length) { play("wrong"); return say("Please choose " + missing.join(", ") + " first."); }
      const wrong = Object.keys(ch).filter(k => k === "color" ? ch[k] !== color : !ch[k][1].includes(theme)), all = Object.keys(ch).length;
      play("camera");
      if (!wrong.length) { later(500, () => play("sparkle")); return g.done(true, `Gorgeous! ${who} loves her outfit for ${D.themes[theme]}. `, 40 * all); }
      later(600, () => play("wrong"));
      g.done(false, diff === "Hard" ? `${who} says ${all - wrong.length} of ${all} pieces fit. `
        : `${who} says these do not fit ${D.themes[theme]}: ${wrong.join(", ")}. ` + (useColor && wrong.includes("color") ? `Her favorite color is ${color.toLowerCase()}. ` : ""));
    }), button("Look in the mirror", () => {
      const ch = chosen(), bits = Object.entries(ch).filter(([, v]) => v).map(([k, v]) => k === "color" ? v : v[0]), missing = Object.keys(ch).filter(k => !ch[k]);
      say((bits.length ? "In the mirror: " + bits.join(", ") + "." : "Nothing chosen yet.") + (missing.length ? " Still to choose: " + missing.join(", ") + "." : "") + g.timeText());
    }), button("Repeat the customer", () => say(g.text + g.timeText())));
    g.next();
    return g.intro("Customers come to your boutique. Dress each one for her event: choose each piece, then tap Show the outfit. Look in the mirror tells you what she is wearing.");
  }
};

// ---------- Purple Trivia Party ----------
const Trivia = {
  key: "trivia", title: "Purple Trivia Party", levels: LV.trivia,
  secs: { Easy: 0, Medium: 30, Hard: 15 }, choices: { Easy: 3, Medium: 4, Hard: 4 },
  describe(d) { return `${d}: ${this.choices[d]} answers to choose from. ${timeRule(this.secs[d])} ${passText(d)}`; },
  play(level, diff) {
    const { questions: total, tier } = this.levels[level - 1], k = this.choices[diff], pool = shuffle([...C.trivia[tier]]).slice(0, total);
    let ans = "", opts = [];
    const g = roundGame({ level, diff, total, secs: this.secs[diff], unit: "questions right", reveal: () => `The answer was ${ans}. `,
      newRound(g) {
        const [q, a, ...w] = pool[g.n - 1]; ans = a; opts = shuffle([a, ...shuffle([...w]).slice(0, k - 1)]);
        btns.forEach((b, i) => { b.textContent = `${i + 1}. ${opts[i]}`; });
        g.text = `Question ${g.n} of ${total}: ${q} Answers: ` + opts.map((o, i) => `${i + 1}, ${o}.`).join(" ");
      } });
    const btns = Array.from({ length: k }, (_, i) => button("", () => {
      if (cur.over) return overMsg();
      if (opts[i] === ans) { play("ding"); g.done(true, `Right! ${ans}. `, 100); }
      else { play("buzz"); g.done(false, `Not quite. The answer was ${ans}. `); }
    }));
    main.append(...btns, button("Repeat the question", () => say(g.text + g.timeText())));
    g.next();
    return g.intro(`Answer ${total} questions. Tap an answer.`);
  }
};

// ---------- Purple Word Scramble and Purple Anagrams ----------
const WORD_DIFF = { secs: { Easy: 0, Medium: 90, Hard: 45 }, hints: { Easy: 3, Medium: 2, Hard: 1 }, clue: { Easy: true, Medium: true, Hard: false } };
const describeWords = d => `${d}: ${WORD_DIFF.clue[d] ? "You get a clue." : "No clue unless you use a hint."} ${WORD_DIFF.hints[d]} hints for each word. ${timeRule(WORD_DIFF.secs[d])} ${passText(d)}`;
// pickRound(n) returns {answer, accept (a Set), clue, shown (the letters), what}
function wordPuzzle(level, diff, total, pickRound, rules, onRound) {
  let r = {}, hints = 0, clueGiven = false;
  const words = () => `${r.what} ${spell(r.shown)}.` + (clueGiven ? ` Clue: ${r.clue}.` : "");
  const g = roundGame({ level, diff, total, secs: WORD_DIFF.secs[diff], unit: "words", reveal: () => `The word was ${r.answer}. `,
    newRound(g) {
      r = pickRound(g.n); hints = 0; clueGiven = WORD_DIFF.clue[diff]; input.value = "";
      letters.textContent = r.shown.split("").join("  "); letters.setAttribute("aria-label", "Letters: " + spell(r.shown));
      g.text = words(); if (onRound) onRound();
    } });
  const letters = el("p", { className: "letters", role: "text" }); main.append(letters);
  const input = wordInput("Your answer", check);
  function check() {
    if (cur.over) return overMsg();
    const guess = lettersOnly(input.value);
    if (!guess) return say("Type your answer first.");
    if (r.accept.has(guess)) { play("ding"); return g.done(true, `Yes! ${guess} is right. `, Math.max(20, 60 + 10 * guess.length - 25 * hints)); }
    play("wrong"); input.value = "";
    say(`${spell(guess)} is not it.${sameLetters(guess, r.shown) ? "" : " Use each letter once."} Try again.` + g.timeText());
  }
  main.append(button("Check my answer", check), button("Hint", () => {
    if (cur.over) return overMsg();
    if (hints >= WORD_DIFF.hints[diff]) { play("wrong"); return say("No hints left for this word."); }
    hints++; play("hint");
    if (!clueGiven) { clueGiven = true; g.text = words(); g.show(); return say(`Hint: ${r.clue}.`); }
    say(`Hint: the word starts with ${spell(r.answer.slice(0, hints - (WORD_DIFF.clue[diff] ? 0 : 1)))}.`);
  }), button("Spell the letters", () => say("Letters: " + spell(r.shown) + "." + g.timeText())),
    button("Repeat", () => say(g.text + g.timeText())),
    button("Skip this one", () => { if (cur.over) return overMsg(); play("wrong"); g.done(false, `Skipped. The word was ${r.answer}. `); }));
  g.next();
  return g.intro(rules);
}
const Scramble = {
  key: "scramble", title: "Purple Word Scramble", levels: LV.scramble,
  describe: describeWords,
  play(level, diff) {
    const { words: total, lengths: lens } = this.levels[level - 1], pool = shuffle(lens.flatMap(n => C.words[n])).slice(0, total);
    return wordPuzzle(level, diff, total, n => {
      const [answer, clue] = pool[n - 1], accept = new Set([answer, ...[...ALL_WORDS].filter(w => sameLetters(w, answer))]);
      let shown = answer; while (accept.has(shown)) shown = shuffle(answer.split("")).join("");
      return { answer, accept, clue, shown, what: `Word ${n} of ${total}. The letters are` };
    }, "Put the mixed-up letters in the right order to make a word. Type it and tap Check my answer.", () => play("tiles"));
  }
};
const Anagrams = {
  key: "anagrams", title: "Purple Anagrams", levels: LV.anagrams,
  describe: describeWords,
  play(level, diff) {
    const { words: total, groups } = this.levels[level - 1], pool = shuffle(groups.flatMap(i => C.anagrams[i])).slice(0, total);
    return wordPuzzle(level, diff, total, n => {
      const [given, clue, answers] = pool[n - 1];
      return { answer: answers[0], accept: new Set(answers), clue, shown: given, what: `Word ${n} of ${total}: make a new word from ${given}. The letters are` };
    }, "Use all the letters of a word to make a different word. Type it and tap Check my answer.");
  }
};

// ---------- Purple Hangman ----------
const Hangman = {
  key: "hangman", title: "Purple Hangman", levels: LV.hangman,
  misses: { Easy: 8, Medium: 6, Hard: 5 }, clue: { Easy: true, Medium: true, Hard: false },
  describe(d) { return `${d}: ${this.misses[d]} wrong guesses allowed for each word. ${this.clue[d] ? "You get a clue." : "No clue."} ${passText(d)}`; },
  play(level, diff) {
    const { words: total, lengths: lens } = this.levels[level - 1], pool = shuffle(lens.flatMap(n => C.words[n])).slice(0, total), max = this.misses[diff], useClue = this.clue[diff];
    let word = "", clue = "", found = new Set(), tried = new Set(), misses = 0;
    const spoken = () => [...word].map(ch => found.has(ch) ? ch : "blank").join(", ");
    const state = () => `The word: ${spoken()}. ${max - misses} wrong guesses left. Letters tried: ${[...tried].sort().join(", ") || "none yet"}.`;
    function show(g) {
      pat.textContent = [...word].map(ch => found.has(ch) ? ch : "_").join(" "); pat.setAttribute("aria-label", "Word: " + spoken());
      g.text = `Word ${g.n} of ${total}, ${word.length} letters.` + (useClue ? ` Clue: ${clue}.` : "") + " " + state(); g.show();
    }
    const g = roundGame({ level, diff, total, secs: 0, unit: "words", reveal: () => `The word was ${word}. `,
      newRound(g) { [word, clue] = pool[g.n - 1]; found = new Set(); tried = new Set(); misses = 0; input.value = ""; show(g); } });
    const pat = el("p", { className: "letters", role: "text" }); main.append(pat);
    const input = wordInput("Guess a letter or the whole word", guess);
    const solved = () => { play("ding"); g.done(true, `You solved it! The word is ${word}. `, 50 + 15 * (max - misses) + 10 * word.length); };
    function miss(msg) {
      misses++; play("wrong");
      if (misses >= max) { later(500, () => play("buzz")); return g.done(false, msg + `No wrong guesses left. The word was ${word}. `); }
      show(g); say(msg + state());
    }
    function guess() {
      if (cur.over) return overMsg();
      const t = lettersOnly(input.value); input.value = "";
      if (!t) return say("Type a letter first. " + state());
      if (t.length > 1) return t === word ? solved() : miss(`${t} is not the word. `);
      if (tried.has(t)) return say(`You already tried ${t}. ` + state());
      tried.add(t);
      if (!word.includes(t)) return miss(`No ${t}. `);
      found.add(t);
      if ([...word].every(ch => found.has(ch))) return solved();
      play("tile"); const k = word.split(t).length - 1; show(g);
      say(`Yes, ${t} is in the word` + (k > 1 ? ` ${k} times. ` : ". ") + state());
    }
    main.append(button("Check my guess", guess), button("Repeat the word so far", () => say(g.text)),
      button("Skip this word", () => { if (cur.over) return overMsg(); play("wrong"); g.done(false, `Skipped. The word was ${word}. `); }));
    g.next();
    return g.intro("Guess the hidden word one letter at a time. Type a letter and tap Check my guess. You can also type the whole word.");
  }
};
// ---------- Purple Decoration ----------
const DECO = C.decorate, DECO_COLORS = Object.fromEntries(DECO.colors);
const DECO_ITEMS = {};
for (const [kind, items] of DECO.kinds) for (const [name, colored, shape, own, prefer] of items) DECO_ITEMS[name] = { name, colored, shape, own, prefer, kind };
const DECO_GEOM = {
  cake: { top: ["ell", 180, 92, 84, 22], center: ["pt", 180, 92], edge: ["rim", 180, 92, 98, 28], sides: ["rect", 88, 104, 184, 76], bottom: ["rim", 180, 188, 100, 28] },
  pie: { top: ["ell", 180, 146, 74, 22], center: ["pt", 180, 146], edge: ["rim", 180, 146, 90, 30] },
  cupcake: { top: ["ell", 180, 112, 54, 26], center: ["pt", 180, 84], edge: ["rim", 180, 136, 66, 12] },
  cookie: { top: ["ell", 180, 125, 66, 66], center: ["pt", 180, 125], edge: ["rim", 180, 125, 82, 82] }
};
const DECO_COUNT = { top: 9, center: 1, edge: 14, sides: 10, bottom: 10 };
function seeded(n) { let s = (n * 2654435761) >>> 0 || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }
function decoPoints(spot, geom, rnd, n) {
  const g = geom[spot];
  if (g[0] === "pt") return [[g[1], g[2]]];
  if (g[0] === "rect") return Array.from({ length: n }, () => [g[1] + rnd() * g[3], g[2] + rnd() * g[4]]);
  const [, cx, cy, rx, ry] = g;
  if (g[0] === "rim") return Array.from({ length: n }, (_, k) => { const a = spot === "bottom" ? Math.PI * (k + .5) / n : 2 * Math.PI * k / n; return [cx + rx * Math.cos(a), cy + ry * Math.sin(a)]; });
  return Array.from({ length: n }, () => { const a = rnd() * 2 * Math.PI, r = Math.sqrt(rnd()) * .9; return [cx + rx * r * Math.cos(a), cy + ry * r * Math.sin(a)]; });
}
const Decorate = {
  key: "decorate", title: "Purple Decoration", levels: LV.decorate, extra: { Easy: 2, Medium: 2, Hard: 0 }, maxOn: 12,
  describe(d) {
    const h = { Easy: "You can check your dessert against the order before you serve it, and you are told what was missing.",
      Medium: "No checking before you serve, but you are told what was missing.",
      Hard: "No checking, no extra decorations, and you are only told how many parts were right." }[d];
    return `${d}: ${h} ${d === "Hard" ? "60 seconds, plus 20 seconds for each decoration." : "No time limit."} ${passText(d)}`;
  },
  play(level, diff) {
    const L = this.levels[level - 1], items = L.items, colorsCount = L.colors, spotsCount = L.spots, extraOk = this.extra[diff], maxOn = this.maxOn;
    const secs = diff === "Hard" ? 60 + 20 * items : 0;
    let free = false, dessert = "cupcake", base = null, bcolor = null, placed = [], order = null, who = "", loading = false;
    const names = shuffle([...C.dressup.names]);
    const spotText = (s, d) => Object.fromEntries(DECO.desserts[d || dessert].spots)[s];
    const decoText = (name, color, spot, d, colors = true, spots = true) => {
      const it = DECO_ITEMS[name]; const t = it.colored && colors && color ? `${color.toLowerCase()} ${name}` : name;
      return t + (spots && spot ? " " + spotText(spot, d) : "");
    };
    const baseText = (b, c) => c ? `${c.toLowerCase()} ${b}` : b;
    const join = p => p.length === 1 ? p[0] : p.slice(0, -1).join(", ") + " and " + p[p.length - 1];
    const g = roundGame({ level, diff, total: L.customers, secs, unit: "happy customers", reveal: () => `${who} could not wait any longer. `,
      newRound(g) {
        who = names[g.n - 1];
        const key = pick(L.desserts), d = DECO.desserts[key], [b, fixed] = pick(d.bases);
        const color = fixed ? null : pick(DECO.colors.slice(0, DECO.base_colors))[0], spots = d.spots.map(s => s[0]);
        const decos = shuffle(Object.keys(DECO_ITEMS)).slice(0, items).map(name => {
          const it = DECO_ITEMS[name], good = (it.prefer || []).filter(s => spots.includes(s));
          return [name, it.colored ? pick(DECO.colors)[0] : null, pick(good.length ? good : spots)];
        });
        order = { dessert: key, base: b, color, decos };
        setDessert(key);
        g.text = `Customer ${g.n} of ${L.customers}: ${who} wants ${d.a} with ${baseText(b, color)}, decorated with ${join(decos.map(o => decoText(...o, key, colorsCount, spotsCount)))}.`;
      } });
    // the free studio's dessert choice
    const freeBox = el("div", { hidden: true }); main.append(freeBox);
    const dessertSel = choice("Dessert to decorate", Object.keys(DECO.desserts), freeBox);
    dessertSel.addEventListener("change", () => { if (!loading && free) { setDessert(dessertSel.value); play("plop"); } });
    const baseSel = choice("Base frosting", ["No base yet"]), bcolorSel = choice("Base color", DECO.colors.slice(0, DECO.base_colors).map(c => c[0]));
    const fs = el("fieldset", {}, el("legend", { textContent: "Add a decoration" })); main.append(fs);
    const kindSel = choice("Kind", DECO.kinds.map(k => k[0]), fs), decoSel = choice("Decoration", [], fs);
    const dcolorSel = choice("Decoration color", DECO.colors.map(c => c[0]), fs), whereSel = choice("Where it goes", [], fs);
    fs.append(button("Add decoration", add));
    const onP = el("p", { className: "info" }), list = el("div"), canvas = el("canvas", { width: 360, height: 240, role: "img" });
    canvas.style.maxWidth = "100%";
    main.append(onP, list, canvas);
    const fill = (sel, opts) => { sel.textContent = ""; for (const o of opts) sel.append(el("option", { textContent: o, value: o })); sel.selectedIndex = 0; };
    function fillKind() { fill(decoSel, DECO.kinds[kindSel.selectedIndex][1].map(d => d[0])); onDeco(); }
    function onDeco() { const it = DECO_ITEMS[decoSel.value]; dcolorSel.disabled = !it.colored; dcolorSel.parentNode.querySelector(".hint")?.remove(); if (!it.colored) dcolorSel.parentNode.append(el("span", { className: "hint", textContent: ` ${it.name} come in their own colors.` })); }
    kindSel.addEventListener("change", fillKind); decoSel.addEventListener("change", onDeco);
    const baseInfo = () => baseSel.selectedIndex > 0 ? DECO.desserts[dessert].bases[baseSel.selectedIndex - 1] : null;
    function onBase() {
      if (loading) return;
      const b = baseInfo(); base = b ? b[0] : null; bcolorSel.disabled = !b || b[1] !== null;
      bcolor = b && b[1] === null ? bcolorSel.value : null;
      if (b) play("spread"); refresh();
    }
    baseSel.addEventListener("change", onBase); bcolorSel.addEventListener("change", onBase);
    function setDessert(key) {
      loading = true; dessert = key; base = null; bcolor = null; placed = [];
      const d = DECO.desserts[key];
      fill(baseSel, ["No base yet", ...d.bases.map(b => b[0])]); bcolorSel.selectedIndex = 0; bcolorSel.disabled = true;
      fill(whereSel, d.spots.map(s => s[1]));
      loading = false; refresh();
    }
    function describeDessert() {
      let t = `Your ${dessert} has ${base ? baseText(base, bcolor) : "no base yet"}.`;
      t += placed.length ? " Decorations: " + placed.map((p, i) => `${i + 1}, ${decoText(...p)}.`).join(" ") : " No decorations yet.";
      return t;
    }
    function refresh() {
      onP.textContent = placed.length ? `On your dessert: ${placed.length} decoration${placed.length !== 1 ? "s" : ""}. Tap a decoration to take it off.` : "On your dessert: no decorations yet.";
      list.textContent = "";
      placed.forEach((p, i) => list.append(button(`Take off ${i + 1}: ${decoText(...p)}`, () => remove(i))));
      canvas.setAttribute("aria-label", "Picture of your dessert. " + describeDessert());
      draw();
    }
    function add() {
      if (cur.over && !free) return overMsg();
      if (placed.length >= maxOn) { play("wrong"); return say(`Your dessert is full. It holds ${maxOn} decorations. Take one off first.`); }
      const it = DECO_ITEMS[decoSel.value], color = it.colored ? dcolorSel.value : null, spot = DECO.desserts[dessert].spots[whereSel.selectedIndex][0];
      placed.push([it.name, color, spot]);
      play(["sprinkles", "dots", "dust", "sparkle"].includes(it.shape) ? "sprinkle" : it.kind === "Piped icing" || it.shape === "drip" ? "squeeze" : "plop");
      refresh();
      say(`Added ${decoText(it.name, color, spot)}. ${placed.length} decoration${placed.length !== 1 ? "s" : ""} on your dessert.`);
    }
    function remove(i) {
      if (i < 0 || i >= placed.length) return say("There are no decorations to take off.");
      const p = placed.splice(i, 1)[0]; play("rustle"); refresh();
      const kids = list.querySelectorAll("button"); (kids[Math.min(i, kids.length - 1)] || baseSel).focus();
      say(`Took off ${decoText(...p)}. ${placed.length} left.`);
    }
    function compare() {
      const o = order, fixes = []; let right = 0;
      const want = baseText(o.base, o.color);
      if (!base) fixes.push(`spread the base: ${want}`);
      else if (base !== o.base || bcolor !== o.color) fixes.push(`the base should be ${want}, not ${baseText(base, bcolor)}`);
      else right++;
      const unused = [...placed];
      for (const [name, color, spot] of o.decos) {
        const hit = unused.findIndex(p => p[0] === name && (!colorsCount || !color || p[1] === color) && (!spotsCount || p[2] === spot));
        if (hit >= 0) { unused.splice(hit, 1); right++; continue; }
        const near = unused.findIndex(p => p[0] === name);
        if (near >= 0) {
          const p = unused.splice(near, 1)[0], bits = [];
          if (colorsCount && color && p[1] !== color) bits.push(`be ${color.toLowerCase()}, not ${p[1].toLowerCase()}`);
          if (spotsCount && p[2] !== spot) bits.push(`go ${spotText(spot)}, not ${spotText(p[2])}`);
          fixes.push(`the ${name} should ` + bits.join(" and "));
        } else fixes.push("add " + decoText(name, color, spot, undefined, colorsCount, spotsCount));
      }
      const extra = unused.length - extraOk;
      if (extra > 0) fixes.push(`take off ${extra} extra decoration${extra > 1 ? "s" : ""}` + (extraOk ? ` (a customer accepts up to ${extraOk} of your own)` : " (this customer wants only what was ordered)"));
      return [right, fixes];
    }
    const btn = {};
    btn.serve = button("Serve to the customer", () => {
      if (cur.over) return overMsg();
      if (!base && !placed.length) { play("wrong"); return say("Your dessert is still plain. Choose a base frosting first."); }
      const [right, fixes] = compare(), total = 1 + order.decos.length;
      if (!fixes.length) { play("register"); later(900, () => play("sparkle")); return g.done(true, `Delicious! ${who} loves the ${order.dessert}. `, 20 + 30 * items + 10 * items * (colorsCount + spotsCount)); }
      later(300, () => play("wrong"));
      g.done(false, diff === "Hard" ? `${who} says ${right} of ${total} parts are right` + (fixes.some(f => f.startsWith("take off")) ? ", and there are extra decorations. " : ". ") : `${who} says: ${fixes.join("; ")}. `);
    });
    btn.check = button("Check against the order", () => {
      if (cur.over) return overMsg();
      const [, fixes] = compare(); play("hint");
      say((fixes.length ? "Still to do: " + fixes.join("; ") + "." : "Everything matches the order. Tap Serve to the customer.") + g.timeText());
    });
    btn.look = button("Look at my dessert", () => say(describeDessert() + (free ? "" : g.timeText())));
    btn.undo = button("Undo the last decoration", () => remove(placed.length - 1));
    btn.fresh = button("Start a fresh dessert", () => { setDessert(dessert); play("rustle"); say(`A fresh, plain ${dessert} is ready to decorate.`); });
    btn.repeat = button("Repeat the order", () => say(g.text + g.timeText()));
    btn.show = button("Show it off and save it", () => {
      if (!base && !placed.length) { play("wrong"); return say("Your dessert is still plain. Choose a base or add a decoration first."); }
      const text = describeDessert(), p = data.players[user];
      p.creations = p.creations || []; p.creations.push({ date: today(), text }); p.creations = p.creations.slice(-50); save();
      play("camera"); setTimeout(() => play("sparkle"), 600);
      say(`${pick(["Beautiful!", "That looks delicious!", "What a work of art!", "Wonderful decorating!", "So pretty!", "A real showstopper!"])} ${text} Saved to your creations. You have ${p.creations.length}. You can read them on the scoreboard.`);
    });
    btn.free = button("Free decorating studio", () => {
      stopTimers(); free = true; mode();
      loading = true; dessertSel.value = dessert; loading = false; setDessert(dessert);
      say("Free decorating studio. Choose a cake, pie, cupcake or cookie, and decorate it any way you like. Tap Show it off to save it to your creations. Tap Back to customer orders when you are done.");
      dessertSel.focus();
    });
    btn.back = button("Finish the studio, back to customer orders", () => start(cur.game, cur.level, cur.diff));
    function mode() {
      freeBox.hidden = !free;
      for (const [k, b] of Object.entries(btn)) b.hidden = ["serve", "repeat", "free"].includes(k) ? free : k === "check" ? free || diff !== "Easy" : ["show", "back"].includes(k) ? !free : false;
      for (const p of main.querySelectorAll("p.info")) if (p.textContent.startsWith("Time left")) p.hidden = free || !secs;
      if (free) { g.text = "Free decorating studio. No customers, no timer: decorate any dessert you like."; g.show(); }
    }
    main.append(...Object.values(btn));
    function draw() {
      const cx = canvas.getContext && canvas.getContext("2d"); if (!cx) return;
      cx.fillStyle = "#f7f0ff"; cx.fillRect(0, 0, 360, 240);
      const b = baseInfo(), baseCol = b ? (b[1] || DECO_COLORS[bcolor] || "#ffffff") : null, lattice = b && b[0] === "lattice crust";
      const ell = (x, y, rx, ry, col, line = true) => { cx.beginPath(); cx.ellipse(x, y, rx, ry, 0, 0, 2 * Math.PI); cx.fillStyle = col; cx.fill(); if (line) { cx.strokeStyle = "#3b1560"; cx.lineWidth = 1.5; cx.stroke(); } };
      const poly = (pts, col) => { cx.beginPath(); pts.forEach(([x, y], i) => i ? cx.lineTo(x, y) : cx.moveTo(x, y)); cx.closePath(); cx.fillStyle = col; cx.fill(); };
      if (dessert === "cake") {
        const side = baseCol || "#e8c48a"; ell(180, 188, 100, 28, side); cx.fillStyle = side; cx.fillRect(80, 92, 200, 96);
        cx.strokeStyle = "#3b1560"; cx.beginPath(); cx.moveTo(80, 92); cx.lineTo(80, 188); cx.moveTo(280, 92); cx.lineTo(280, 188); cx.stroke();
        ell(180, 92, 100, 28, baseCol || "#f0d39c");
      } else if (dessert === "pie") {
        poly([[84, 146], [276, 146], [252, 196], [108, 196]], "#a8a8b0"); ell(180, 146, 96, 32, "#d9a05b");
        ell(180, 146, 80, 25, lattice || !baseCol ? "#b0303a" : baseCol);
      } else if (dessert === "cupcake") {
        poly([[118, 138], [242, 138], [226, 206], [134, 206]], "#c9a8f0"); cx.strokeStyle = "#7b3fb5"; cx.lineWidth = 1.5;
        for (let x = 130; x < 236; x += 14) { cx.beginPath(); cx.moveTo(x, 140); cx.lineTo(180 + (x - 180) * .75, 204); cx.stroke(); }
        ell(180, 128, 66, 22, "#c98a4a");
        if (baseCol) for (const [ry, rx, y] of [[30, 64, 120], [24, 50, 104], [18, 34, 90]]) ell(180, y, rx, ry, baseCol);
      } else {
        ell(180, 125, 90, 90, "#d9a05b"); cx.fillStyle = "#8c5a2b";
        for (const [x, y] of [[140, 90], [215, 110], [170, 170], [230, 160], [125, 150]]) { cx.beginPath(); cx.arc(x, y, 5, 0, 2 * Math.PI); cx.fill(); }
        if (baseCol) ell(180, 125, 80, 80, baseCol);
      }
      const clipEll = (x, y, rx, ry) => { cx.save(); cx.beginPath(); cx.ellipse(x, y, rx, ry, 0, 0, 2 * Math.PI); cx.clip(); };
      if (lattice) {
        clipEll(180, 146, 80, 25); cx.strokeStyle = "#d9a05b"; cx.lineWidth = 7; cx.beginPath();
        for (let k = -5; k <= 5; k++) { cx.moveTo(180 + k * 24 - 40, 116); cx.lineTo(180 + k * 24 + 40, 176); cx.moveTo(180 + k * 24 + 40, 116); cx.lineTo(180 + k * 24 - 40, 176); }
        cx.stroke(); cx.restore();
      }
      const geom = DECO_GEOM[dessert];
      placed.forEach(([name, color, spot], idx) => {
        const it = DECO_ITEMS[name], cols = it.colored && color ? [DECO_COLORS[color]] : (it.own || ["#ffffff"]), rnd = seeded(idx * 7919 + name.length + 1);
        let big = spot === "center" ? 2.2 : 1;
        if (it.shape === "lattice") {
          const t = geom.top; clipEll(t[1], t[2], t[3], t[4]); cx.strokeStyle = cols[0]; cx.lineWidth = 3; cx.beginPath();
          for (let k = -6; k <= 6; k++) { cx.moveTo(t[1] + k * 16 - 30, t[2] - 40); cx.lineTo(t[1] + k * 16 + 30, t[2] + 40); cx.moveTo(t[1] + k * 16 + 30, t[2] - 40); cx.lineTo(t[1] + k * 16 - 30, t[2] + 40); }
          cx.stroke(); cx.restore(); return;
        }
        if (it.shape === "text") {
          const s = geom[spot], [x, y] = s[0] === "rect" ? [s[1] + s[3] / 2, s[2] + s[4] / 2] : [s[1], s[2]];
          cx.font = "15px sans-serif"; cx.textAlign = "center"; cx.textBaseline = "middle"; cx.fillStyle = cols[0]; cx.fillText(name.replace(" writing", ""), x, y); return;
        }
        let n = it.shape === "dust" ? 60 : ["sprinkles", "sparkle"].includes(it.shape) ? 24 : DECO_COUNT[spot], pts;
        if (["sprinkles", "sparkle", "dust"].includes(it.shape) && spot === "center") { big = 1; pts = Array.from({ length: 12 }, () => [geom.center[1] + (rnd() * 28 - 14), geom.center[2] + (rnd() * 16 - 8)]); }
        else pts = decoPoints(spot, geom, rnd, n);
        pts.forEach(([x, y], k) => { cx.fillStyle = cx.strokeStyle = cols[k % cols.length]; mark(cx, it.shape, x, y, big, rnd); });
      });
    }
    function mark(cx, shape, x, y, s, rnd) {
      const outline = () => { cx.fill(); cx.strokeStyle = "rgba(51,26,77,.55)"; cx.lineWidth = .8; cx.stroke(); };
      cx.lineWidth = 2 * s; cx.lineCap = "butt"; cx.beginPath();
      if (shape === "blob") { cx.arc(x, y, 5 * s, 0, 2 * Math.PI); outline(); }
      else if (shape === "dots") { cx.arc(x, y, 2.6 * s, 0, 2 * Math.PI); outline(); }
      else if (shape === "star" || shape === "sparkle") {
        const p = shape === "star" ? 5 : 4, [r1, r2] = shape === "star" ? [6 * s, 2.6 * s] : [4 * s, 1.2 * s];
        for (let k = 0; k < p * 2; k++) { const r = k % 2 ? r2 : r1, a = -Math.PI / 2 + k * Math.PI / p; cx[k ? "lineTo" : "moveTo"](x + r * Math.cos(a), y + r * Math.sin(a)); }
        cx.closePath(); outline();
      } else if (shape === "wave") { cx.moveTo(x - 7 * s, y); cx.bezierCurveTo(x - 3 * s, y - 6 * s, x + 3 * s, y + 6 * s, x + 7 * s, y); cx.stroke(); }
      else if (shape === "drip") { cx.lineWidth = 4 * s; cx.lineCap = "round"; cx.moveTo(x, y); cx.lineTo(x, y + (8 + rnd() * 10) * s); cx.stroke(); }
      else if (shape === "flower") {
        for (let k = 0; k < 5; k++) { const a = k * 2 * Math.PI / 5; cx.beginPath(); cx.arc(x + 4 * s * Math.cos(a), y + 4 * s * Math.sin(a), 2.6 * s, 0, 2 * Math.PI); cx.fill(); }
        cx.fillStyle = "#ffe14d"; cx.beginPath(); cx.arc(x, y, 2 * s, 0, 2 * Math.PI); cx.fill();
      } else if (shape === "leaf") { cx.ellipse(x, y, 6 * s, 2.6 * s, rnd() * Math.PI, 0, 2 * Math.PI); cx.fill(); }
      else if (shape === "heart") { const r = 3 * s; cx.arc(x - r, y, r, Math.PI, 0); cx.arc(x + r, y, r, Math.PI, 0); cx.lineTo(x, y + 3 * r); cx.closePath(); outline(); }
      else if (shape === "sprinkles") { const a = rnd() * Math.PI; cx.lineWidth = 2.4; cx.lineCap = "round"; cx.moveTo(x - 3 * Math.cos(a), y - 3 * Math.sin(a)); cx.lineTo(x + 3 * Math.cos(a), y + 3 * Math.sin(a)); cx.stroke(); }
      else if (shape === "stick") { cx.lineWidth = 3 * s; cx.moveTo(x, y + 8 * s); cx.lineTo(x, y - 6 * s); cx.arc(x + 3 * s, y - 6 * s, 3 * s, Math.PI, 0); cx.stroke(); }
      else if (shape === "candle") { cx.fillRect(x - 2 * s, y - 14 * s, 4 * s, 14 * s); cx.fillStyle = "#ffa61a"; cx.beginPath(); cx.arc(x, y - 17 * s, 2.6 * s, 0, 2 * Math.PI); cx.fill(); }
      else if (shape === "dust") { cx.arc(x, y, 1.2, 0, 2 * Math.PI); cx.fill(); }
    }
    fillKind();
    g.next(); mode();
    return g.intro(`Customers order decorated desserts. Choose the base frosting and its color, then add each decoration: choose the kind, the decoration, its color and where it goes, and tap Add decoration. Look at my dessert tells you what is on it.${diff === "Easy" ? " Check against the order tells you what is still to do." : ""} The free decorating studio lets you decorate anything you like.`);
  }
};
const GAMES = [Pairs, Decorate, Cakes, DressUp, Trivia, Scramble, Hangman, Anagrams];
GAMES.forEach(g => { g.levelName = levelName(g); });

// ---------- pages ----------
function signIn() {
  user = null; cur = null; page("Purple Desserts", false);
  const names = Object.values(data.players).map(p => p.name).sort();
  main.append(el("p", { textContent: "Sign in to save your progress and scores." }),
    el("p", { textContent: names.length ? "Players on this phone: " + names.join(", ") + "." : "No players yet. Type your name and tap Create new player." }));
  const name = el("input", { type: "text", maxLength: 24, autocomplete: "username", value: data.last || "" });
  const pw = el("input", { type: "password", autocomplete: "current-password" });
  main.append(field("Your name", name), field("Password (you can leave it empty)", pw));
  async function go(create) {
    const nm = name.value.trim().replace(/\s+/g, " "), key = nm.toLowerCase();
    if (!nm) { play("wrong"); say("Please type your name first."); return name.focus(); }
    const p = data.players[key];
    if (create && p) { play("wrong"); return say(`There is already a player called ${nm}. Tap Sign in instead.`); }
    if (!create && !p) { play("wrong"); return say(`There is no player called ${nm}. Tap Create new player to make one.`); }
    if (create) {
      const salt = Math.random().toString(36).slice(2) + Date.now().toString(36);
      data.players[key] = { name: nm, salt, password: await hashPw(pw.value, salt), progress: {}, difficulty: {} };
    } else if (p.password && p.password !== await hashPw(pw.value, p.salt)) { play("wrong"); say("That password is not right. Please try again."); return pw.focus(); }
    user = key; data.last = nm; save(); play("doorbell");
    menu((create ? "Welcome, " : "Welcome back, ") + nm + ". ");
  }
  main.append(button("Sign in", () => go(false)), button("Create new player", () => go(true)), settingsPanel());
  pw.addEventListener("keydown", e => { if (e.key === "Enter") go(false); });
  say("Sign in. Type your name and password, then tap Sign in. New here? Type a name and tap Create new player.");
}
function menu(prefix) {
  if (!user) return signIn();
  cur = null; page("Purple Desserts", false);
  main.append(el("h2", { textContent: `Signed in as ${data.players[user].name}. Choose a game.` }));
  for (const g of GAMES) main.append(button(g.title, () => setup(g)));
  main.append(button("Scoreboard", scores), button("Sign out", () => { play("door"); signIn(); }), settingsPanel());
  say((prefix || "") + "Main menu. Choose a game, the scoreboard, or sign out.");
}
function setup(g) {
  page(g.title, false);
  main.append(el("p", { textContent: "Choose how hard it is and which level to play." }));
  const fs = el("fieldset", {}, el("legend", { textContent: "Difficulty" }));
  const saved = data.players[user].difficulty[g.key] || "Easy";
  const radios = DIFFS.map(d => {
    const r = el("input", { type: "radio", name: "diff", value: d, checked: d === saved, onchange: update });
    fs.append(el("label", { className: "check" }, r, " " + d, el("span", { className: "hint", textContent: " — " + g.describe(d).slice(d.length + 2) })));
    return r;
  });
  const lv = el("select"), info = el("p");
  main.append(fs, field("Level", lv), info);
  const diff = () => radios.find(r => r.checked).value;
  function update() {
    const pr = progress(g.key, diff()); lv.textContent = "";
    for (let n = 1; n <= pr.unlocked; n++) lv.append(el("option", { value: n, textContent: g.levelName(n) }));
    lv.value = pr.unlocked;
    info.textContent = `Levels unlocked: ${pr.unlocked} of ${MAX_LEVEL}. Best score: ${pr.best}. Games won: ${pr.won} of ${pr.played}.`;
  }
  update();
  main.append(button("Start playing", () => start(g, +lv.value, diff())), button("Back to menu", () => menu()));
  say(`${g.title}. Choose Easy, Medium or Hard, pick a level, then tap Start playing.`);
}
function start(g, level, diff) {
  data.players[user].difficulty[g.key] = diff; save();
  page(g.title, true);
  cur = { game: g, level, diff, over: false };
  main.append(el("p", { className: "info", textContent: `Level ${level} of ${MAX_LEVEL}, ${diff}.` }));
  say(`Level ${level}, ${diff}. ` + g.play(level, diff));
}
function scores() {
  page("Scoreboard", false);
  main.append(el("p", { textContent: "The top 10 scores for each game." }));
  for (const g of GAMES) {
    main.append(el("h2", { textContent: g.title }));
    const t = topScores(g.key);
    main.append(t.length ? el("ol", {}, ...t.map(s => el("li", { textContent: `${s.player}, ${s.score} points, level ${s.level}, ${s.difficulty}, ${niceDate(s.date)}.` })))
      : el("p", { textContent: "No scores yet." }));
  }
  const p = data.players[user];
  main.append(el("h2", { textContent: `Your progress, ${p.name}` }));
  for (const g of GAMES) {
    const parts = DIFFS.map(d => (p.progress[g.key] || {})[d]).map((pr, i) => pr && pr.played ? `${DIFFS[i]}: level ${pr.unlocked} of ${MAX_LEVEL} unlocked, best score ${pr.best}, won ${pr.won} of ${pr.played} games.` : "").filter(Boolean);
    main.append(el("p", { textContent: `${g.title}: ` + (parts.join(" ") || "not played yet.") }));
  }
  const made = p.creations || [];
  main.append(el("h2", { textContent: `Your desserts from the Purple Decoration studio: ${made.length || "none yet"}` }));
  if (made.length) main.append(el("ol", {}, ...[...made].reverse().map(c => el("li", { textContent: `${niceDate(c.date)}: ${c.text}` }))));
  main.append(button("Back to menu", () => menu()));
  say("Scoreboard. Swipe to read the scores.");
}

$("menuBtn").onclick = () => menu();
$("newBtn").onclick = () => start(cur.game, cur.level, cur.diff);
$("nextBtn").onclick = () => start(cur.game, cur.level + 1, cur.diff);
window.appBack = () => { if (!user || (!cur && $("title").textContent === "Purple Desserts")) return false; menu(); return true; };
signIn();
