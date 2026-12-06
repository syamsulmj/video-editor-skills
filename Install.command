#!/usr/bin/env bash
cd "$(dirname "$0")" || exit
bash setup.sh
result=$?
read -r -p "Press Return to close" _
exit "$result"
