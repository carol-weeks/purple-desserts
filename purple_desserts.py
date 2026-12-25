#!/usr/bin/env python3
"""Purple Desserts - eight accessible games in one hub: Purple Desserts Pairs, Purple Decoration, Comfy Cakes,
Purple Dress Up Boutique, Purple Trivia Party, Purple Word Scramble, Purple Hangman and Purple Anagrams.
GTK3, fully keyboard playable, labelled for Orca, with realistic sound effects.
Each game has 40 levels and Easy, Medium and Hard. Players sign in, their progress is saved,
and a scoreboard keeps the best scores.
Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU AGPL v3 or later."""
import os, sys, json, math, random, shutil, subprocess, hashlib, secrets, time, tempfile
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

VERSION = "2.3.0"
DIFFICULTIES = ("Easy", "Medium", "Hard")
MULTIPLIER = {"Easy": 1, "Medium": 2, "Hard": 3}
MAX_LEVEL = 40


# ---------- levels, questions and words (data/content.json) ----------
def load_content():
    here = os.path.dirname(os.path.realpath(__file__))
    for d in (os.path.join(here, "data"), os.path.join(here, "..", "share", "purple-desserts", "data")):
        path = os.path.join(d, "content.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    raise SystemExit("Purple Desserts: data/content.json is missing.")


CONTENT = load_content()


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
    LEVELS = []  # 40 levels from data/content.json, made by tools/make_levels.py

    @classmethod
    def level_name(cls, n):
        return f"Level {n}: {cls.LEVELS[n - 1]['name']}"

    def lv(self):
        """The settings of the level being played."""
        return self.LEVELS[self.level - 1]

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
             "Lollipop", "Ice cream", "Pudding", "Waffle", "Macaron", "Cherry tart",
             "Cheesecake", "Eclair", "Fudge", "Jelly roll", "Pancake", "Sundae", "Strudel", "Toffee", "Truffle"]
    LEVELS = CONTENT["levels"]["pairs"]
    DIFF = {"Easy": (2500, None), "Medium": (1500, 3), "Hard": (800, 2)}  # peek ms, moves per pair

    @classmethod
    def describe(cls, diff):
        peek, per = cls.DIFF[diff]
        limit = "no move limit" if per is None else f"{per} moves for each pair"
        return f"{diff}: {limit}. Cards that do not match stay up for {peek / 1000:g} seconds."

    def intro(self):
        n = self.lv()["cards"]
        rows, last = divmod(n, 4)
        layout = f"{rows} rows of 4" + (f" and a last row of {last}" if last else "") if rows else f"one row of {n}"
        lim = f" You have {self.limit} moves." if self.limit else ""
        quick = " On this level the cards turn back faster." if self.lv()["quick"] else ""
        return (f"Find the matching pairs. There are {n} cards in {layout}.{lim}{quick} "
                "Press Enter on a card to flip it. Tab or arrow keys move between cards.")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.grid = Gtk.Grid(row_spacing=6, column_spacing=6, column_homogeneous=True, row_homogeneous=True)
        self.pack_start(self.grid, True, True, 0)
        self.buttons = []

    def new_game(self):
        n = self.lv()["cards"]
        self.pairs = n // 2
        self.peek, per = self.DIFF[self.diff]
        if self.lv()["quick"]:
            self.peek = int(self.peek * 0.6)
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


