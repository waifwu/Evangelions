# Shared paths for the build scripts.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FRAMEWORK="$ROOT/PSPRecomp"
BUILD="$ROOT/build"
TOOLS_BUILD="$BUILD/tools"
EMSDK="$ROOT/tools/emsdk"

# Packs the big files of a built page: compress_page <page directory>
# serve.py sends the .gz copy unless the file itself is newer.
compress_page() {
  local file packer=gzip
  if command -v pigz > /dev/null; then packer=pigz; fi
  for file in "$1"/index.wasm "$1"/index.data "$1"/index.js "$1"/hd/index.bin "$1"/hd/index.spanish.bin "$1"/EBOOT.JA.BIN "$1"/japanese.manifest "$1"/EBOOT.ES.BIN "$1"/spanish.manifest; do
    if [ -f "$file" ] && [ ! "$file.gz" -nt "$file" ]; then
      # Under another name first: a server may be sending the old copy, or find this one half written.
      "$packer" -c -6 "$file" > "$file.gz.new"
      mv "$file.gz.new" "$file.gz"
    fi
  done
}
