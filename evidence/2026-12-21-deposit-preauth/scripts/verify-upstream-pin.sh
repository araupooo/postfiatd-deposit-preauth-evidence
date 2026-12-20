#!/usr/bin/env bash
# Fetch postfiatd at the pinned commit and verify HEAD + cited lines.
set -euo pipefail
PIN=0085a1ff885d6a446369cf73a4430f75af22be55
WORK="$(mktemp -d)"
echo "+ git init $WORK && cd $WORK"
git init -q "$WORK" && cd "$WORK"
echo "+ git remote add origin https://github.com/postfiatorg/postfiatd.git"
git remote add origin https://github.com/postfiatorg/postfiatd.git
echo "+ git fetch --depth 1 origin $PIN"
git fetch -q --depth 1 origin "$PIN"
echo "+ git checkout FETCH_HEAD"
git checkout -q FETCH_HEAD
echo "+ git rev-parse HEAD"
HEAD_SHA="$(git rev-parse HEAD)"
echo "$HEAD_SHA"
test "$HEAD_SHA" = "$PIN"
echo "PIN VERIFIED: HEAD == $PIN"
echo "+ grep -n temCANNOT_PREAUTH_SELF src/xrpld/app/tx/detail/DepositPreauth.cpp"
grep -n "temCANNOT_PREAUTH_SELF" src/xrpld/app/tx/detail/DepositPreauth.cpp
echo "+ grep -n tecDUPLICATE src/xrpld/app/tx/detail/DepositPreauth.cpp"
grep -n "tecDUPLICATE" src/xrpld/app/tx/detail/DepositPreauth.cpp
echo "+ grep -n tecINSUFFICIENT_RESERVE src/xrpld/app/tx/detail/DepositPreauth.cpp"
grep -n "tecINSUFFICIENT_RESERVE" src/xrpld/app/tx/detail/DepositPreauth.cpp
echo "UPSTREAM PIN CHECK PASS"