# ---------- Comfy Cakes ----------
class Cakes(Game):
    key, title = "cakes", "Comfy Cakes"
    OPTS = {"flavor": ["Vanilla", "Chocolate", "Strawberry", "Lemon", "Red velvet", "Carrot"],
            "shape": ["Round", "Square", "Heart", "Star"],
            "icing": ["White", "Pink", "Brown", "Yellow", "Blue"],
            "topping": ["Cherry", "Sprinkles", "Candle", "Nuts", "Strawberries"],
            "layers": ["One layer", "Two layers", "Three layers"]}
    LABELS = {"flavor": "_Flavor", "shape": "_Shape", "icing": "_Icing", "topping": "_Topping", "layers": "La_yers"}
    LEVELS = CONTENT["levels"]["cakes"]
    DIFF = {"Easy": (0, 0.6, True), "Medium": (90, 0.7, True), "Hard": (45, 0.8, False)}  # seconds, to pass, hints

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
        self.orders, parts = self.lv()["orders"], self.lv()["parts"]
        self.seconds, need, self.hints = self.DIFF[self.diff]
        self.need = math.ceil(self.orders * need - 1e-9)
        self.parts = list(self.OPTS)[:parts]
        small = self.lv()["small"]  # fewer choices on the easier levels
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
    COUNT = ""  # which level setting says how many rounds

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
        return self.lv()[self.COUNT]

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
    LEVELS, COUNT = CONTENT["levels"]["trivia"], "questions"
    SECONDS = {"Easy": 0, "Medium": 30, "Hard": 15}
    CHOICES = {"Easy": 3, "Medium": 4, "Hard": 4}
    UNIT = "questions right"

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
        tier = self.lv()["tier"]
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
    LEVELS, COUNT = CONTENT["levels"]["scramble"], "words"

    def rules(self):
        return ("Put the mixed-up letters in the right order to make a word. Type it and press Enter. "
                "Alt+H for a hint, Alt+L to hear the letters, Alt+K to skip.")

    def setup(self):
        words = [w for n in self.lv()["lengths"] for w in CONTENT["words"][str(n)]]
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
    LEVELS, COUNT = CONTENT["levels"]["anagrams"], "words"

    def rules(self):
        return ("Use all the letters of a word to make a different word. Type it and press Enter. "
                "Alt+H for a hint, Alt+L to hear the letters, Alt+K to skip.")

    def setup(self):
        words = [w for g in self.lv()["groups"] for w in CONTENT["anagrams"][g]]
        self.pool = random.sample(words, self.total)

    def round_intro(self):
        given, self.clue, answers = self.pool[self.n - 1]
        self.answer, self.accept = answers[0], set(answers)
        self.shown = given
        self.what = f"Word {self.n} of {self.total}: make a new word from {given}. The letters are"


# ---------- Purple Hangman ----------
class Hangman(RoundGame):
    key, title = "hangman", "Purple Hangman"
    LEVELS, COUNT = CONTENT["levels"]["hangman"], "words"
    MISSES = {"Easy": 8, "Medium": 6, "Hard": 5}
    CLUE = {"Easy": True, "Medium": True, "Hard": False}
    UNIT = "words"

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
        words = [w for n in self.lv()["lengths"] for w in CONTENT["words"][str(n)]]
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
    LEVELS, COUNT = CONTENT["levels"]["dressup"], "customers"
    SECONDS = {"Easy": 0, "Medium": 0, "Hard": 60}
    UNIT = "happy customers"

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
        nparts = self.lv()["parts"]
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


# ---------- Purple Decoration ----------
DECO = CONTENT["decorate"]
DECO_COLORS = dict(DECO["colors"])  # name -> "#rrggbb"
DECO_ITEMS = {d[0]: {"name": d[0], "colored": d[1], "shape": d[2], "own": d[3], "prefer": d[4], "kind": kind}
              for kind, items in DECO["kinds"] for d in items}
# where things go on the picture of each dessert: an area ("ell" x, y, rx, ry), a rim, or a box ("rect" x, y, w, h)
DECO_GEOM = {
    "cake": {"top": ("ell", 180, 92, 84, 22), "center": ("pt", 180, 92), "edge": ("rim", 180, 92, 98, 28),
             "sides": ("rect", 88, 104, 184, 76), "bottom": ("rim", 180, 188, 100, 28)},
    "pie": {"top": ("ell", 180, 146, 74, 22), "center": ("pt", 180, 146), "edge": ("rim", 180, 146, 90, 30)},
    "cupcake": {"top": ("ell", 180, 112, 54, 26), "center": ("pt", 180, 84), "edge": ("rim", 180, 136, 66, 12)},
    "cookie": {"top": ("ell", 180, 125, 66, 66), "center": ("pt", 180, 125), "edge": ("rim", 180, 125, 82, 82)},
}
DECO_COUNT = {"top": 9, "center": 1, "edge": 14, "sides": 10, "bottom": 10}


def hex_rgb(h):
    return int(h[1:3], 16) / 255, int(h[3:5], 16) / 255, int(h[5:7], 16) / 255


def deco_points(spot, geom, rnd, n):
    """Places on the picture for one decoration."""
    g = geom[spot]
    if g[0] == "pt":
        return [(g[1], g[2])]
    if g[0] == "rect":
        _, x, y, w, h = g
        return [(x + rnd.random() * w, y + rnd.random() * h) for _ in range(n)]
    _, cx, cy, rx, ry = g
    if g[0] == "rim":
        front = spot == "bottom"  # only the front of the bottom edge can be seen
        out = []
        for k in range(n):
            a = (math.pi * (k + 0.5) / n) if front else (2 * math.pi * k / n)
            out.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        return out
    out = []
    for _ in range(n):
        a, r = rnd.random() * 2 * math.pi, math.sqrt(rnd.random()) * 0.9
        out.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)))
    return out


