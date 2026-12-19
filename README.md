# Purple Desserts
Accessible games hub for blind and sighted players (GTK3 on Linux, plus an Android app): eight games with realistic sound effects: Purple Desserts Pairs, Purple Desserts Shop, Comfy Cakes, Purple Dress Up Boutique, Purple Trivia Party, Purple Word Scramble, Purple Hangman and Purple Anagrams.

Build and run: `nix-build && ./result/bin/purple-desserts`

## What's new in 2.2.0

- Every game now has 40 levels on Easy, Medium and Hard. Each level is a little harder than the one before, and no two levels are the same. Win a level to unlock the next one. Players keep the levels they already unlocked.
  - Pairs: 4 to 42 cards; on every second level the cards turn back faster.
  - Shop: 3 to 6 slots and 4 to 8 colors; easier levels give up to 2 extra guesses.
  - Comfy Cakes: 3 to 7 orders and 2 to 5 things to choose, first with fewer choices, then all of them.
  - Dress Up Boutique: 2 to 9 customers and 2 to 5 pieces, then favorite colors too.
  - Trivia Party: 4 to 16 questions, easy, then medium, then hard.
  - Word Scramble and Hangman: words of 4 letters, growing to 8 and 9 letters, more words as you go.
  - Anagrams: words of 3 letters, growing to 7 and 8 letters, and last all sizes mixed.
- Pairs has 9 more desserts.
- The levels are listed in `data/content.json`, made by `tools/make_levels.py`. The computer and phone versions use the same list.

## What's new in 2.1.0

- Five new games, each with Easy, Medium and Hard, saved progress and the scoreboard:
  - Purple Dress Up Boutique: customers say where they are going; choose each piece of the outfit, look in the mirror, then show the outfit. Later levels add more pieces and a favorite color.
  - Purple Trivia Party: multiple choice questions. Press Alt and the answer's number.
  - Purple Word Scramble: put the mixed up letters back into a word. Hints give a clue, then the first letters.
  - Purple Hangman: guess the hidden word one letter at a time, or type the whole word.
  - Purple Anagrams: make a new word from all the letters of the given word.
- New sounds: ding, buzz, hint chime, letter tiles, clothes rustle, camera and sparkle. Every sound is 24-bit, 48,000 Hz, stereo.
- The questions and words are in `data/content.json`. After changing it, run `python3 tools/make_content_js.py` to update the phone app.

## What's new in 2.0

- Sign in: type your name and an optional password, or create a new player. Each player's progress is saved on this computer (`~/.local/share/purple-desserts/players.json`). Passwords are stored only as a salted hash.
- Levels in every game (40 since 2.2.0). Win a level to unlock the next one.
- Easy, Medium or Hard for every game:
  - Pairs: Easy has no move limit; Medium gives 3 moves for each pair; Hard gives 2, and cards turn back faster. Levels have 8 to 24 cards.
  - Shop: Easy gives 12 guesses, Medium 10, Hard 8 and colors can repeat. Levels have 3 to 5 slots and 4 to 8 colors.
  - Comfy Cakes: Easy has no timer; Medium gives 90 seconds for each order; Hard gives 45 seconds and does not say what was wrong. Levels add more orders and more choices (icing, topping, layers).
- Scoreboard: the top 10 scores for each game, and your own progress for each difficulty.
- Realistic sounds: card swish, glass chimes, coins, cash register, whisk and oven bell, a ticking kitchen clock, doorbell, applause and a sad trombone. They are made by `tools/make_sounds.py` (no outside recordings), saved in `sounds/`.
- A clearer look for sighted players: large text, strong colors, colored cards (purple face down, white face up, green matched) and a thick orange focus outline.

## Keys

- Sign-in page: Alt+N name, Alt+P password, Enter or Alt+S sign in, Alt+C create a new player.
- Main menu: 1 to 8 pick a game, S scoreboard, O sign out, Q quit, Alt+E sound effects on or off.
- Before a game: arrow keys choose Easy, Medium or Hard, Alt+L level, Alt+S start.
- In a game: Alt+M menu, Alt+N new game, Alt+X next level, Escape back to the menu.
- Trivia Party: Alt+1 to Alt+4 answer, Alt+R repeat the question.
- Word Scramble and Anagrams: type the word and press Enter, Alt+H hint, Alt+L hear the letters, Alt+K skip, Alt+R repeat.
- Hangman: type a letter or the whole word and press Enter, Alt+R the word so far.
- Dress Up Boutique: Tab through the outfit pieces, Alt+L look in the mirror, Alt+W show the outfit, Alt+R repeat the customer.
- Comfy Cakes: Alt+F flavor, Alt+S shape, Alt+I icing, Alt+T topping, Alt+Y layers, Alt+B bake, Alt+O repeat the order and time left.

Every control is labelled for Orca, and game messages are announced.

## Android

The Android app is in `mobile/`. It has the same games, levels, difficulties, sign-in, scoreboard and sounds. Build it with `cd mobile/android && nix-shell sdk.nix --run ./build.sh`.
Keep `mobile/android/release.keystore` and its password file safe. They are not in git, and updates must be signed with the same key.

## License

Purple Desserts is free software under the GNU Affero General Public License, version 3 or later (AGPL-3.0). See `LICENSE`.
