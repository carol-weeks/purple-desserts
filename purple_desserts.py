#!/usr/bin/env python3
"""Purple Desserts - eight accessible games in one hub: Purple Desserts Pairs, Purple Desserts Shop, Comfy Cakes,
Purple Dress Up Boutique, Purple Trivia Party, Purple Word Scramble, Purple Hangman and Purple Anagrams.
GTK3, fully keyboard playable, labelled for Orca, with realistic sound effects.
Each game has 5 levels and Easy, Medium and Hard. Players sign in, their progress is saved,
and a scoreboard keeps the best scores.
Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU AGPL v3 or later."""
import os, sys, json, math, random, shutil, subprocess, hashlib, secrets, time, tempfile
from collections import Counter
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

VERSION = "2.1.0"
DIFFICULTIES = ("Easy", "Medium", "Hard")
MULTIPLIER = {"Easy": 1, "Medium": 2, "Hard": 3}
MAX_LEVEL = 5


# ---------- sound (recorded-style effects made by tools/make_sounds.py) ----------
def find_sound_dir():
    here = os.path.dirname(os.path.realpath(__file__))
    for d in (os.path.join(here, "sounds"), os.path.join(here, "..", "share", "purple-desserts", "sounds")):
        if os.path.isdir(d):
            return d
    return None


SOUND_DIR = find_sound_dir()
PLAYER = shutil.which("paplay") or shutil.which("aplay")
sound_on = True


def play(name):
    if not (sound_on and PLAYER and SOUND_DIR):
        return
    path = os.path.join(SOUND_DIR, name + ".wav")
    if os.path.exists(path):
        try:
            subprocess.Popen([PLAYER, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass


# ---------- players, progress and scores ----------
DATA_DIR = os.path.join(GLib.get_user_data_dir(), "purple-desserts")
DATA_FILE = os.path.join(DATA_DIR, "players.json")


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200000).hex()


class Store:
    """Saves players, their progress and the scoreboard in one JSON file."""

    def __init__(self):
        self.data = {"version": 1, "players": {}, "scores": [], "last": ""}
        self.broken = False
        try:
            with open(DATA_FILE, encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.broken = True  # never overwrite a file we could not read

    def save(self):
        if self.broken:
            return False
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=DATA_DIR, prefix=".players-")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, DATA_FILE)
            return True
        except OSError:
            return False

    def names(self):
        return sorted((p["name"] for p in self.data["players"].values()), key=str.casefold)

    def create(self, name, password):
        key = name.casefold()
        if key in self.data["players"]:
            return None, f"There is already a player called {name}. Choose Sign in instead."
        salt = secrets.token_hex(16)
        self.data["players"][key] = {
            "name": name, "salt": salt,
            "password": hash_password(password, salt) if password else "",
            "progress": {}, "difficulty": {}, "sound": True, "created": time.strftime("%Y-%m-%d")}
        self.data["last"] = name
        self.save()
        return key, ""

    def sign_in(self, name, password):
        key = name.casefold()
        p = self.data["players"].get(key)
        if not p:
            return None, f"There is no player called {name}. Choose Create new player to make one."
        if p["password"] and not secrets.compare_digest(p["password"], hash_password(password, p["salt"])):
            return None, "That password is not right. Please try again."
        self.data["last"] = p["name"]
        self.save()
        return key, ""

    def player(self, key):
        return self.data["players"][key]

    def progress(self, key, game, diff):
        prog = self.player(key)["progress"].setdefault(game, {})
        return prog.setdefault(diff, {"unlocked": 1, "best": 0, "played": 0, "won": 0})

    def record(self, key, game, diff, level, won, score):
        """Save a finished game. Returns True if a new level was unlocked."""
        pr = self.progress(key, game, diff)
        pr["played"] += 1
        unlocked = False
        if won:
            pr["won"] += 1
            if level == pr["unlocked"] and level < MAX_LEVEL:
                pr["unlocked"] += 1
                unlocked = True
        pr["best"] = max(pr["best"], score)
        if score > 0:
            self.data["scores"].append({"player": self.player(key)["name"], "game": game, "score": score,
                                        "level": level, "difficulty": diff, "date": time.strftime("%Y-%m-%d")})
            # keep the best 50 for each game
            keep = []
            for g in {s["game"] for s in self.data["scores"]}:
                keep += sorted((s for s in self.data["scores"] if s["game"] == g),
                               key=lambda s: -s["score"])[:50]
            self.data["scores"] = keep
        self.save()
        return unlocked

    def top(self, game, n=10):
        return sorted((s for s in self.data["scores"] if s["game"] == game), key=lambda s: -s["score"])[:n]


# ---------- look: large text, strong colors and a clear focus outline for sighted players ----------
CSS = b"""
window { background-color: #ffffff; color: #1a1024; }
* { font-size: 15pt; }
.heading { font-size: 19pt; font-weight: bold; color: #4a1f73; }
.info { font-weight: bold; color: #4a1f73; }
.status { border: 2px solid #5b2a86; border-radius: 8px; padding: 10px; background-color: #f6efff; }
button { padding: 8px 14px; }
button:focus, combobox:focus button, entry:focus, radiobutton:focus, checkbutton:focus, textview:focus {
  outline: 4px solid #e07000; outline-offset: 2px; }
button.card { font-size: 17pt; font-weight: bold; min-height: 64px; background-image: none;
  border: 2px solid #3b1560; }
button.card-down { background-color: #5b2a86; color: #ffffff; }
button.card-up { background-color: #ffffff; color: #1a1024; }
button.card-matched { background-color: #1e6b33; color: #ffffff; }
button.card label { color: inherit; }
"""


def apply_css():
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def style(widget, *classes):
    ctx = widget.get_style_context()
    for c in classes:
        ctx.add_class(c)
    return widget


# ---------- widgets ----------
def combo(items, name):
    c = Gtk.ComboBoxText()
    for i in items:
        c.append_text(i)
    c.set_active(0)
    c.get_accessible().set_name(name)
    return c


def labelled(text, widget):
    box = Gtk.Box(spacing=6)
    lab = Gtk.Label(label=text, use_underline=True, xalign=0)
    lab.set_mnemonic_widget(widget)
    box.pack_start(lab, False, False, 0)
    box.pack_start(widget, True, True, 0)
    return box


def clear(box):
    for child in box.get_children():
        child.destroy()


def nice_date(iso):
    try:
        return time.strftime("%B %d, %Y", time.strptime(iso, "%Y-%m-%d")).replace(" 0", " ")
    except ValueError:
        return iso


class Game(Gtk.Box):
    """Shared parts of the games: messages, timers and the end of a game."""
    key = title = ""
    LEVELS = []

    def __init__(self, say, finish):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.say, self.finish_cb = say, finish
        self.timers = []
        self.level, self.diff = 1, "Easy"

    def later(self, ms, fn, *args):
        def run():
            if tid in self.timers:
                self.timers.remove(tid)
            fn(*args)
            return False
        tid = GLib.timeout_add(ms, run)
        self.timers.append(tid)
        return tid

    def stop(self):
        for t in self.timers:
            GLib.source_remove(t)
        self.timers = []

    def start(self, level, diff):
        self.stop()
        self.level, self.diff = level, diff
        self.over = False
        self.new_game()

    def finish(self, won, score, msg):
        self.over = True
        self.finish_cb(self, won, score, msg)


