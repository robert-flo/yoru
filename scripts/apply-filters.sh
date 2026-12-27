#!/usr/bin/env bash
# Personal playlist filters for the 'personal' branch.
#
# This script is run by .github/workflows/refresh-epg.yml before rebuilding the EPG.
# Edit it to shape your own playlists (curated.m3u8 / curated_no_epg.m3u8).
# Keep it idempotent and safe to run on every scheduled refresh.
#
# Examples (uncomment/adapt):
#
# Remove adult channels (by group-title):
#   grep -v 'group-title="ADULT\|XXX\|Adult"' curated.m3u8 > curated.m3u8.tmp && mv curated.m3u8.tmp curated.m3u8
#
# Keep only specific languages/groups (example):
#   python3 scripts/filter_m3u.py --keep-group "Spanish" --in curated.m3u8 --out curated.m3u8
#
# For now this is a no-op so the kickoff stays identical to upstream.
set -euo pipefail
echo "No filters configured (kickoff)."
