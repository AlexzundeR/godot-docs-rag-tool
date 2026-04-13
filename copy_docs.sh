#!/bin/bash
# Copy godot docs to data directory
echo "Copying godot docs..."
mkdir -p data/docs
cp -r /c/projects/godot/docs/* data/docs/ 2>/dev/null || cp -r C:/projects/godot/docs/* data/docs/
echo "Done. $(ls data/docs | wc -l) directories copied"