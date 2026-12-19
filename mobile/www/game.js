// Purple Desserts for Android: Purple Desserts Pairs, Purple Desserts Shop, Comfy Cakes, Purple Dress Up Boutique,
// Purple Trivia Party, Purple Word Scramble, Purple Hangman and Purple Anagrams.
// 5 levels and Easy, Medium, Hard in each game; players sign in, progress and a scoreboard are saved.
// Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU AGPL v3 or later.
"use strict";
const DIFFS = ["Easy", "Medium", "Hard"], MULT = { Easy: 1, Medium: 2, Hard: 3 }, MAX_LEVEL = 5;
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
  key: "pairs", title: "Purple Desserts Pairs", levels: [8, 12, 16, 20, 24],
  diff: { Easy: [2500, 0], Medium: [1500, 3], Hard: [800, 2] },
  levelName: n => `Level ${n}: ${Pairs.levels[n - 1]} cards`,
  describe(d) { const [peek, per] = this.diff[d]; return `${d}: ${per ? per + " moves for each pair" : "no move limit"}. Cards that do not match stay up for ${peek / 1000} seconds.`; },
  play(level, diff) {
    const NAMES = ["Cupcake","Cookie","Donut","Brownie","Muffin","Pie","Lollipop","Ice cream","Pudding","Waffle","Macaron","Cherry tart"];
    const n = this.levels[level - 1], pairs = n / 2, [peek, per] = this.diff[diff], limit = pairs * per;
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
    return `Find the matching pairs. There are ${n} cards in ${n / 4} rows of 4.${limit ? ` You have ${limit} moves.` : ""} Tap a card to flip it. With TalkBack, double tap.`;
  }
};

// ---------- Purple Desserts Shop ----------
const Shop = {
  key: "shop", title: "Purple Desserts Shop", levels: [[3,4],[3,5],[4,6],[4,7],[5,8]],
  diff: { Easy: [12, false], Medium: [10, false], Hard: [8, true] },
  levelName: n => `Level ${n}: ${Shop.levels[n-1][0]} slots, ${Shop.levels[n-1][1]} colors`,
  describe(d) { const [g, rep] = this.diff[d]; return `${d}: ${g} guesses. ${rep ? "Colors can repeat." : "Colors never repeat."}`; },
  play(level, diff) {
    const [size, nc] = this.levels[level - 1], [maxG, rep] = this.diff[diff];
    const colors = ["Red","Blue","Green","Yellow","Purple","Orange","Pink","White"].slice(0, nc);
    const secret = rep ? Array.from({ length: size }, () => pick(colors)) : shuffle([...colors]).slice(0, size);
    let n = 0;
    const slots = Array.from({ length: size }, (_, i) => choice(`Slot ${i + 1} color`, colors));
    const count = a => a.reduce((m, x) => (m[x] = (m[x] || 0) + 1, m), {});
    main.append(button("Check my guess", () => {
      if (cur.over) return overMsg();
      const g = slots.map(s => s.value), exact = g.filter((x, i) => x === secret[i]).length;
      const cg = count(g), cs = count(secret);
      const color = Object.keys(cg).reduce((t, k) => t + Math.min(cg[k], cs[k] || 0), 0) - exact;
      n++;
      const t = `Guess ${n}: ${g.join(", ")}. ${exact} in the right place, ${color} right color in the wrong place.`;
      list.append(el("li", { textContent: t }));
      if (exact === size) { play("register"); later(1300, () => play("win")); finish(true, ((maxG - n + 1) * 40 + level * 100) * MULT[diff], `You cracked it in ${n} guesses!`); }
      else if (n >= maxG) { play("lose"); finish(false, 0, "Out of guesses. The pattern was " + secret.join(", ") + "."); }
      else { play("coin"); say(t + ` ${maxG - n} guesses left.`); }
    }));
    const list = el("ul"); main.append(el("h2", { textContent: "Guess history" }), list);
    return `Crack the secret pattern of ${size} colors, from ${nc} colors. ${rep ? "Colors can repeat." : "Colors never repeat."} Choose a color for each slot, then tap Check my guess. You get ${maxG} guesses.`;
  }
};

