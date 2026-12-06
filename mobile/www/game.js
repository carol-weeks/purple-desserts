// Purple Desserts for Android: Purple Desserts Pairs, Purple Desserts Shop, Comfy Cakes.
"use strict";
const SOUNDS = { click: [[440,.05]], flip: [[660,.07]], match: [[660,.1],[880,.15]], wrong: [[220,.25]],
  bake: [[300,.1],[400,.1],[500,.1],[700,.2]], win: [[523,.12],[659,.12],[784,.12],[1047,.3]], lose: [[392,.2],[330,.2],[262,.4]] };
const play = n => tone(SOUNDS[n]);
const main = $("main");
let game = null, round = 0;
function choice(label, items) {
  const s = el("select", {}, ...items.map(i => el("option", { textContent: i, value: i })));
  main.append(el("label", {}, label, s)); return s;
}
function pairs() {
  const NAMES = ["Star","Moon","Sun","Heart","Cloud","Flower","Fish","Bell"], mine = round;
  const cards = shuffle([...NAMES, ...NAMES]), shown = new Set(), matched = new Set();
  let first = null, lock = false, moves = 0;
  const grid = el("div", { className: "grid4" }), btns = cards.map((_, i) => button("?", () => click(i)));
  grid.append(...btns); main.append(grid);
  function refresh() {
    btns.forEach((b, i) => { const up = shown.has(i) || matched.has(i); b.textContent = up ? cards[i] : "?";
      b.setAttribute("aria-label", `Card ${i+1}, row ${(i>>2)+1}, column ${i%4+1}, ` + (matched.has(i) ? "matched, " + cards[i] : up ? cards[i] : "face down")); });
  }
  function click(i) {
    if (lock || matched.has(i) || shown.has(i)) return;
    shown.add(i); play("flip");
    if (first === null) { first = i; say(`Card ${i+1} is ${cards[i]}. Pick another card.`); }
    else {
      const j = first; first = null; moves++;
      if (cards[i] === cards[j]) {
        for (const k of [i, j]) { matched.add(k); shown.delete(k); }
        if (matched.size === 16) { play("win"); say(`You found all pairs in ${moves} moves! Press New game to play again.`); }
        else { play("match"); say(`Match! ${cards[i]}. ${8 - matched.size/2} pairs left.`); }
      } else {
        play("wrong"); lock = true; say(`Card ${i+1} is ${cards[i]}. No match with card ${j+1}, ${cards[j]}.`);
        setTimeout(() => { if (mine !== round) return; shown.delete(i); shown.delete(j); lock = false; refresh(); }, 1500);
      }
    }
    refresh();
  }
  refresh(); say("Purple Desserts Pairs. Find the matching pairs. There are 16 cards in a 4 by 4 grid. Tap a card to flip it. With TalkBack, double tap.");
}
function shop() {
  const COLORS = ["Red","Blue","Green","Yellow","Purple","Orange"], secret = shuffle([...COLORS]).slice(0, 4);
  let n = 0, over = false;
  const slots = [1,2,3,4].map(i => choice("Slot " + i + " color", COLORS));
  main.append(button("Check my guess", () => {
    if (over) return say("Game over. Press New game.");
    const g = slots.map(s => s.value), exact = g.filter((x, i) => x === secret[i]).length;
    const color = new Set(g.filter(x => secret.includes(x))).size - exact;
    n++;
    const t = `Guess ${n}: ${g.join(", ")}. ${exact} in the right place, ${color} right color in the wrong place.`;
    list.append(el("li", { textContent: t }));
    if (exact === 4) { over = true; play("win"); say(`You cracked it in ${n} guesses! Press New game to play again.`); }
    else if (n >= 10) { over = true; play("lose"); say("Out of guesses. The pattern was " + secret.join(", ") + "."); }
    else { play("click"); say(t + ` ${10 - n} guesses left.`); }
  }));
  const list = el("ul"); main.append(el("h2", { textContent: "Guess history" }), list);
  say("Purple Desserts Shop. Crack the secret pattern of 4 colors. Colors never repeat. Choose a color for each slot, then press Check my guess. You get 10 guesses.");
}
function cakes() {
  const OPTS = { Flavor: ["Vanilla","Chocolate","Strawberry","Lemon"], Shape: ["Round","Square","Heart"], Icing: ["White","Pink","Brown","Yellow"], Topping: ["Cherry","Sprinkles","Candle","Nuts"] };
  let n = 0, score = 0, over = false, order = {}; const mine = round;
  const label = el("p"); main.append(label);
  const sel = {}; for (const k in OPTS) sel[k] = choice(k, OPTS[k]);
  function next() {
    n++; for (const k in OPTS) { order[k] = pick(OPTS[k]); sel[k].selectedIndex = 0; }
    label.textContent = `Order ${n} of 5: a ${order.Flavor} cake, ${order.Shape} shape, ${order.Icing} icing, topped with ${order.Topping}.`;
    return label.textContent;
  }
  main.append(button("Bake the cake", () => {
    if (over) return say("Game over. Press New game.");
    const wrong = Object.keys(OPTS).filter(k => sel[k].value !== order[k]);
    play("bake"); if (!wrong.length) score++;
    const msg = wrong.length ? "Not quite. Wrong: " + wrong.join(", ") + ". " : "Perfect cake! ";
    if (n >= 5) { over = true; setTimeout(() => { if (mine === round) play(score >= 3 ? "win" : "lose"); }, 700); say(msg + `All orders done. You scored ${score} out of 5. Press New game to play again.`); }
    else say(msg + next());
  }));
  say("Comfy Cakes. Match each order, then press Bake the cake. " + next());
}
const GAMES = { "Purple Desserts Pairs": pairs, "Purple Desserts Shop": shop, "Comfy Cakes": cakes };
function start(name) { round++; game = name; main.textContent = ""; $("bar").hidden = false; $("title").textContent = name; $("title").focus(); GAMES[name](); }
function menu() {
  round++; game = null; main.textContent = ""; $("bar").hidden = true; $("title").textContent = "Purple Desserts"; $("title").focus();
  for (const n in GAMES) main.append(button(n, () => start(n)));
  main.append(settingsPanel()); say("Welcome to Purple Desserts. Choose a game.");
}
$("menuBtn").onclick = menu; $("newBtn").onclick = () => start(game);
window.appBack = () => { if (!game) return false; menu(); return true; };
menu();
