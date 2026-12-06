# Purple Desserts
Blind-accessible GTK3 games hub for Sona Lennox (Nix): Purple Desserts Pairs, Purple Desserts Shop, Comfy Cakes, with sound effects.

Build and run: `nix-build && ./result/bin/purple-desserts`
Keys: 1/2/3 pick a game, Alt+M menu, Alt+N new game, Esc back to menu. Every control is labelled for Orca.

## Android

The Android app is in `mobile/`. Build it with `cd mobile/android && nix-shell sdk.nix --run ./build.sh`.
Keep `mobile/android/release.keystore` and its password file safe. They are not in git, and updates must be signed with the same key.

## License

Purple Desserts is free software under the GNU Affero General Public License, version 3 or later (AGPL-3.0). See `LICENSE`.