class Decorate(RoundGame):
    key, title = "decorate", "Purple Decoration"
    LEVELS, COUNT = CONTENT["levels"]["decorate"], "customers"
    SECONDS = {"Easy": 0, "Medium": 0, "Hard": 60}  # Hard also gets 20 more seconds for each decoration
    EXTRA = {"Easy": 2, "Medium": 2, "Hard": 0}  # extra decorations of your own that a customer accepts
    MAX_ON = 12
    UNIT = "happy customers"
    PRAISE = ["Beautiful!", "That looks delicious!", "What a work of art!", "Wonderful decorating!",
              "So pretty!", "A real showstopper!"]
    save_creation = None  # the window sets this: saves a free studio dessert, returns how many are saved

    @classmethod
    def describe(cls, diff):
        h = {"Easy": "You can check your dessert against the order before you serve it, and you are told what was missing.",
             "Medium": "No checking before you serve, but you are told what was missing.",
             "Hard": "No checking, no extra decorations, and you are only told how many parts were right."}[diff]
        t = "60 seconds, plus 20 seconds for each decoration." if diff == "Hard" else "No time limit."
        return f"{diff}: {h} {t} {cls.pass_text(cls, diff)}"

    def rules(self):
        check = " Alt+K checks it against the order." if self.diff == "Easy" else ""
        return ("Customers order decorated desserts. Spread the base with Alt+B and Alt+O. "
                "Then add each decoration: choose the kind, the decoration, its color and where it goes, "
                "and press Alt+A. Alt+L looks at your dessert, Alt+V serves it, Alt+R repeats the order."
                f"{check} Alt+F opens the free decorating studio, where you decorate anything you like.")

    def __init__(self, say, finish):
        super().__init__(say, finish)
        self.loading = False
        self.free = False
        self.dessert, self.base, self.bcolor, self.placed = "cupcake", None, None, []

        self.dessert_combo = combo([d for d in DECO["desserts"]], "Dessert to decorate")
        self.dessert_combo.connect("changed", self.on_dessert)
        self.dessert_row = labelled("D_essert to decorate", self.dessert_combo)
        self.pack_start(self.dessert_row, False, False, 0)

        self.base_combo = Gtk.ComboBoxText()
        self.base_combo.get_accessible().set_name("Base frosting")
        self.base_combo.connect("changed", self.on_base)
        self.bcolor_combo = combo([c for c, _h in DECO["colors"][:DECO["base_colors"]]], "Base color")
        self.bcolor_combo.connect("changed", self.on_base)
        self.pack_start(labelled("_Base frosting", self.base_combo), False, False, 0)
        self.pack_start(labelled("Base c_olor", self.bcolor_combo), False, False, 0)

        adder = Gtk.Frame(label="Add a decoration")
        abox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=6)
        adder.add(abox)
        self.kind_combo = combo([k for k, _items in DECO["kinds"]], "Kind of decoration")
        self.kind_combo.connect("changed", self.on_kind)
        self.deco_combo = Gtk.ComboBoxText()
        self.deco_combo.get_accessible().set_name("Decoration")
        self.deco_combo.connect("changed", self.on_deco)
        self.dcolor_combo = combo([c for c, _h in DECO["colors"]], "Decoration color")
        self.where_combo = Gtk.ComboBoxText()
        self.where_combo.get_accessible().set_name("Where it goes")
        for lab, w in (("K_ind", self.kind_combo), ("_Decoration", self.deco_combo),
                       ("Decoration _color", self.dcolor_combo), ("_Where it goes", self.where_combo)):
            abox.pack_start(labelled(lab, w), False, False, 0)
        add = Gtk.Button(label="_Add decoration", use_underline=True)
        add.connect("clicked", self.on_add)
        abox.pack_start(add, False, False, 0)
        self.pack_start(adder, False, False, 0)

        self.on_lab = style(Gtk.Label(xalign=0, wrap=True), "info")
        self.pack_start(self.on_lab, False, False, 0)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.pack_start(self.list_box, False, False, 0)

        self.area = Gtk.DrawingArea()
        self.area.set_size_request(360, 240)
        self.area.connect("draw", self.on_draw)
        self.area.get_accessible().set_name("Picture of your dessert")
        self.pack_start(self.area, False, False, 0)

        self.btns = {}
        for key, label, fn in (("serve", "Ser_ve to the customer", self.on_serve),
                               ("check", "Chec_k against the order", self.on_check),
                               ("look", "_Look at my dessert", self.on_look),
                               ("undo", "_Undo the last decoration", lambda *_: self.remove(len(self.placed) - 1)),
                               ("fresh", "S_tart a fresh dessert", self.on_fresh),
                               ("repeat", "_Repeat the order", self.repeat),
                               ("show", "S_how it off and save it", self.on_show_off),
                               ("free", "_Free decorating studio", self.on_free),
                               ("back", "_Finish the studio, back to customer orders", self.on_back)):
            b = Gtk.Button(label=label, use_underline=True)
            b.connect("clicked", fn)
            b.set_no_show_all(True)
            self.pack_start(b, False, False, 0)
            self.btns[key] = b
        self.fill_kind()

    # ----- widgets -----
    def first_widget(self):
        return self.dessert_combo if self.free else self.base_combo

    def show_mode(self):
        order = not self.free
        self.dessert_row.set_no_show_all(order)
        self.dessert_row.set_visible(self.free)
        if self.free:
            self.dessert_row.show_all()
        for key, b in self.btns.items():
            if key in ("serve", "repeat", "free"):
                b.set_visible(order)
            elif key == "check":
                b.set_visible(order and self.diff == "Easy")
            elif key in ("show", "back"):
                b.set_visible(self.free)
            else:
                b.set_visible(True)
        self.time_lab.set_visible(order and bool(self.seconds))

    def fill_kind(self):
        self.loading = True
        items = DECO["kinds"][max(0, self.kind_combo.get_active())][1]
        self.deco_combo.remove_all()
        for d in items:
            self.deco_combo.append_text(d[0])
        self.deco_combo.set_active(0)
        self.loading = False
        self.on_deco()

    def on_kind(self, *_):
        self.fill_kind()

    def cur_item(self):
        return DECO_ITEMS[self.deco_combo.get_active_text()]

    def on_deco(self, *_):
        if self.deco_combo.get_active() < 0:
            return
        it = self.cur_item()
        self.dcolor_combo.set_sensitive(it["colored"])
        self.dcolor_combo.get_accessible().set_description(
            "" if it["colored"] else f"{it['name'].capitalize()} come in their own colors.")

    def set_dessert(self, key):
        """Start a plain dessert of this kind."""
        self.loading = True
        self.dessert, self.base, self.bcolor, self.placed = key, None, None, []
        d = DECO["desserts"][key]
        self.base_combo.remove_all()
        self.base_combo.append_text("No base yet")
        for name, _fixed in d["bases"]:
            self.base_combo.append_text(name)
        self.base_combo.set_active(0)
        self.bcolor_combo.set_active(0)
        self.bcolor_combo.set_sensitive(False)
        self.where_combo.remove_all()
        for _k, text in d["spots"]:
            self.where_combo.append_text(text)
        self.where_combo.set_active(0)
        self.loading = False
        self.refresh()

    def on_dessert(self, *_):
        if self.loading or not self.free:
            return
        self.set_dessert(self.dessert_combo.get_active_text())
        play("plop")

    def base_info(self):
        i = self.base_combo.get_active()
        return DECO["desserts"][self.dessert]["bases"][i - 1] if i > 0 else None

    def on_base(self, *_):
        if self.loading:
            return
        b = self.base_info()
        self.base = b[0] if b else None
        self.bcolor_combo.set_sensitive(bool(b) and b[1] is None)
        self.bcolor = self.bcolor_combo.get_active_text() if b and b[1] is None else None
        self.bcolor_combo.get_accessible().set_description(
            f"{b[0].capitalize()} has its own color." if b and b[1] else "")
        if b:
            play("spread")
        self.refresh()

    # ----- words -----
    def spot_text(self, spot, dessert=None):
        return dict(DECO["desserts"][dessert or self.dessert]["spots"])[spot]

    def deco_text(self, name, color, spot, dessert=None, colors=True, spots=True):
        it = DECO_ITEMS[name]
        text = f"{color.lower()} {name}" if it["colored"] and colors and color else name
        return text + (" " + self.spot_text(spot, dessert) if spots and spot else "")

    @staticmethod
    def base_text(base, color):
        return f"{color.lower()} {base}" if color else base

    @staticmethod
    def join(parts):
        return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]

    def describe_dessert(self):
        what = DECO["desserts"][self.dessert]["a"][2:]
        text = f"Your {what} has " + (self.base_text(self.base, self.bcolor) if self.base else "no base yet") + "."
        if self.placed:
            text += " Decorations: " + " ".join(f"{i}, {self.deco_text(*p)}." for i, p in enumerate(self.placed, 1))
        else:
            text += " No decorations yet."
        return text

    def refresh(self):
        clear(self.list_box)
        n = len(self.placed)
        self.on_lab.set_text(f"On your dessert: {n} decoration{'s' if n != 1 else ''}. Press a decoration to take it off."
                             if n else "On your dessert: no decorations yet.")
        for i, p in enumerate(self.placed):
            b = Gtk.Button(label=f"Take off {i + 1}: {self.deco_text(*p)}")
            b.connect("clicked", lambda _b, i=i: self.remove(i))
            self.list_box.pack_start(b, False, False, 0)
        self.list_box.show_all()
        self.area.get_accessible().set_description(self.describe_dessert())
        self.area.queue_draw()

    # ----- decorating -----
    def on_add(self, *_):
        if self.over and not self.free:
            return self.check_over()
        if len(self.placed) >= self.MAX_ON:
            play("wrong")
            self.say(f"Your dessert is full. It holds {self.MAX_ON} decorations. Take one off first.")
            return
        it = self.cur_item()
        color = self.dcolor_combo.get_active_text() if it["colored"] else None
        spot = DECO["desserts"][self.dessert]["spots"][max(0, self.where_combo.get_active())][0]
        self.placed.append((it["name"], color, spot))
        if it["shape"] in ("sprinkles", "dots", "dust", "sparkle"):
            play("sprinkle")
        elif it["kind"] == "Piped icing" or it["shape"] == "drip":
            play("squeeze")
        else:
            play("plop")
        self.refresh()
        self.say(f"Added {self.deco_text(it['name'], color, spot)}. "
                 f"{len(self.placed)} decoration{'s' if len(self.placed) != 1 else ''} on your dessert.")

    def remove(self, i):
        if not 0 <= i < len(self.placed):
            self.say("There are no decorations to take off.")
            return
        p = self.placed.pop(i)
        play("rustle")
        self.refresh()
        kids = self.list_box.get_children()
        (kids[min(i, len(kids) - 1)] if kids else self.base_combo).grab_focus()
        self.say(f"Took off {self.deco_text(*p)}. {len(self.placed)} left.")

    def on_fresh(self, *_):
        self.set_dessert(self.dessert)
        play("rustle")
        self.say(f"A fresh, plain {self.dessert} is ready to decorate.")
        self.base_combo.grab_focus()

    def on_look(self, *_):
        self.say(self.describe_dessert() + ("" if self.free else self.time_text()))

    # ----- customer orders -----
    def setup(self):
        L = self.lv()
        self.items, self.colors_count, self.spots_count = L["items"], L["colors"], L["spots"]
        self.desserts = L["desserts"]
        if self.diff == "Hard":
            self.seconds += 20 * self.items
        self.names = random.sample(CONTENT["dressup"]["names"], self.total)
        self.free = False
        self.show_mode()

    def new_round(self):
        self.who = self.names[self.n - 1]
        key = random.choice(self.desserts)
        d = DECO["desserts"][key]
        base, fixed = random.choice(d["bases"])
        color = None if fixed else random.choice(DECO["colors"][:DECO["base_colors"]])[0]
        spots = [k for k, _t in d["spots"]]
        order = []
        for name in random.sample(list(DECO_ITEMS), self.items):
            it = DECO_ITEMS[name]
            good = [s for s in (it["prefer"] or []) if s in spots] or spots
            order.append((name, random.choice(DECO["colors"])[0] if it["colored"] else None, random.choice(good)))
        self.order = {"dessert": key, "base": base, "color": color, "decos": order}
        self.set_dessert(key)
        decos = [self.deco_text(*o, dessert=key, colors=self.colors_count, spots=self.spots_count) for o in order]
        self.round_text = (f"Customer {self.n} of {self.total}: {self.who} wants {d['a']} with "
                           f"{self.base_text(base, color)}, decorated with {self.join(decos)}.")

    def reveal(self):
        return f"{self.who} could not wait any longer. "

    def compare(self):
        """Compare the dessert with the order: (number of right parts, list of things to fix)."""
        o, fixes, right = self.order, [], 0
        want_base = self.base_text(o["base"], o["color"])
        if not self.base:
            fixes.append(f"spread the base: {want_base}")
        elif self.base != o["base"] or self.bcolor != o["color"]:
            fixes.append(f"the base should be {want_base}, not {self.base_text(self.base, self.bcolor)}")
        else:
            right += 1
        unused = list(self.placed)
        for name, color, spot in o["decos"]:
            ok = lambda p: (p[0] == name and (not self.colors_count or not color or p[1] == color)
                            and (not self.spots_count or p[2] == spot))
            hit = next((p for p in unused if ok(p)), None)
            if hit:
                unused.remove(hit)
                right += 1
                continue
            near = next((p for p in unused if p[0] == name), None)
            if near:
                unused.remove(near)
                bits = []
                if self.colors_count and color and near[1] != color:
                    bits.append(f"be {color.lower()}, not {near[1].lower()}")
                if self.spots_count and near[2] != spot:
                    bits.append(f"go {self.spot_text(spot)}, not {self.spot_text(near[2])}")
                fixes.append(f"the {name} should " + " and ".join(bits))
            else:
                fixes.append("add " + self.deco_text(name, color, spot, colors=self.colors_count, spots=self.spots_count))
        extra = len(unused) - self.EXTRA[self.diff]
        if extra > 0:
            fixes.append(f"take off {extra} extra decoration{'s' if extra > 1 else ''}" +
                         (" (this customer wants only what was ordered)" if not self.EXTRA[self.diff]
                          else f" (a customer accepts up to {self.EXTRA[self.diff]} of your own)"))
        return right, fixes

    def on_check(self, *_):
        if self.check_over():
            return
        _right, fixes = self.compare()
        play("hint")
        if fixes:
            self.say("Still to do: " + "; ".join(fixes) + "." + self.time_text())
        else:
            self.say("Everything matches the order. Press Alt+V to serve it." + self.time_text())

    def on_serve(self, *_):
        if self.check_over():
            return
        if not self.base and not self.placed:
            play("wrong")
            self.say("Your dessert is still plain. Spread a base first with Alt+B.")
            return
        right, fixes = self.compare()
        total = 1 + len(self.order["decos"])
        what = DECO["desserts"][self.order["dessert"]]["a"][2:]
        if not fixes:
            play("register")
            self.later(900, play, "sparkle")
            self.round_done(True, f"Delicious! {self.who} loves the {what}. ",
                            20 + 30 * self.items + 10 * self.items * (self.colors_count + self.spots_count))
            return
        self.later(300, play, "wrong")
        if self.diff == "Hard":
            msg = f"{self.who} says {right} of {total} parts are right"
            msg += ", and there are extra decorations. " if any(f.startswith("take off") for f in fixes) else ". "
        else:
            msg = f"{self.who} says: " + "; ".join(fixes) + ". "
        self.round_done(False, msg)

    # ----- free decorating studio -----
    def on_free(self, *_):
        self.stop()
        self.free = True
        self.show_mode()
        self.prompt_lab.set_text("Free decorating studio. No customers, no timer: decorate any dessert you like.")
        self.loading = True
        self.dessert_combo.set_active(list(DECO["desserts"]).index(self.dessert))
        self.loading = False
        self.set_dessert(self.dessert)
        self.dessert_combo.grab_focus()
        self.say("Free decorating studio. Choose a cake, pie, cupcake or cookie with Alt+E, and decorate it any way "
                 "you like. Press Alt+H to show it off and save it to your creations. "
                 "Alt+F goes back to customer orders.")

    def on_back(self, *_):
        self.free = False
        self.start(self.level, self.diff)
        self.base_combo.grab_focus()
        self.say("Back to customer orders. " + self.intro())

    def on_show_off(self, *_):
        if not self.base and not self.placed:
            play("wrong")
            self.say("Your dessert is still plain. Spread a base or add a decoration first.")
            return
        text = self.describe_dessert()
        play("camera")
        self.later(600, play, "sparkle")
        saved = self.save_creation(text) if self.save_creation else 0
        tail = (f" Saved to your creations. You have {saved}. You can read them on the scoreboard."
                if saved else "")
        self.say(f"{random.choice(self.PRAISE)} {text}{tail}")

    # ----- picture for sighted players -----
    def on_draw(self, _w, cr):
        alloc = self.area.get_allocation()
        cr.translate(max(0, (alloc.width - 360) / 2), 0)
        cr.set_source_rgb(0.97, 0.94, 1.0)
        cr.rectangle(0, 0, 360, 240)
        cr.fill()
        b = self.base_info()
        base_rgb = hex_rgb(b[1] if b and b[1] else DECO_COLORS.get(self.bcolor or "", "#ffffff")) if b else None
        lattice = bool(b) and b[0] == "lattice crust"

        def ell(cx, cy, rx, ry, rgb, outline=True):
            cr.save(); cr.translate(cx, cy); cr.scale(rx, ry); cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore()
            cr.set_source_rgb(*rgb); cr.fill_preserve() if outline else cr.fill()
            if outline:
                cr.set_source_rgb(0.23, 0.08, 0.38); cr.set_line_width(1.5); cr.stroke()

        d = self.dessert
        if d == "cake":
            side = base_rgb or (0.91, 0.77, 0.54)
            ell(180, 188, 100, 28, side)
            cr.rectangle(80, 92, 200, 96); cr.set_source_rgb(*side); cr.fill()
            cr.set_source_rgb(0.23, 0.08, 0.38); cr.set_line_width(1.5)
            cr.move_to(80, 92); cr.line_to(80, 188); cr.move_to(280, 92); cr.line_to(280, 188); cr.stroke()
            ell(180, 92, 100, 28, base_rgb or (0.94, 0.83, 0.61))
        elif d == "pie":
            cr.move_to(84, 146); cr.line_to(276, 146); cr.line_to(252, 196); cr.line_to(108, 196); cr.close_path()
            cr.set_source_rgb(0.66, 0.66, 0.69); cr.fill()
            ell(180, 146, 96, 32, (0.85, 0.63, 0.36))
            ell(180, 146, 80, 25, (0.69, 0.19, 0.23) if lattice or not base_rgb else base_rgb)
        elif d == "cupcake":
            cr.move_to(118, 138); cr.line_to(242, 138); cr.line_to(226, 206); cr.line_to(134, 206); cr.close_path()
            cr.set_source_rgb(0.79, 0.66, 0.94); cr.fill_preserve()
            cr.set_source_rgb(0.23, 0.08, 0.38); cr.set_line_width(1.5); cr.stroke()
            cr.set_source_rgb(0.48, 0.25, 0.71)
            for x in range(130, 236, 14):
                cr.move_to(x, 140); cr.line_to(180 + (x - 180) * 0.75, 204); cr.stroke()
            ell(180, 128, 66, 22, (0.79, 0.54, 0.29))
            if base_rgb:
                for k, (ry, rx, y) in enumerate(((30, 64, 120), (24, 50, 104), (18, 34, 90))):
                    ell(180, y, rx, ry, base_rgb)
        else:
            ell(180, 125, 90, 90, (0.85, 0.63, 0.36))
            cr.set_source_rgb(0.55, 0.35, 0.17)
            for x, y in ((140, 90), (215, 110), (170, 170), (230, 160), (125, 150)):
                cr.arc(x, y, 5, 0, 2 * math.pi); cr.fill()
            if base_rgb:
                ell(180, 125, 80, 80, base_rgb)
        if lattice:
            cr.save(); cr.translate(180, 146); cr.scale(80, 25); cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore()
            cr.clip()
            cr.set_source_rgb(0.85, 0.63, 0.36); cr.set_line_width(7)
            for k in range(-5, 6):
                cr.move_to(180 + k * 24 - 40, 116); cr.line_to(180 + k * 24 + 40, 176)
                cr.move_to(180 + k * 24 + 40, 116); cr.line_to(180 + k * 24 - 40, 176)
            cr.stroke(); cr.reset_clip()

        geom = DECO_GEOM[d]
        for idx, (name, color, spot) in enumerate(self.placed):
            it = DECO_ITEMS[name]
            cols = [DECO_COLORS[color]] if it["colored"] and color else (it["own"] or ["#ffffff"])
            rnd = random.Random(idx * 7919 + len(name))
            shape = it["shape"]
            big = 2.2 if spot == "center" else 1.0
            if shape == "lattice":
                g = geom["top"]
                cr.save(); cr.translate(g[1], g[2]); cr.scale(g[3], g[4]); cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore()
                cr.clip(); cr.set_source_rgb(*hex_rgb(cols[0])); cr.set_line_width(3)
                for k in range(-6, 7):
                    cr.move_to(g[1] + k * 16 - 30, g[2] - 40); cr.line_to(g[1] + k * 16 + 30, g[2] + 40)
                    cr.move_to(g[1] + k * 16 + 30, g[2] - 40); cr.line_to(g[1] + k * 16 - 30, g[2] + 40)
                cr.stroke(); cr.reset_clip()
                continue
            if shape == "text":
                g = geom[spot]
                x, y = (g[1] + g[3] / 2, g[2] + g[4] / 2) if g[0] == "rect" else (g[1], g[2])
                words = name.replace(" writing", "")
                cr.select_font_face("Sans"); cr.set_font_size(15)
                ext = cr.text_extents(words)
                cr.move_to(x - ext.width / 2, y + ext.height / 2)
                cr.set_source_rgb(*hex_rgb(cols[0])); cr.show_text(words)
                continue
            n = 60 if shape == "dust" else 24 if shape in ("sprinkles", "sparkle") else DECO_COUNT[spot]
            if shape in ("sprinkles", "sparkle", "dust") and spot == "center":
                n, big = 12, 1.0  # a little pile in the middle
                pts = [(geom["center"][1] + rnd.uniform(-14, 14), geom["center"][2] + rnd.uniform(-8, 8)) for _ in range(n)]
            else:
                pts = deco_points(spot, geom, rnd, n)
            for k, (x, y) in enumerate(pts):
                cr.set_source_rgb(*hex_rgb(cols[k % len(cols)]))
                self.draw_mark(cr, shape, x, y, big, rnd, cols)

    @staticmethod
    def outline(cr):
        """Fill, then a thin grey line around it, so white candy shows on white icing."""
        cr.fill_preserve()
        cr.set_source_rgba(0.2, 0.1, 0.3, 0.55)
        cr.set_line_width(0.8)
        cr.stroke()

    @classmethod
    def draw_mark(cls, cr, shape, x, y, s, rnd, cols):
        cr.set_line_width(2 * s)
        if shape == "blob":
            cr.arc(x, y, 5 * s, 0, 2 * math.pi); cls.outline(cr)
        elif shape == "dots":
            cr.arc(x, y, 2.6 * s, 0, 2 * math.pi); cls.outline(cr)
        elif shape in ("star", "sparkle"):
            pts = 5 if shape == "star" else 4
            r1, r2 = (6 * s, 2.6 * s) if shape == "star" else (4 * s, 1.2 * s)
            for k in range(pts * 2):
                r = r1 if k % 2 == 0 else r2
                a = -math.pi / 2 + k * math.pi / pts
                (cr.move_to if k == 0 else cr.line_to)(x + r * math.cos(a), y + r * math.sin(a))
            cr.close_path(); cls.outline(cr)
        elif shape == "wave":
            cr.move_to(x - 7 * s, y)
            cr.curve_to(x - 3 * s, y - 6 * s, x + 3 * s, y + 6 * s, x + 7 * s, y); cr.stroke()
        elif shape == "drip":
            cr.set_line_width(4 * s); cr.set_line_cap(1)
            cr.move_to(x, y); cr.line_to(x, y + rnd.uniform(8, 18) * s); cr.stroke()
        elif shape == "flower":
            for k in range(5):
                a = k * 2 * math.pi / 5
                cr.arc(x + 4 * s * math.cos(a), y + 4 * s * math.sin(a), 2.6 * s, 0, 2 * math.pi); cr.fill()
            cr.set_source_rgb(1, 0.88, 0.3); cr.arc(x, y, 2 * s, 0, 2 * math.pi); cr.fill()
        elif shape == "leaf":
            cr.save(); cr.translate(x, y); cr.rotate(rnd.uniform(0, math.pi)); cr.scale(6 * s, 2.6 * s)
            cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore(); cr.fill()
        elif shape == "heart":
            r = 3 * s
            cr.arc(x - r, y, r, math.pi, 0); cr.arc(x + r, y, r, math.pi, 0)
            cr.line_to(x, y + 3 * r); cr.close_path(); cls.outline(cr)
        elif shape == "sprinkles":
            a = rnd.uniform(0, math.pi)
            cr.set_line_width(2.4); cr.set_line_cap(1)
            cr.move_to(x - 3 * math.cos(a), y - 3 * math.sin(a)); cr.line_to(x + 3 * math.cos(a), y + 3 * math.sin(a))
            cr.stroke()
        elif shape == "stick":
            cr.set_line_width(3 * s); cr.move_to(x, y + 8 * s); cr.line_to(x, y - 6 * s)
            cr.arc(x + 3 * s, y - 6 * s, 3 * s, math.pi, 0); cr.stroke()
        elif shape == "candle":
            cr.rectangle(x - 2 * s, y - 14 * s, 4 * s, 14 * s); cr.fill()
            cr.set_source_rgb(1, 0.65, 0.1); cr.arc(x, y - 17 * s, 2.6 * s, 0, 2 * math.pi); cr.fill()
        elif shape == "dust":
            cr.arc(x, y, 1.2, 0, 2 * math.pi); cr.fill()


GAMES = (Pairs, Decorate, Cakes, DressUp, Trivia, Scramble, Hangman, Anagrams)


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
        self.games["decorate"].save_creation = self.save_creation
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

    def save_creation(self, text):
        """Keep a dessert from the free decorating studio. Returns how many the player has saved."""
        if not self.user:
            return 0
        saved = self.store.player(self.user).setdefault("creations", [])
        saved.append({"date": time.strftime("%Y-%m-%d"), "text": text})
        del saved[:-50]  # keep the newest 50
        self.store.save()
        return len(saved)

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
        made = p.get("creations", [])
        lines += ["", f"Your desserts from the Purple Decoration studio: {len(made) or 'none yet'}."]
        for i, c in enumerate(reversed(made), 1):
            lines.append(f"{i}. {nice_date(c['date'])}: {c['text']}")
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