# ---------- Purple Desserts Pairs ----------
class Pairs(Game):
    key, title = "pairs", "Purple Desserts Pairs"
    NAMES = ["Cupcake", "Cookie", "Donut", "Brownie", "Muffin", "Pie",
             "Lollipop", "Ice cream", "Pudding", "Waffle", "Macaron", "Cherry tart"]
    LEVELS = [8, 12, 16, 20, 24]  # cards
    DIFF = {"Easy": (2500, None), "Medium": (1500, 3), "Hard": (800, 2)}  # peek ms, moves per pair

    @classmethod
    def level_name(cls, n):
        return f"Level {n}: {cls.LEVELS[n - 1]} cards"

    @classmethod
    def describe(cls, diff):
        peek, per = cls.DIFF[diff]
        limit = "no move limit" if per is None else f"{per} moves for each pair"
        return f"{diff}: {limit}. Cards that do not match stay up for {peek / 1000:g} seconds."

    def intro(self):
        n = self.LEVELS[self.level - 1]
        lim = f" You have {self.limit} moves." if self.limit else ""
        return (f"Find the matching pairs. There are {n} cards in {n // 4} rows of 4.{lim} "
                "Press Enter on a card to flip it. Tab or arrow keys move between cards.")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.grid = Gtk.Grid(row_spacing=6, column_spacing=6, column_homogeneous=True, row_homogeneous=True)
        self.pack_start(self.grid, True, True, 0)
        self.buttons = []

    def new_game(self):
        n = self.LEVELS[self.level - 1]
        self.pairs = n // 2
        self.peek, per = self.DIFF[self.diff]
        self.limit = self.pairs * per if per else 0
        self.cards = random.sample(self.NAMES, self.pairs) * 2
        random.shuffle(self.cards)
        self.shown, self.matched, self.first, self.lock, self.moves = set(), set(), None, False, 0
        clear(self.grid)
        self.buttons = []
        for i in range(n):
            b = style(Gtk.Button(), "card")
            b.connect("clicked", self.on_click, i)
            self.grid.attach(b, i % 4, i // 4, 1, 1)
            self.buttons.append(b)
        self.grid.show_all()
        self.refresh()

    def first_widget(self):
        return self.buttons[0]

    def refresh(self):
        for i, b in enumerate(self.buttons):
            up = i in self.shown or i in self.matched
            b.set_label(self.cards[i] if up else "?")
            ctx = b.get_style_context()
            for c in ("card-down", "card-up", "card-matched"):
                ctx.remove_class(c)
            ctx.add_class("card-matched" if i in self.matched else "card-up" if up else "card-down")
            state = "matched, " + self.cards[i] if i in self.matched else (self.cards[i] if up else "face down")
            b.get_accessible().set_name(f"Card {i + 1}, row {i // 4 + 1}, column {i % 4 + 1}, {state}")

    def moves_left(self):
        return f" {self.limit - self.moves} moves left." if self.limit else ""

    def on_click(self, _b, i):
        if self.over:
            self.say("This game is over. Press Alt+N for a new game."); return
        if self.lock or i in self.matched or i in self.shown:
            return
        self.shown.add(i)
        play("flip")
        if self.first is None:
            self.first = i
            self.say(f"Card {i + 1} is {self.cards[i]}. Pick another card.")
        else:
            j, self.first = self.first, None
            self.moves += 1
            if self.cards[i] == self.cards[j]:
                self.matched |= {i, j}; self.shown -= {i, j}
                if len(self.matched) == len(self.cards):
                    play("win")
                    extra = self.moves - self.pairs
                    score = (max(self.pairs * 30, self.pairs * 100 - extra * 10) + self.level * 50) * MULTIPLIER[self.diff]
                    self.refresh()
                    self.finish(True, score, f"You found all pairs in {self.moves} moves!")
                    return
                play("match")
                left = self.pairs - len(self.matched) // 2
                if self.limit and self.moves >= self.limit:
                    return self.out_of_moves()
                self.say(f"Match! {self.cards[i]}. {left} pairs left.{self.moves_left()}")
            else:
                play("wrong")
                self.lock = True
                if self.limit and self.moves >= self.limit:
                    self.refresh()
                    return self.out_of_moves()
                self.say(f"Card {i + 1} is {self.cards[i]}. No match with card {j + 1}, {self.cards[j]}.{self.moves_left()}")
                self.later(self.peek, self.hide, i, j)
        self.refresh()

    def out_of_moves(self):
        self.later(600, play, "lose")
        self.refresh()
        self.finish(False, 0, f"Out of moves. You found {len(self.matched) // 2} of {self.pairs} pairs.")

    def hide(self, i, j):
        self.shown -= {i, j}; self.lock = False; self.refresh()


# ---------- Purple Desserts Shop ----------
class Shop(Game):
    key, title = "shop", "Purple Desserts Shop"
    COLORS = ["Red", "Blue", "Green", "Yellow", "Purple", "Orange", "Pink", "White"]
    LEVELS = [(3, 4), (3, 5), (4, 6), (4, 7), (5, 8)]  # slots, colors
    DIFF = {"Easy": (12, False), "Medium": (10, False), "Hard": (8, True)}  # guesses, colors may repeat

    @classmethod
    def level_name(cls, n):
        s, c = cls.LEVELS[n - 1]
        return f"Level {n}: {s} slots, {c} colors"

    @classmethod
    def describe(cls, diff):
        g, rep = cls.DIFF[diff]
        return f"{diff}: {g} guesses. " + ("Colors can repeat." if rep else "Colors never repeat.")

    def intro(self):
        rep = "Colors can repeat." if self.repeats else "Colors never repeat."
        return (f"Crack the secret pattern of {self.size} colors, from {len(self.colors)} colors. {rep} "
                f"Choose a color for each slot, then press Check. You get {self.max_guesses} guesses. "
                "You are told how many are in the right place and how many are the right color in the wrong place.")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.slot_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pack_start(self.slot_box, False, False, 0)
        self.check = Gtk.Button(label="_Check my guess", use_underline=True)
        self.check.connect("clicked", self.on_check)
        self.pack_start(self.check, False, False, 0)
        self.log = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD)
        self.log.get_accessible().set_name("Guess history")
        sc = Gtk.ScrolledWindow(min_content_height=160); sc.add(self.log)
        self.pack_start(sc, True, True, 0)
        self.slots = []

    def first_widget(self):
        return self.slots[0]

    def new_game(self):
        self.size, ncolors = self.LEVELS[self.level - 1]
        self.max_guesses, self.repeats = self.DIFF[self.diff]
        self.colors = self.COLORS[:ncolors]
        if self.repeats:
            self.secret = [random.choice(self.colors) for _ in range(self.size)]
        else:
            self.secret = random.sample(self.colors, self.size)
        self.guesses = []
        self.log.get_buffer().set_text("")
        clear(self.slot_box)
        self.slots = [combo(self.colors, f"Slot {i + 1} color") for i in range(self.size)]
        for i, c in enumerate(self.slots):
            self.slot_box.pack_start(labelled(f"Slot _{i + 1}", c), False, False, 0)
        self.slot_box.show_all()

    def on_check(self, _b):
        if self.over:
            self.say("This game is over. Press Alt+N for a new game."); return
        guess = [c.get_active_text() for c in self.slots]
        exact = sum(a == b for a, b in zip(guess, self.secret))
        color = sum((Counter(guess) & Counter(self.secret)).values()) - exact
        self.guesses.append(f"Guess {len(self.guesses) + 1}: {', '.join(guess)}. "
                            f"{exact} in the right place, {color} right color in the wrong place.")
        self.log.get_buffer().set_text("\n".join(self.guesses))
        left = self.max_guesses - len(self.guesses)
        if exact == self.size:
            play("register")
            self.later(1300, play, "win")
            score = ((left + 1) * 40 + self.level * 100) * MULTIPLIER[self.diff]
            self.finish(True, score, f"You cracked it in {len(self.guesses)} guesses!")
        elif left <= 0:
            play("lose")
            self.finish(False, 0, "Out of guesses. The pattern was " + ", ".join(self.secret) + ".")
        else:
            play("coin")
            self.say(self.guesses[-1] + f" {left} guesses left.")