// ---------- Comfy Cakes ----------
const Cakes = {
  key: "cakes", title: "Comfy Cakes", levels: [[3,2],[4,3],[5,4],[5,5],[6,5]],
  diff: { Easy: [0, .6, true], Medium: [90, .7, true], Hard: [45, .8, false] },
  levelName: n => `Level ${n}: ${Cakes.levels[n-1][0]} orders, ${Cakes.levels[n-1][1]} choices each`,
  describe(d) { const [s, need, h] = this.diff[d]; return `${d}: ${s ? s + " seconds for each order" : "No time limit"}. ${Math.round(need * 100)} percent of cakes must be perfect. ${h ? "You are told what was wrong." : "You are not told what was wrong."}`; },
  play(level, diff) {
    const ALL = { Flavor: ["Vanilla","Chocolate","Strawberry","Lemon","Red velvet","Carrot"], Shape: ["Round","Square","Heart","Star"],
      Icing: ["White","Pink","Brown","Yellow","Blue"], Topping: ["Cherry","Sprinkles","Candle","Nuts","Strawberries"], Layers: ["One layer","Two layers","Three layers"] };
    const [orders, parts] = this.levels[level - 1], [secs, needF, hints] = this.diff[diff], need = Math.ceil(orders * needF - 1e-9);
    const OPTS = {}; Object.keys(ALL).slice(0, parts).forEach(k => OPTS[k] = level <= 2 ? ALL[k].slice(0, 4) : ALL[k]);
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
  key: "dressup", title: "Purple Dress Up Boutique", levels: [[3,2],[3,3],[4,4],[4,5],[5,6]], secs: { Easy: 0, Medium: 0, Hard: 60 },
  levelName: n => `Level ${n}: ${DressUp.levels[n-1][0]} customers, ${DressUp.levels[n-1][1]} things to choose` + (n === 5 ? ", with favorite colors" : ""),
  describe(d) {
    const h = { Easy: "Every piece says where it fits best.", Medium: "No labels, but you are told which pieces did not fit.", Hard: "No labels, and you are only told how many pieces fit." }[d];
    return `${d}: ${h} ${timeRule(this.secs[d])} ${passText(d)}`;
  },
  play(level, diff) {
    const D = C.dressup, [total, np] = this.levels[level - 1], parts = D.parts.slice(0, Math.min(np, D.parts.length)), useColor = np > D.parts.length;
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
  key: "trivia", title: "Purple Trivia Party", levels: [[5,"easy"],[7,"easy"],[7,"medium"],[9,"medium"],[10,"hard"]],
  secs: { Easy: 0, Medium: 30, Hard: 15 }, choices: { Easy: 3, Medium: 4, Hard: 4 },
  levelName: n => `Level ${n}: ${Trivia.levels[n-1][0]} ${Trivia.levels[n-1][1]} questions`,
  describe(d) { return `${d}: ${this.choices[d]} answers to choose from. ${timeRule(this.secs[d])} ${passText(d)}`; },
  play(level, diff) {
    const [total, tier] = this.levels[level - 1], k = this.choices[diff], pool = shuffle([...C.trivia[tier]]).slice(0, total);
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
  key: "scramble", title: "Purple Word Scramble", levels: [[4,[4]],[5,[5]],[5,[6]],[6,[7]],[6,[8,9]]],
  levelName: n => `Level ${n}: ${Scramble.levels[n-1][0]} words of ${Scramble.levels[n-1][1].join(" and ")} letters`,
  describe: describeWords,
  play(level, diff) {
    const [total, lens] = this.levels[level - 1], pool = shuffle(lens.flatMap(n => C.words[n])).slice(0, total);
    return wordPuzzle(level, diff, total, n => {
      const [answer, clue] = pool[n - 1], accept = new Set([answer, ...[...ALL_WORDS].filter(w => sameLetters(w, answer))]);
      let shown = answer; while (accept.has(shown)) shown = shuffle(answer.split("")).join("");
      return { answer, accept, clue, shown, what: `Word ${n} of ${total}. The letters are` };
    }, "Put the mixed-up letters in the right order to make a word. Type it and tap Check my answer.", () => play("tiles"));
  }
};
const Anagrams = {
  key: "anagrams", title: "Purple Anagrams", levels: [[4,3],[5,4],[5,5],[5,6],[5,7]],
  levelName: n => `Level ${n}: ${Anagrams.levels[n-1][0]} words of ${Anagrams.levels[n-1][1]} letters` + (n === MAX_LEVEL ? " or more" : ""),
  describe: describeWords,
  play(level, diff) {
    const total = this.levels[level - 1][0], pool = shuffle([...C.anagrams[level - 1]]).slice(0, total);
    return wordPuzzle(level, diff, total, n => {
      const [given, clue, answers] = pool[n - 1];
      return { answer: answers[0], accept: new Set(answers), clue, shown: given, what: `Word ${n} of ${total}: make a new word from ${given}. The letters are` };
    }, "Use all the letters of a word to make a different word. Type it and tap Check my answer.");
  }
};

// ---------- Purple Hangman ----------
const Hangman = {
  key: "hangman", title: "Purple Hangman", levels: [[3,[4]],[3,[5]],[4,[6]],[4,[7]],[5,[8,9]]],
  misses: { Easy: 8, Medium: 6, Hard: 5 }, clue: { Easy: true, Medium: true, Hard: false },
  levelName: n => `Level ${n}: ${Hangman.levels[n-1][0]} words of ${Hangman.levels[n-1][1].join(" and ")} letters`,
  describe(d) { return `${d}: ${this.misses[d]} wrong guesses allowed for each word. ${this.clue[d] ? "You get a clue." : "No clue."} ${passText(d)}`; },
  play(level, diff) {
    const [total, lens] = this.levels[level - 1], pool = shuffle(lens.flatMap(n => C.words[n])).slice(0, total), max = this.misses[diff], useClue = this.clue[diff];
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
const GAMES = [Pairs, Shop, Cakes, DressUp, Trivia, Scramble, Hangman, Anagrams];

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
  main.append(button("Back to menu", () => menu()));
  say("Scoreboard. Swipe to read the scores.");
}

$("menuBtn").onclick = () => menu();
$("newBtn").onclick = () => start(cur.game, cur.level, cur.diff);
$("nextBtn").onclick = () => start(cur.game, cur.level + 1, cur.diff);
window.appBack = () => { if (!user || (!cur && $("title").textContent === "Purple Desserts")) return false; menu(); return true; };
signIn();
