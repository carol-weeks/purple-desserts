#!/usr/bin/env python3
"""Make the 40 levels of every game and save them in data/content.json under "levels".
The computer and phone versions both read this list, so they always match.
Each level is a little harder than the one before, and no two levels of a game are the same.
Run: python3 tools/make_levels.py && python3 tools/make_content_js.py
Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU AGPL v3 or later."""
import json, os

LEVELS = 40
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
path = os.path.join(root, "data", "content.json")
with open(path, encoding="utf-8") as f:
    content = json.load(f)


def letters(lens):
    if len(lens) == 1:
        return f"{lens[0]} letters"
    return f"{lens[0]} and {lens[1]} letters"


def pairs():
    # 2 to 21 pairs of cards; on every second level the cards turn back faster
    out = []
    for i in range(LEVELS):
        cards = 4 + 2 * (i // 2)
        quick = i % 2 == 1
        out.append({"cards": cards, "quick": quick,
                    "name": f"{cards} cards" + (", cards turn back faster" if quick else "")})
    return out


def decorate():
    # 1 to 6 decorations; first cupcakes and cookies only, then cakes and pies too;
    # then the colors count, then where each decoration goes counts; 2 to 6 customers
    blocks = [(1, False, False, True), (2, False, False, True), (2, True, False, False), (3, True, False, False),
              (3, True, True, False), (4, True, True, False), (5, True, True, False), (6, True, True, False)]
    out = []
    for items, colors, spots, small in blocks:
        for c in range(2, 7):
            name = f"{c} customers, {items} decoration{'s' if items > 1 else ''} each"
            name += ", cupcakes and cookies" if small else ", all desserts"
            name += ", colors count" if colors else ""
            name += ", places count" if spots else ""
            out.append({"customers": c, "items": items, "colors": colors, "spots": spots,
                        "desserts": ["cupcake", "cookie"] if small else ["cupcake", "cookie", "cake", "pie"],
                        "name": name})
    return out


def cakes():
    # 2 to 5 parts of the cake; first fewer choices, then all choices; 3 to 7 orders
    out = []
    for parts in (2, 3, 4, 5):
        for small in (True, False):
            for orders in range(3, 8):
                out.append({"orders": orders, "parts": parts, "small": small,
                            "name": f"{orders} orders, {parts} things to choose"
                                    + (", fewer choices" if small else ", all choices")})
    return out


def trivia():
    # easy, medium, then hard questions; more questions in each round
    out = []
    for tier, count in (("easy", 13), ("medium", 14), ("hard", 13)):
        for j in range(count):
            q = 4 + j
            out.append({"questions": q, "tier": tier, "name": f"{q} {tier} questions"})
    return out


WORD_BLOCKS = [[4], [4, 5], [5], [5, 6], [6], [6, 7], [7], [7, 8], [8], [8, 9]]


def words(counts):
    out = []
    for lens in WORD_BLOCKS:
        for w in counts:
            out.append({"words": w, "lengths": lens, "name": f"{w} words of {letters(lens)}"})
    return out


def anagrams():
    # groups in content["anagrams"]: 3, 4, 5, 6, then 7 and 8 letter words
    names = ["3", "4", "5", "6", "7 or 8"]
    blocks = [[0], [0, 1], [1], [1, 2], [2], [2, 3], [3], [3, 4], [4], [0, 1, 2, 3, 4]]
    out = []
    for groups in blocks:
        if len(groups) == 5:
            size = "3 to 8 letters, all mixed"
        elif len(groups) == 2:
            size = f"{names[groups[0]]} and {names[groups[1]]} letters"
        else:
            size = f"{names[groups[0]]} letters"
        for w in (3, 4, 5, 6):
            out.append({"words": w, "groups": groups, "name": f"{w} words of {size}"})
    return out


def dressup():
    # 2 to 5 pieces of the outfit, then all 5 and a favorite color; 2 to 9 customers
    out = []
    for parts in (2, 3, 4, 5, 6):
        for c in range(2, 10):
            things = f"{min(parts, 5)} things to choose" + (", with favorite colors" if parts == 6 else "")
            out.append({"customers": c, "parts": parts, "name": f"{c} customers, {things}"})
    return out


levels = {"pairs": pairs(), "decorate": decorate(), "cakes": cakes(), "trivia": trivia(),
          "scramble": words((3, 4, 5, 6)), "anagrams": anagrams(),
          "hangman": words((2, 3, 4, 5)), "dressup": dressup()}
for game, lv in levels.items():
    names = [l["name"] for l in lv]
    assert len(lv) == LEVELS, (game, len(lv))
    assert len(set(names)) == LEVELS, (game, "two levels are the same")
# Keep the hand-made layout of the rest of the file: only the "levels" part at the end is written here.
with open(path, encoding="utf-8") as f:
    text = f.read()
cut = text.find(',\n "levels": {')
text = (text[:cut] if cut >= 0 else text.rstrip().rstrip("}").rstrip()) + ',\n "levels": {\n'
text += ",\n".join(f'  "{game}": [\n' + ",\n".join("   " + json.dumps(l, ensure_ascii=False) for l in lv) + "\n  ]"
                   for game, lv in levels.items())
text += "\n }\n}\n"
assert json.loads(text)["levels"] == levels and json.loads(text)["trivia"] == content["trivia"]
with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Wrote 40 levels for", ", ".join(levels))
