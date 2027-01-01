#!/bin/sh
# Starts a miner of Last Ping in a console, for example on a rented computer without a screen:
#
#   curl -fsSL https://lastping.org/mine.sh | sh -s -- [KEY] [--learn WAY] [--threads N] [--name NAME]
#
# KEY is the key of a miner that you already have. Without one you get a new miner. The same line again shows it once more, and --stop stops it.
# Everything goes into the folder ~/.last-ping, or into the one that you choose with --home FOLDER, and nothing else is touched. It needs curl, tar
# and about 300 MB on the disk, and it fetches Node.js for itself if there is none.
set -eu

main() {
  site=${LAST_PING_SITE:-https://lastping.org}
  home=${LAST_PING_HOME:-${HOME:-/root}/.last-ping} before=
  for word; do
    [ "$before" != --home ] || home=$word
    case $word in --home=*) home=${word#--home=} ;; esac
    before=$word
  done
  mkdir -p "$home" && [ -w "$home" ] || stop "Nothing can be written into the folder $home. Choose another one with --home FOLDER."
  command -v tar > /dev/null || stop "This needs the program tar. Install it and start again."
  node=$(command -v node || true)
  if [ -z "$node" ] || ! new_enough "$node"; then
    node=$home/node/bin/node
    [ -x "$node" ] && new_enough "$node" || fetch_node
  fi
  # a miner that is at work keeps the program that it began with
  if ! { [ -d "$home/program" ] && [ -f "$home/pid" ] && kill -0 "$(cat "$home/pid")" 2> /dev/null; }; then
    curl -fsSL "$site/mine.tgz" -o "$home/program.tgz" || stop "The program could not be fetched from $site. Is this computer online?"
    unpack "$home/program.tgz" "$home/program" 0
  else
    for new in learn say; do
      grep -q "$new: {" "$home/program/mine/cli.mjs" && continue
      case " $* " in *" --$new"*) stop "This miner is already at work with an older program that does not know --$new. Stop it first with --stop, then start it again." ;; esac
    done
  fi
  exec "$node" "$home/program/mine/cli.mjs" --home "$home" "$@" < /dev/null
}

# unpack FILE FOLDER OUTER: without so many of the outer folders in the file. First beside the old folder, so that half a download never takes its place.
unpack() {
  rm -rf "$2.new" && mkdir -p "$2.new"
  tar -xozf "$1" -C "$2.new" --strip-components "$3" || stop "A download could not be unpacked, the reason stands above. This needs about 300 MB on the disk."
  rm -rf "$2" "$1" && mv "$2.new" "$2"
}

new_enough() { "$1" -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 22 || a === 22 && b >= 12 ? 0 : 1)' 2> /dev/null; }

fetch_node() {
  version=v24.24.0
  case "$(uname -s) $(uname -m)" in
    "Linux x86_64")               build=linux-x64    sum=dde10a3a9dc4b3a942ecd0aef322dd9ed3ad869eebe7988cfba8101efd6ea937 ;;
    "Linux aarch64")              build=linux-arm64  sum=b6f6681e3560e4d61ffbcd6686e25640624276f4b6b28015647bbeee0fb9a5a8 ;;
    "Darwin arm64")               build=darwin-arm64 sum=a729e07b7a04780eaf657544ab0a6d6c25a64a06f835cbc4caf50d9fe4126e14 ;;
    "Darwin x86_64")              build=darwin-x64   sum=584e8ea7a28ae61bd74d550c23883026b6febf7c0def35588a0ff62128875272 ;;
    *) stop "There is no ready-made Node.js for this computer. Install Node.js 22.12 or newer and start again." ;;
  esac
  echo "Fetching Node.js $version from nodejs.org, about 60 MB…"
  curl -fL --progress-bar "https://nodejs.org/dist/$version/node-$version-$build.tar.gz" -o "$home/node.tgz" || stop "Node.js could not be fetched from nodejs.org. Is this computer online?"
  [ "$( (sha256sum "$home/node.tgz" 2> /dev/null || shasum -a 256 "$home/node.tgz") | cut -d ' ' -f 1)" = "$sum" ] || stop "Node.js did not arrive as it should. Start again."
  unpack "$home/node.tgz" "$home/node" 1
  "$node" --version > /dev/null || stop "The Node.js from nodejs.org does not run on this computer. Install Node.js 22.12 or newer and start again."
}

stop() { echo "$1" >&2; exit 1; }

main "$@"                                                                # at the very end, so that half a download does nothing