# ---------- Comfy Cakes ----------
class Cakes(Game):
    key, title = "cakes", "Comfy Cakes"
    OPTS = {"flavor": ["Vanilla", "Chocolate", "Strawberry", "Lemon", "Red velvet", "Carrot"],
            "shape": ["Round", "Square", "Heart", "Star"],
            "icing": ["White", "Pink", "Brown", "Yellow", "Blue"],
            "topping": ["Cherry", "Sprinkles", "Candle", "Nuts", "Strawberries"],
            "layers": ["One layer", "Two layers", "Three layers"]}
    LABELS = {"flavor": "_Flavor", "shape": "_Shape", "icing": "_Icing", "topping": "_Topping", "layers": "La_yers"}
    LEVELS = [(3, 2), (4, 3), (5, 4), (5, 5), (6, 5)]  # orders, parts of the cake to choose
    DIFF = {"Easy": (0, 0.6, True), "Medium": (90, 0.7, True), "Hard": (45, 0.8, False)}  # seconds, to pass, hints

    @classmethod
    def level_name(cls, n):
        o, p = cls.LEVELS[n - 1]
        return f"Level {n}: {o} orders, {p} choices each"

    @classmethod
    def describe(cls, diff):
        sec, need, hints = cls.DIFF[diff]
        t = "No time limit" if not sec else f"{sec} seconds for each order"
        h = "You are told what was wrong." if hints else "You are not told what was wrong."
        return f"{diff}: {t}. {round(need * 100)} percent of cakes must be perfect. {h}"

    def intro(self):
        t = f" You have {self.seconds} seconds for each order. Press Alt+O to hear the order and the time left." \
            if self.seconds else " Press Alt+O to hear the order again."
        return (f"Customers order cakes. Pick what matches the order, then press Bake. "
                f"{self.orders} orders. Make {self.need} perfect cakes to pass.{t}")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.order_lab = style(Gtk.Label(xalign=0, wrap=True), "info")
        self.order_lab.get_accessible().set_name("Current order")
        self.pack_start(self.order_lab, False, False, 0)
        self.time_lab = style(Gtk.Label(xalign=0), "info")
        self.pack_start(self.time_lab, False, False, 0)
        self.field_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pack_start(self.field_box, False, False, 0)
        self.bake = Gtk.Button(label="_Bake the cake", use_underline=True)
        self.bake.connect("clicked", self.on_bake)
        self.pack_start(self.bake, False, False, 0)
        self.repeat = Gtk.Button(label="Repeat the _order", use_underline=True)
        self.repeat.connect("clicked", lambda *_: self.say(self.order_text + self.time_text()))
        self.pack_start(self.repeat, False, False, 0)
        self.combos = {}
        self.tick_id = 0

    def first_widget(self):
        return self.combos["flavor"]

    def stop(self):
        super().stop()
        if self.tick_id:
            GLib.source_remove(self.tick_id)
            self.tick_id = 0

    def new_game(self):
        self.orders, parts = self.LEVELS[self.level - 1]
        self.seconds, need, self.hints = self.DIFF[self.diff]
        self.need = math.ceil(self.orders * need - 1e-9)
        self.parts = list(self.OPTS)[:parts]
        small = self.level <= 2  # fewer choices on the first levels
        self.opts = {k: (v[:4] if small else v) for k, v in self.OPTS.items() if k in self.parts}
        clear(self.field_box)
        self.combos = {}
        for k, items in self.opts.items():
            self.combos[k] = combo(items, k.capitalize())
            self.field_box.pack_start(labelled(self.LABELS[k], self.combos[k]), False, False, 0)
        self.field_box.show_all()
        self.n, self.score, self.bonus = 0, 0, 0
        self.time_lab.set_visible(bool(self.seconds))
        self.next_order(announce=False)

    def time_text(self):
        return f" {self.left} seconds left." if self.seconds and not self.over else ""

    def next_order(self, announce=True, prefix=""):
        self.n += 1
        self.order = {k: random.choice(v) for k, v in self.opts.items()}
        o = self.order
        text = f"Order {self.n} of {self.orders}: a {o['flavor']} cake, {o['shape']} shape"
        if "icing" in o:
            text += f", {o['icing']} icing"
        if "topping" in o:
            text += f", topped with {o['topping']}"
        if "layers" in o:
            text += f", {o['layers'].lower()}"
        self.order_text = text + "."
        self.order_lab.set_text(self.order_text)
        for c in self.combos.values():
            c.set_active(0)
        if self.seconds:
            self.left = self.seconds
            self.show_time()
            if self.tick_id:
                GLib.source_remove(self.tick_id)
            self.tick_id = GLib.timeout_add_seconds(1, self.on_tick)
        if announce:
            self.say(prefix + self.order_text)

    def show_time(self):
        self.time_lab.set_text(f"Time left: {self.left} seconds")

    def on_tick(self):
        if self.over:
            self.tick_id = 0
            return False
        self.left -= 1
        self.show_time()
        if self.left in (30, 10) and self.seconds > self.left:
            self.say(f"{self.left} seconds left.")
        if 0 < self.left <= 5:
            play("tick")
        if self.left <= 0:
            self.tick_id = 0
            play("timeout")
            self.after_order("Time is up. The customer left without a cake. ")
            return False
        return True

    def on_bake(self, _b):
        if self.over:
            self.say("This game is over. Press Alt+N for a new game."); return
        wrong = [k for k in self.order if self.combos[k].get_active_text() != self.order[k]]
        play("bake")
        if wrong:
            self.later(1100, play, "wrong")
            msg = ("Not quite. Wrong: " + ", ".join(wrong) + ". ") if self.hints else "Not quite. "
        else:
            self.score += 1
            self.bonus += self.left if self.seconds else 0
            self.later(1100, play, "perfect")
            msg = "Perfect cake! "
        self.after_order(msg)

    def after_order(self, msg):
        if self.n >= self.orders:
            if self.tick_id:
                GLib.source_remove(self.tick_id)
                self.tick_id = 0
            won = self.score >= self.need
            self.later(2400, play, "win" if won else "lose")
            points = ((self.score * 100 + self.bonus * 2 + self.level * 50) * MULTIPLIER[self.diff]) if won else 0
            self.finish(won, points, msg + f"All orders done. You made {self.score} perfect cakes out of {self.orders}."
                        + ("" if won else f" You needed {self.need} to pass."))
        else:
            self.next_order(prefix=msg)


