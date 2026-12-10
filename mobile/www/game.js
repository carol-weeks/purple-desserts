// Purple Desserts for Android: Purple Desserts Pairs, Purple Desserts Shop, Comfy Cakes.
// 5 levels and Easy, Medium, Hard in each game; players sign in, progress and a scoreboard are saved.
// Copyright (C) 2026 carol. GNU AGPL v3 or later.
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
const GAMES = [Pairs, Shop, Cakes];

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
