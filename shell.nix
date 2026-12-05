{ pkgs ? import <nixpkgs> {} }:
pkgs.mkShell {
  packages = [ (pkgs.python3.withPackages (p: [ p.pygobject3 ])) pkgs.gtk3 pkgs.gobject-introspection pkgs.pulseaudio ];
  shellHook = "export GI_TYPELIB_PATH=${pkgs.gtk3}/lib/girepository-1.0:$GI_TYPELIB_PATH";
}
