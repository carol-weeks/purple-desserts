{ pkgs ? import <nixpkgs> {} }:
pkgs.python3Packages.buildPythonApplication {
  pname = "purple-desserts";
  version = "1.2";
  format = "other";
  src = ./.;
  nativeBuildInputs = [ pkgs.wrapGAppsHook3 pkgs.gobject-introspection ];
  buildInputs = [ pkgs.gtk3 pkgs.glib pkgs.at-spi2-core ];
  propagatedBuildInputs = [ pkgs.python3Packages.pygobject3 ];
  dontBuild = true;
  dontWrapGApps = true;
  installPhase = "install -Dm755 purple_desserts.py $out/bin/purple-desserts";
  preFixup = ''
    makeWrapperArgs+=("''${gappsWrapperArgs[@]}" --prefix PATH : ${pkgs.lib.makeBinPath [ pkgs.pulseaudio pkgs.alsa-utils ]})
  '';
  meta.description = "Purple Desserts Pairs, Purple Desserts Shop and Comfy Cakes: blind-accessible GTK3 games hub";
}