# ---------- content for the new games (data/content.json) ----------
def load_content():
    here = os.path.dirname(os.path.realpath(__file__))
    for d in (os.path.join(here, "data"), os.path.join(here, "..", "share", "purple-desserts", "data")):
        path = os.path.join(d, "content.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    raise SystemExit("Purple Desserts: data/content.json is missing.")


CONTENT = load_content()
# every word the games know, so Word Scramble also accepts another real word made from the same letters
ALL_WORDS = {w for ws in CONTENT["words"].values() for w, _clue in ws} | \
    {w for level in CONTENT["anagrams"] for given, _clue, answers in level for w in [given] + answers}


def spell(word):
    """Letters said one by one, so a screen reader reads them clearly: C, A, T."""
    return ", ".join(word)


class RoundGame(Game):
    """A game played as a set of rounds (questions, words or customers). Get enough right to pass."""
    PASS = {"Easy": 0.6, "Medium": 0.65, "Hard": 0.8}
    SECONDS = {"Easy": 0, "Medium": 0, "Hard": 0}
    UNIT = "rounds"

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.prompt_lab = style(Gtk.Label(xalign=0, wrap=True, selectable=True), "info")
        self.pack_start(self.prompt_lab, False, False, 0)
        self.time_lab = style(Gtk.Label(xalign=0), "info")
        self.pack_start(self.time_lab, False, False, 0)
        self.clock_id = 0
        self.round_text = ""
        self.left = 0

    def stop(self):
        super().stop()
        self.stop_clock()

    def stop_clock(self):
        if self.clock_id:
            GLib.source_remove(self.clock_id)
            self.clock_id = 0

    def rounds(self):
        return self.LEVELS[self.level - 1][0]

    def pass_text(self, diff):
        return f"{round(self.PASS[diff] * 100)} percent right to pass."

    def time_rule(self, diff):
        s = self.SECONDS[diff]
        return f"{s} seconds for each one." if s else "No time limit."

    def new_game(self):
        self.total = self.rounds()
        self.need = math.ceil(self.total * self.PASS[self.diff] - 1e-9)
        self.seconds = self.SECONDS[self.diff]
        self.n, self.right, self.bonus = 0, 0, 0
        self.time_lab.set_visible(bool(self.seconds))
        self.setup()
        self.next_round(announce=False)

    def intro(self):
        t = f" You have {self.seconds} seconds for each one." if self.seconds else ""
        return f"{self.rules()} Get {self.need} of {self.total} right to pass.{t} {self.round_text}"

    def time_text(self):
        return f" {self.left} seconds left." if self.seconds and not self.over else ""

    def repeat(self, *_):
        self.say(self.round_text + self.time_text())

    def next_round(self, announce=True, prefix=""):
        self.n += 1
        self.new_round()
        self.prompt_lab.set_text(self.round_text)
        if self.seconds:
            self.left = self.seconds
            self.time_lab.set_text(f"Time left: {self.left} seconds")
            self.stop_clock()
            self.clock_id = GLib.timeout_add_seconds(1, self.on_tick)
        if announce:
            self.say(prefix + self.round_text)

    def on_tick(self):
        if self.over:
            self.clock_id = 0
            return False
        self.left -= 1
        self.time_lab.set_text(f"Time left: {self.left} seconds")
        if self.left in (30, 10) and self.seconds > self.left:
            self.say(f"{self.left} seconds left.")
        if 0 < self.left <= 5:
            play("tick")
        if self.left <= 0:
            self.clock_id = 0
            play("buzz")
            self.round_done(False, "Time is up. " + self.reveal())
            return False
        return True

    def round_done(self, correct, msg, points=0):
        self.stop_clock()
        if correct:
            self.right += 1
            self.bonus += points + (self.left * 2 if self.seconds else 0)
        if self.n >= self.total:
            won = self.right >= self.need
            self.later(1500, play, "win" if won else "lose")
            score = (self.bonus + self.level * 50) * MULTIPLIER[self.diff] if won else 0
            self.finish(won, score, msg + f"All done. You got {self.right} of {self.total} {self.UNIT}."
                        + ("" if won else f" You needed {self.need} to pass."))
        else:
            self.next_round(prefix=msg)

    def check_over(self):
        if self.over:
            self.say("This game is over. Press Alt+N for a new game.")
        return self.over


# ---------- Purple Trivia Party ----------
class Trivia(RoundGame):
    key, title = "trivia", "Purple Trivia Party"
    LEVELS = [(5, "easy"), (7, "easy"), (7, "medium"), (9, "medium"), (10, "hard")]
    SECONDS = {"Easy": 0, "Medium": 30, "Hard": 15}
    CHOICES = {"Easy": 3, "Medium": 4, "Hard": 4}
    UNIT = "questions right"

    @classmethod
    def level_name(cls, n):
        q, tier = cls.LEVELS[n - 1]
        return f"Level {n}: {q} {tier} questions"

    @classmethod
    def describe(cls, diff):
        return f"{diff}: {cls.CHOICES[diff]} answers to choose from. {cls.time_rule(cls, diff)} {cls.pass_text(cls, diff)}"

    def rules(self):
        return (f"Answer {self.total} questions. Press Alt and the answer's number, "
                "or Tab to an answer and press Enter. Alt+R repeats the question.")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.answer_btns = []
        for i in range(4):
            b = Gtk.Button(use_underline=True)
            b.connect("clicked", self.on_answer, i)
            self.pack_start(b, False, False, 0)
            self.answer_btns.append(b)
        rep = Gtk.Button(label="_Repeat the question", use_underline=True)
        rep.connect("clicked", self.repeat)
        self.pack_start(rep, False, False, 0)

    def first_widget(self):
        return self.answer_btns[0]

    def setup(self):
        tier = self.LEVELS[self.level - 1][1]
        self.pool = random.sample(CONTENT["trivia"][tier], self.total)
        k = self.CHOICES[self.diff]
        for i, b in enumerate(self.answer_btns):
            b.set_visible(i < k)
            b.set_no_show_all(i >= k)

    def new_round(self):
        q, ans, *wrongs = self.pool[self.n - 1]
        self.answer = ans
        self.opts = [ans] + random.sample(wrongs, self.CHOICES[self.diff] - 1)
        random.shuffle(self.opts)
        for i, o in enumerate(self.opts):
            self.answer_btns[i].set_label(f"_{i + 1}  {o}")
        choices = " ".join(f"{i + 1}, {o}." for i, o in enumerate(self.opts))
        self.round_text = f"Question {self.n} of {self.total}: {q} Answers: {choices}"

    def reveal(self):
        return f"The answer was {self.answer}. "

    def on_answer(self, _b, i):
        if self.check_over() or i >= len(self.opts):
            return
        if self.opts[i] == self.answer:
            play("ding")
            self.round_done(True, f"Right! {self.answer}. ", 100)
        else:
            play("buzz")
            self.round_done(False, f"Not quite. The answer was {self.answer}. ")


# ---------- word puzzles: Purple Word Scramble and Purple Anagrams ----------
class WordPuzzle(RoundGame):
    SECONDS = {"Easy": 0, "Medium": 90, "Hard": 45}
    HINTS = {"Easy": 3, "Medium": 2, "Hard": 1}
    CLUE = {"Easy": True, "Medium": True, "Hard": False}
    UNIT = "words"

    @classmethod
    def describe(cls, diff):
        c = "You get a clue." if cls.CLUE[diff] else "No clue unless you use a hint."
        return (f"{diff}: {c} {cls.HINTS[diff]} hints for each word. {cls.time_rule(cls, diff)} "
                f"{cls.pass_text(cls, diff)}")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.letters_lab = style(Gtk.Label(xalign=0, selectable=True), "heading")
        self.pack_start(self.letters_lab, False, False, 0)
        self.entry = Gtk.Entry(max_length=12)
        self.entry.connect("activate", self.on_check)
        self.pack_start(labelled("Your _answer", self.entry), False, False, 0)
        for label, fn in (("_Check my answer", self.on_check), ("_Hint", self.on_hint),
                          ("Spell the _letters", self.on_spell), ("_Repeat", self.repeat),
                          ("S_kip this one", self.on_skip)):
            b = Gtk.Button(label=label, use_underline=True)
            b.connect("clicked", fn)
            self.pack_start(b, False, False, 0)

    def first_widget(self):
        return self.entry

    def round_intro(self):
        """Subclasses set self.answer (the main answer), self.accept, self.clue, self.shown and self.what."""
        raise NotImplementedError

    def new_round(self):
        self.round_intro()
        self.hints_used = 0
        self.clue_given = self.CLUE[self.diff]
        self.entry.set_text("")
        self.letters_lab.set_text("  ".join(self.shown))
        self.letters_lab.get_accessible().set_name("Letters: " + spell(self.shown))
        self.round_text = self.round_words()

    def round_words(self):
        clue = f" Clue: {self.clue}." if self.clue_given else ""
        return f"{self.what} {spell(self.shown)}.{clue}"

    def reveal(self):
        return f"The word was {self.answer}. "

    def on_spell(self, *_):
        self.say("Letters: " + spell(self.shown) + "." + self.time_text())

    def on_hint(self, *_):
        if self.check_over():
            return
        if self.hints_used >= self.HINTS[self.diff]:
            play("wrong")
            self.say("No hints left for this word.")
            return
        self.hints_used += 1
        play("hint")
        if not self.clue_given:
            self.clue_given = True
            self.round_text = self.round_words()
            self.prompt_lab.set_text(self.round_text)
            self.say(f"Hint: {self.clue}.")
            return
        k = self.hints_used - (0 if self.CLUE[self.diff] else 1)
        self.say(f"Hint: the word starts with {spell(self.answer[:k])}.")

    def on_skip(self, *_):
        if self.check_over():
            return
        play("wrong")
        self.round_done(False, "Skipped. " + self.reveal())

    def on_check(self, *_):
        if self.check_over():
            return
        guess = "".join(ch for ch in self.entry.get_text().upper() if ch.isalpha())
        if not guess:
            self.say("Type your answer first.")
            return
        if guess in self.accept:
            play("ding")
            points = max(20, 60 + 10 * len(guess) - 25 * self.hints_used)
            self.round_done(True, f"Yes! {guess} is right. ", points)
        else:
            play("wrong")
            self.entry.set_text("")
            why = "" if sorted(guess) == sorted(self.shown) else " Use each letter once."
            self.say(f"{spell(guess)} is not it.{why} Try again." + self.time_text())


class Scramble(WordPuzzle):
    key, title = "scramble", "Purple Word Scramble"
    LEVELS = [(4, (4,)), (5, (5,)), (5, (6,)), (6, (7,)), (6, (8, 9))]

    @classmethod
    def level_name(cls, n):
        w, lens = cls.LEVELS[n - 1]
        return f"Level {n}: {w} words of {' and '.join(map(str, lens))} letters"

    def rules(self):
        return ("Put the mixed-up letters in the right order to make a word. Type it and press Enter. "
                "Alt+H for a hint, Alt+L to hear the letters, Alt+K to skip.")

    def setup(self):
        words = [w for n in self.LEVELS[self.level - 1][1] for w in CONTENT["words"][str(n)]]
        self.pool = random.sample(words, self.total)

    def round_intro(self):
        self.answer, self.clue = self.pool[self.n - 1]
        self.accept = {self.answer} | {w for w in ALL_WORDS if sorted(w) == sorted(self.answer)}
        letters = list(self.answer)
        while "".join(letters) in self.accept:
            random.shuffle(letters)
        self.shown = "".join(letters)
        self.what = f"Word {self.n} of {self.total}. The letters are"
        play("tiles")


class Anagrams(WordPuzzle):
    key, title = "anagrams", "Purple Anagrams"
    LEVELS = [(4, 3), (5, 4), (5, 5), (5, 6), (5, 7)]

    @classmethod
    def level_name(cls, n):
        w, size = cls.LEVELS[n - 1]
        return f"Level {n}: {w} words of {size} letters" + (" or more" if n == MAX_LEVEL else "")

    def rules(self):
        return ("Use all the letters of a word to make a different word. Type it and press Enter. "
                "Alt+H for a hint, Alt+L to hear the letters, Alt+K to skip.")

    def setup(self):
        self.pool = random.sample(CONTENT["anagrams"][self.level - 1], self.total)

    def round_intro(self):
        given, self.clue, answers = self.pool[self.n - 1]
        self.answer, self.accept = answers[0], set(answers)
        self.shown = given
        self.what = f"Word {self.n} of {self.total}: make a new word from {given}. The letters are"


# ---------- Purple Hangman ----------
class Hangman(RoundGame):
    key, title = "hangman", "Purple Hangman"
    LEVELS = [(3, (4,)), (3, (5,)), (4, (6,)), (4, (7,)), (5, (8, 9))]
    MISSES = {"Easy": 8, "Medium": 6, "Hard": 5}
    CLUE = {"Easy": True, "Medium": True, "Hard": False}
    UNIT = "words"

    @classmethod
    def level_name(cls, n):
        w, lens = cls.LEVELS[n - 1]
        return f"Level {n}: {w} words of {' and '.join(map(str, lens))} letters"

    @classmethod
    def describe(cls, diff):
        c = "You get a clue." if cls.CLUE[diff] else "No clue."
        return f"{diff}: {cls.MISSES[diff]} wrong guesses allowed for each word. {c} {cls.pass_text(cls, diff)}"

    def rules(self):
        return ("Guess the hidden word one letter at a time. Type a letter and press Enter. "
                "You can also type the whole word. Alt+R tells you the word so far.")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.pattern_lab = style(Gtk.Label(xalign=0, selectable=True), "heading")
        self.pack_start(self.pattern_lab, False, False, 0)
        self.guessed_lab = Gtk.Label(xalign=0, wrap=True)
        self.pack_start(self.guessed_lab, False, False, 0)
        self.entry = Gtk.Entry(max_length=12)
        self.entry.connect("activate", self.on_guess)
        self.pack_start(labelled("_Guess a letter or the whole word", self.entry), False, False, 0)
        for label, fn in (("_Check my guess", self.on_guess), ("_Repeat the word so far", self.repeat),
                          ("S_kip this word", self.on_skip)):
            b = Gtk.Button(label=label, use_underline=True)
            b.connect("clicked", fn)
            self.pack_start(b, False, False, 0)

    def first_widget(self):
        return self.entry

    def setup(self):
        words = [w for n in self.LEVELS[self.level - 1][1] for w in CONTENT["words"][str(n)]]
        self.pool = random.sample(words, self.total)

    def spoken_pattern(self):
        return ", ".join(ch if ch in self.found else "blank" for ch in self.word)

    def state_text(self):
        left = self.MISSES[self.diff] - self.misses
        tried = ", ".join(sorted(self.tried)) if self.tried else "none yet"
        return f"The word: {self.spoken_pattern()}. {left} wrong guesses left. Letters tried: {tried}."

    def show_state(self):
        self.pattern_lab.set_text(" ".join(ch if ch in self.found else "_" for ch in self.word))
        self.pattern_lab.get_accessible().set_name("Word: " + self.spoken_pattern())
        self.guessed_lab.set_text(f"Wrong guesses left: {self.MISSES[self.diff] - self.misses}. "
                                  f"Letters tried: {', '.join(sorted(self.tried)) or 'none yet'}.")
        clue = f" Clue: {self.clue}." if self.CLUE[self.diff] else ""
        self.round_text = f"Word {self.n} of {self.total}, {len(self.word)} letters.{clue} {self.state_text()}"
        self.prompt_lab.set_text(self.round_text)

    def new_round(self):
        self.word, self.clue = self.pool[self.n - 1]
        self.found, self.tried, self.misses = set(), set(), 0
        self.entry.set_text("")
        self.show_state()

    def reveal(self):
        return f"The word was {self.word}. "

    def on_skip(self, *_):
        if self.check_over():
            return
        play("wrong")
        self.round_done(False, "Skipped. " + self.reveal())

    def solved(self):
        play("ding")
        left = self.MISSES[self.diff] - self.misses
        self.round_done(True, f"You solved it! The word is {self.word}. ", 50 + 15 * left + 10 * len(self.word))

    def miss(self, msg):
        self.misses += 1
        play("wrong")
        if self.misses >= self.MISSES[self.diff]:
            self.later(500, play, "buzz")
            self.round_done(False, msg + "No wrong guesses left. " + self.reveal())
        else:
            self.show_state()
            self.say(msg + self.state_text())

    def on_guess(self, *_):
        if self.check_over():
            return
        guess = "".join(ch for ch in self.entry.get_text().upper() if ch.isalpha())
        self.entry.set_text("")
        if not guess:
            self.say("Type a letter first. " + self.state_text())
            return
        if len(guess) > 1:
            if guess == self.word:
                self.found |= set(self.word)
                return self.solved()
            return self.miss(f"{guess} is not the word. ")
        if guess in self.tried:
            self.say(f"You already tried {guess}. " + self.state_text())
            return
        self.tried.add(guess)
        if guess in self.word:
            self.found.add(guess)
            if set(self.word) <= self.found:
                return self.solved()
            play("tile")
            k = self.word.count(guess)
            self.show_state()
            self.say(f"Yes, {guess} is in the word" + (f" {k} times. " if k > 1 else ". ") + self.state_text())
        else:
            self.miss(f"No {guess}. ")


# ---------- Purple Dress Up Boutique ----------
class DressUp(RoundGame):
    key, title = "dressup", "Purple Dress Up Boutique"
    LEVELS = [(3, 2), (3, 3), (4, 4), (4, 5), (5, 6)]  # customers, things to choose
    SECONDS = {"Easy": 0, "Medium": 0, "Hard": 60}
    UNIT = "happy customers"

    @classmethod
    def level_name(cls, n):
        c, p = cls.LEVELS[n - 1]
        return f"Level {n}: {c} customers, {p} things to choose" + (", with favorite colors" if p > 5 else "")

    @classmethod
    def describe(cls, diff):
        h = {"Easy": "Every piece says where it fits best.",
             "Medium": "No labels, but you are told which pieces did not fit.",
             "Hard": "No labels, and you are only told how many pieces fit."}[diff]
        return f"{diff}: {h} {cls.time_rule(cls, diff)} {cls.pass_text(cls, diff)}"

    def rules(self):
        return ("Customers come to your boutique. Dress each one for her event: choose each piece, "
                "then press Alt+W to show the outfit. Alt+L looks in the mirror, Alt+R repeats the customer.")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.field_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pack_start(self.field_box, False, False, 0)
        for label, fn in (("Sho_w the outfit", self.on_show), ("_Look in the mirror", self.on_mirror),
                          ("_Repeat the customer", self.repeat)):
            b = Gtk.Button(label=label, use_underline=True)
            b.connect("clicked", fn)
            self.pack_start(b, False, False, 0)
        self.combos = {}
        self.loading = False

    def first_widget(self):
        return next(iter(self.combos.values()))

    @staticmethod
    def place(theme):
        return CONTENT["dressup"]["themes"][theme][2:]  # "a royal ball" -> "royal ball"

    def setup(self):
        d = CONTENT["dressup"]
        nparts = self.LEVELS[self.level - 1][1]
        self.parts = d["parts"][:min(nparts, len(d["parts"]))]
        self.use_color = nparts > len(d["parts"])
        clear(self.field_box)
        self.combos = {}
        for key, label, items in self.parts:
            names = [n + (f" (good for {' and '.join(self.place(t) for t in th)})" if self.diff == "Easy" else "")
                     for n, th in items]
            self.add_combo(key, label, ["No " + key + " chosen yet"] + names)
        if self.use_color:
            self.add_combo("color", "_Color", ["No color chosen yet"] + d["colors"])
        self.field_box.show_all()
        self.names = random.sample(d["names"], self.total)

    def add_combo(self, key, label, items):
        c = combo(items, label.replace("_", ""))
        c.connect("changed", self.on_change)
        self.combos[key] = c
        self.field_box.pack_start(labelled(label, c), False, False, 0)

    def on_change(self, _c):
        if not self.loading:
            play("rustle")

    def new_round(self):
        d = CONTENT["dressup"]
        self.who = self.names[self.n - 1]
        self.theme = random.choice(list(d["themes"]))
        self.color = random.choice(d["colors"])
        self.loading = True
        for c in self.combos.values():
            c.set_active(0)
        self.loading = False
        fav = f" Her favorite color is {self.color.lower()}." if self.use_color else ""
        self.round_text = f"Customer {self.n} of {self.total}: {self.who} is going to {d['themes'][self.theme]}.{fav}"

    def reveal(self):
        return f"{self.who} left the boutique. "

    def chosen(self):
        out = {}
        for key, _label, items in self.parts:
            i = self.combos[key].get_active()
            out[key] = items[i - 1] if i > 0 else None
        if self.use_color:
            i = self.combos["color"].get_active()
            out["color"] = CONTENT["dressup"]["colors"][i - 1] if i > 0 else None
        return out

    def on_mirror(self, *_):
        ch = self.chosen()
        bits = [(v if k == "color" else v[0]) for k, v in ch.items() if v]
        missing = [k for k, v in ch.items() if not v]
        text = ("In the mirror: " + ", ".join(bits) + "." if bits else "Nothing chosen yet.")
        if missing:
            text += " Still to choose: " + ", ".join(missing) + "."
        self.say(text + self.time_text())

    def on_show(self, *_):
        if self.check_over():
            return
        ch = self.chosen()
        missing = [k for k, v in ch.items() if not v]
        if missing:
            play("wrong")
            self.say("Please choose " + ", ".join(missing) + " first.")
            return
        wrong = [k for k, v in ch.items() if (v != self.color if k == "color" else self.theme not in v[1])]
        play("camera")
        if not wrong:
            self.later(500, play, "sparkle")
            self.round_done(True, f"Gorgeous! {self.who} loves her outfit for {CONTENT['dressup']['themes'][self.theme]}. ",
                            40 * len(ch))
            return
        self.later(600, play, "wrong")
        if self.diff == "Hard":
            msg = f"{self.who} says {len(ch) - len(wrong)} of {len(ch)} pieces fit. "
        else:
            msg = f"{self.who} says these do not fit {CONTENT['dressup']['themes'][self.theme]}: {', '.join(wrong)}. "
            if self.use_color and "color" in wrong:
                msg += f"Her favorite color is {self.color.lower()}. "
        self.round_done(False, msg)


GAMES = (Pairs, Shop, Cakes, DressUp, Trivia, Scramble, Hangman, Anagrams)


# ---------- hub ----------
class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Purple Desserts", default_width=720, default_height=720)
        self.app = app
        apply_css()
        self.store = Store()
        self.user = None
        self.game = None
        self.speak_id = 0
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        self.add(root)

        self.bar = Gtk.Box(spacing=6)
        self.back = Gtk.Button(label="_Menu", use_underline=True)
        self.back.connect("clicked", lambda *_: self.show_menu())
        self.newb = Gtk.Button(label="_New game", use_underline=True)
        self.newb.connect("clicked", lambda *_: self.play_game(self.game, self.game.level))
        self.nextb = Gtk.Button(label="Ne_xt level", use_underline=True)
        self.nextb.connect("clicked", lambda *_: self.play_game(self.game, self.game.level + 1))
        for b in (self.back, self.newb, self.nextb):
            self.bar.pack_start(b, False, False, 0)
        root.pack_start(self.bar, False, False, 0)
        self.info = style(Gtk.Label(xalign=0), "info")
        root.pack_start(self.info, False, False, 0)

        self.stack = Gtk.Stack()
        # pages can be taller than the window (Dress Up level 5), so they scroll
        self.scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.scroller.add(self.stack)
        root.pack_start(self.scroller, True, True, 0)
        self.status = style(Gtk.Label(xalign=0, wrap=True, selectable=False), "status")
        self.status.get_accessible().set_name("Status")
        root.pack_start(self.status, False, False, 0)

        self.games = {}
        for cls in GAMES:
            g = cls(self.say, self.on_finish)
            self.games[cls.key] = g
            self.stack.add_named(g, cls.key)
            g.set_focus_vadjustment(self.scroller.get_vadjustment())
        self.build_signin()
        self.build_menu()
        self.build_setup()
        self.build_scores()
        self.connect("key-press-event", self.on_key)
        self.connect("destroy", lambda *_: [g.stop() for g in self.games.values()])
        self.show_all()
        self.show_signin()
        if self.store.broken:
            self.say(f"Warning: the saved players file could not be read, so nothing will be saved. "
                     f"The file is {DATA_FILE}.")

    # ----- messages -----
    def say(self, text):
        self.status.set_text(text)
        # Wait a moment so Orca's focus message doesn't cut this off; only the latest message is read.
        if self.speak_id:
            GLib.source_remove(self.speak_id)
        self.speak_id = GLib.timeout_add(250, self.announce, text)

    def announce(self, text):
        self.speak_id = 0
        try:
            self.get_accessible().emit("announcement", text)
        except TypeError:
            pass  # accessibility library too old to announce
        return False

    def page(self, name, title):
        for g in self.games.values():
            g.stop()
        if name not in self.games:
            self.game = None
        self.stack.set_visible_child_name(name)
        self.bar.set_visible(name in self.games)
        self.info.set_visible(name in self.games)
        self.set_title("Purple Desserts - " + title if title else "Purple Desserts")

    # ----- sign in -----
    def build_signin(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.pack_start(style(Gtk.Label(label="Welcome to Purple Desserts", xalign=0), "heading"), False, False, 0)
        box.pack_start(Gtk.Label(label="Sign in to save your progress and scores.", xalign=0, wrap=True),
                       False, False, 0)
        self.players_lab = Gtk.Label(xalign=0, wrap=True)
        box.pack_start(self.players_lab, False, False, 0)
        self.name_entry = Gtk.Entry(max_length=24, activates_default=True)
        self.pass_entry = Gtk.Entry(visibility=False, activates_default=True)
        box.pack_start(labelled("Your _name", self.name_entry), False, False, 0)
        box.pack_start(labelled("_Password (you can leave it empty)", self.pass_entry), False, False, 0)
        self.signin_btn = Gtk.Button(label="_Sign in", use_underline=True, can_default=True)
        self.signin_btn.connect("clicked", self.on_signin, False)
        create = Gtk.Button(label="_Create new player", use_underline=True)
        create.connect("clicked", self.on_signin, True)
        q = Gtk.Button(label="_Quit", use_underline=True)
        q.connect("clicked", lambda *_: self.app.quit())
        for b in (self.signin_btn, create, q):
            box.pack_start(b, False, False, 0)
        self.stack.add_named(box, "signin")

    def show_signin(self):
        self.user = None
        self.page("signin", "Sign in")
        names = self.store.names()
        self.players_lab.set_text(("Players on this computer: " + ", ".join(names) + ".") if names else
                                  "No players yet. Type your name and choose Create new player.")
        self.name_entry.set_text(self.store.data.get("last", ""))
        self.pass_entry.set_text("")
        self.signin_btn.grab_default()
        self.name_entry.grab_focus()
        self.say("Sign in. Type your name and password, then press Enter. "
                 "New here? Type a name and press Alt+C to create a player.")

    def on_signin(self, _b, create):
        global sound_on
        name = " ".join(self.name_entry.get_text().split())
        pw = self.pass_entry.get_text()
        if not name:
            play("wrong")
            self.say("Please type your name first.")
            self.name_entry.grab_focus()
            return
        key, err = (self.store.create if create else self.store.sign_in)(name, pw)
        if not key:
            play("wrong")
            self.say(err)
            (self.pass_entry if "password" in err else self.name_entry).grab_focus()
            return
        self.user = key
        p = self.store.player(key)
        sound_on = p.get("sound", True)
        play("doorbell")
        self.show_menu(("Welcome, " if create else "Welcome back, ") + p["name"] + ". ")

    # ----- menu -----
    def build_menu(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.menu_head = style(Gtk.Label(xalign=0, wrap=True), "heading")
        box.pack_start(self.menu_head, False, False, 0)
        self.menu_keys = {}
        for n, cls in enumerate(GAMES, 1):
            b = Gtk.Button(label=f"_{n}  {cls.title}", use_underline=True)
            b.connect("clicked", lambda _b, k=cls.key: self.show_setup(k))
            box.pack_start(b, False, False, 0)
            self.menu_keys[str(n)] = b
            if n == 1:
                self.first_btn = b
        for key, label, fn in (("s", "_Scoreboard", self.show_scores), ("o", "Sign _out", self.sign_out),
                               ("q", "_Quit", self.app.quit)):
            b = Gtk.Button(label=label, use_underline=True)
            b.connect("clicked", lambda _b, fn=fn: fn())
            box.pack_start(b, False, False, 0)
            self.menu_keys[key] = b
        self.sound_check = Gtk.CheckButton(label="Sound _effects", use_underline=True)
        self.sound_check.connect("toggled", self.on_sound)
        box.pack_start(self.sound_check, False, False, 0)
        self.stack.add_named(box, "menu")

    def on_sound(self, chk):
        global sound_on
        sound_on = chk.get_active()
        if self.user:
            self.store.player(self.user)["sound"] = sound_on
            self.store.save()

    def show_menu(self, prefix=""):
        if not self.user:
            return self.show_signin()
        self.page("menu", "")
        name = self.store.player(self.user)["name"]
        self.menu_head.set_text(f"Signed in as {name}. Choose a game.")
        self.sound_check.set_active(sound_on)
        games = ", ".join(f"{n} for {cls.title}" for n, cls in enumerate(GAMES, 1))
        self.say(prefix + f"Main menu. Press {games}. S for the scoreboard, O to sign out, Q to quit.")
        self.first_btn.grab_focus()

    def sign_out(self):
        play("door")
        self.show_signin()

    # ----- choose difficulty and level -----
    def build_setup(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.setup_head = style(Gtk.Label(xalign=0, wrap=True), "heading")
        box.pack_start(self.setup_head, False, False, 0)
        frame = Gtk.Frame(label="Difficulty")
        rbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=6)
        frame.add(rbox)
        self.radios = {}
        prev = None
        for d, lab in zip(DIFFICULTIES, ("_Easy", "Me_dium", "_Hard")):
            r = Gtk.RadioButton.new_with_mnemonic_from_widget(prev, lab)
            r.connect("toggled", self.on_diff)
            rbox.pack_start(r, False, False, 0)
            self.radios[d] = prev = r
        box.pack_start(frame, False, False, 0)
        self.level_combo = Gtk.ComboBoxText()
        self.level_combo.get_accessible().set_name("Level")
        box.pack_start(labelled("_Level", self.level_combo), False, False, 0)
        self.setup_prog = Gtk.Label(xalign=0, wrap=True)
        box.pack_start(self.setup_prog, False, False, 0)
        go = Gtk.Button(label="_Start playing", use_underline=True)
        go.connect("clicked", lambda *_: self.play_game(self.setup_game, int(self.level_combo.get_active_id() or 1)))
        back = Gtk.Button(label="_Back to menu", use_underline=True)
        back.connect("clicked", lambda *_: self.show_menu())
        box.pack_start(go, False, False, 0)
        box.pack_start(back, False, False, 0)
        self.stack.add_named(box, "setup")
        self.setup_game = None

    def chosen_diff(self):
        return next(d for d, r in self.radios.items() if r.get_active())

    def show_setup(self, key):
        g = self.games[key]
        self.setup_game = g
        self.page("setup", g.title)
        self.setup_head.set_text(f"{g.title}. Choose how hard it is and which level to play.")
        for d, r in self.radios.items():
            r.get_accessible().set_description(g.describe(d))
        diff = self.store.player(self.user)["difficulty"].get(key, "Easy")
        if self.radios[diff].get_active():
            self.on_diff(self.radios[diff])
        else:
            self.radios[diff].set_active(True)
        self.radios[diff].grab_focus()
        self.say(f"{g.title}. Use the arrow keys to choose Easy, Medium or Hard. "
                 "Press Alt+L to pick a level, then Alt+S to start.")

    def on_diff(self, r):
        if not r.get_active() or not self.setup_game or not self.user:
            return
        g, diff = self.setup_game, self.chosen_diff()
        pr = self.store.progress(self.user, g.key, diff)
        self.level_combo.remove_all()
        for n in range(1, pr["unlocked"] + 1):
            self.level_combo.append(str(n), g.level_name(n))
        self.level_combo.set_active_id(str(pr["unlocked"]))
        self.setup_prog.set_text(f"{g.describe(diff)} Levels unlocked: {pr['unlocked']} of {MAX_LEVEL}. "
                                 f"Best score: {pr['best']}. Games won: {pr['won']} of {pr['played']}.")

    def play_game(self, g, level):
        if g is None:
            return
        diff = self.chosen_diff() if self.stack.get_visible_child_name() == "setup" else g.diff
        self.store.player(self.user)["difficulty"][g.key] = diff
        self.store.save()
        self.page(g.key, g.title)
        self.game = g
        g.start(level, diff)
        self.nextb.hide()
        self.info.set_text(f"{g.title}. Level {level} of {MAX_LEVEL}, {diff}.")
        self.say(f"Level {level}, {diff}. {g.intro()}"
                 + (" " + g.order_text if isinstance(g, Cakes) else ""))
        g.first_widget().grab_focus()

    def on_finish(self, g, won, score, msg):
        unlocked = self.store.record(self.user, g.key, g.diff, g.level, won, score)
        pr = self.store.progress(self.user, g.key, g.diff)
        text = msg + " "
        if won:
            text += f"Level passed! You scored {score} points."
            if score >= pr["best"] and pr["won"] > 1:
                text += " That is your best score!"
            if unlocked:
                self.later_sound(2800, "levelup")
                text += f" Level {g.level + 1} is now unlocked."
            if g.level < pr["unlocked"]:
                self.nextb.show()
                text += " Press Alt+X for the next level, or Alt+N to play again."
            else:
                text += " You finished the last level! Press Alt+N to play again."
        else:
            text += "Level not passed. Press Alt+N to try again, or Alt+M for the menu."
        self.say(text)

    def later_sound(self, ms, name):
        g = self.game
        if g:
            g.later(ms, play, name)

    # ----- scoreboard -----
    def build_scores(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.score_view = Gtk.TextView(editable=False, cursor_visible=True, wrap_mode=Gtk.WrapMode.WORD)
        self.score_view.get_accessible().set_name("Scoreboard")
        sc = Gtk.ScrolledWindow(min_content_height=380)
        sc.add(self.score_view)
        box.pack_start(sc, True, True, 0)
        back = Gtk.Button(label="_Back to menu", use_underline=True)
        back.connect("clicked", lambda *_: self.show_menu())
        box.pack_start(back, False, False, 0)
        self.stack.add_named(box, "scores")

    def show_scores(self):
        self.page("scores", "Scoreboard")
        lines = ["Scoreboard. The top 10 scores for each game.", ""]
        for cls in GAMES:
            lines.append(cls.title + ":")
            top = self.store.top(cls.key)
            if not top:
                lines.append("No scores yet.")
            for i, s in enumerate(top, 1):
                lines.append(f"{i}. {s['player']}, {s['score']} points, level {s['level']}, "
                             f"{s['difficulty']}, {nice_date(s['date'])}.")
            lines.append("")
        p = self.store.player(self.user)
        lines.append(f"Your progress, {p['name']}:")
        for cls in GAMES:
            parts = []
            for d in DIFFICULTIES:
                pr = p["progress"].get(cls.key, {}).get(d)
                if pr and pr["played"]:
                    parts.append(f"{d}: level {pr['unlocked']} of {MAX_LEVEL} unlocked, best score {pr['best']}, "
                                 f"won {pr['won']} of {pr['played']} games.")
            lines.append(f"{cls.title}: " + (" ".join(parts) if parts else "not played yet."))
        buf = self.score_view.get_buffer()
        buf.set_text("\n".join(lines))
        buf.place_cursor(buf.get_start_iter())
        self.score_view.grab_focus()
        self.say("Scoreboard. Use the arrow keys to read it. Press Escape to go back to the menu.")

    # ----- keys -----
    def on_key(self, _w, ev):
        page = self.stack.get_visible_child_name()
        if ev.keyval == Gdk.KEY_Escape and page not in ("signin", "menu"):
            self.show_menu(); return True
        mods = ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK)
        if page == "menu" and not mods:
            ch = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
            if ch in self.menu_keys:
                self.menu_keys[ch].clicked(); return True
        return False


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.lennox.PurplePlace")

    def do_activate(self):
        (self.props.active_window or Window(self)).present()


if __name__ == "__main__":
    sys.exit(App().run([sys.argv[0]]))
