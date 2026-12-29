#!/bin/sh
# Packs the current commit as stockmyfood.tar.gz, with the version (such as v1.0.0) inside.
set -eu
version="${1#v}"
git archive --prefix=stockmyfood/ --add-virtual-file="stockmyfood/VERSION:$version" --format=tar.gz \
    -o stockmyfood.tar.gz HEAD
