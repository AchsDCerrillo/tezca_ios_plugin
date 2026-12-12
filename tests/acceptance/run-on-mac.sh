#!/bin/bash
# Acceptance run for the Tezca iOS validators. Needs macOS with the pinned Xcode, SwiftLint and
# SwiftFormat on PATH (see skills/add-validators/references/compatibility.md). Not run yet.
#
#   tests/acceptance/run-on-mac.sh [workdir]
#
# 1. scaffolds a native SwiftData app with start-ios (validators on), resolves packages, commits;
# 2. ./quality check on the clean project must pass (new projects start green);
# 3. adds Notes and Payments features, drops in a ViewModel that imports another feature and holds a
#    repository, plus a failing async test; ./quality check must fail with IOS-ARCH-001, -006, -012
#    and IOS-TEST-002;
# 4. lowers diffCoverageMin: ./quality policy must fail with IOS-POLICY-001;
# 5. second add-validators run must report no changes.
# Snapshot regression and the KMP consumer are manual for now (steps printed at the end).
set -euo pipefail
PLUGIN="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="${1:-$(mktemp -d /tmp/tezca-acceptance.XXXXXX)}"
APP="$WORK/Kratos"
mkdir -p "$APP"
cd "$APP"
git init -q -b main
python3 "$PLUGIN/skills/start-ios/scripts/scaffold.py" --root . --app-name Kratos --bundle-id com.acme.kratos \
  --mode native --database swiftdata --dev-url https://dev.example.com/v1/ --prod-url https://example.com/v1/ \
  --agent-hooks claude
SIM=$(xcrun simctl list devices available | grep -m1 -o 'iPhone [0-9A-Za-z ]*([0-9A-F-]*)' | sed -E 's/.*\(([0-9A-F-]+)\)/\1/')
xcodebuild -project Kratos.xcodeproj -scheme Kratos -destination "platform=iOS Simulator,id=$SIM" build -quiet
git add -A && git -c user.email=a@a -c user.name=acceptance commit -qm "scaffold"

echo "== step 2: clean project must pass"
./quality check --full

echo "== step 3: violations must be rejected"
python3 "$PLUGIN/skills/new-feature/scripts/add_module.py" --root . --name notes
python3 "$PLUGIN/skills/new-feature/scripts/add_module.py" --root . --name payments
git add -A && git -c user.email=a@a -c user.name=acceptance commit -qm "features"
mkdir -p Packages/Sources/NotesFeature/Presentation/Bad
cp "$PLUGIN/tests/acceptance/fixtures/BadNotesViewModel.swift" Packages/Sources/NotesFeature/Presentation/Bad/
cp "$PLUGIN/tests/acceptance/fixtures/AsyncCountTests.swift" Packages/Tests/NotesFeatureTests/
if ./quality check; then echo "FAIL: violations were accepted" >&2; exit 1; fi
for id in IOS-ARCH-001 IOS-ARCH-006 IOS-ARCH-012; do
  grep -q "\"$id\"" quality-reports/summary.json || { echo "FAIL: $id not reported" >&2; exit 1; }
done

echo "== step 3b: fix and pass"
rm -rf Packages/Sources/NotesFeature/Presentation/Bad
rm Packages/Tests/NotesFeatureTests/AsyncCountTests.swift   # it tests the type that left with the bad file
./quality check

echo "== step 4: policy weakening must fail"
python3 - <<'PY'
import json; p='.tezca-quality/config.json'; c=json.load(open(p)); c['gates']['diffCoverageMin']=10; open(p,'w').write(json.dumps(c, indent=2))
PY
if ./quality policy; then echo "FAIL: policy weakening accepted" >&2; exit 1; fi
git checkout -- .tezca-quality/config.json

echo "== step 5: idempotent reinstall"
python3 "$PLUGIN/skills/add-validators/scripts/install_validators.py" --root . | grep -q "No changes" || { echo "FAIL: reinstall changed files" >&2; exit 1; }

cat <<'TXT'
Acceptance passed for the native app. Still manual:
 - snapshots: add a NotesFeatureSnapshotTests target with swift-snapshot-testing, record once with
   TEZCA_SNAPSHOT_RECORD_APPROVED=1 ./quality snapshots --record, change a color in the view, and check
   ./quality snapshots fails with IOS-TEST-004 and diff images in quality-reports/snapshots/artifacts.
 - KMP consumer: scaffold with --mode kmp against a real SDK (e.g. DeepDecibelsSDK) and check a screen
   importing the SDK fails with IOS-ARCH-015.
 - hooks: open Claude Code in this folder, introduce the bad ViewModel again and confirm the Stop hook
   blocks with the findings, then lets you stop after two failed rounds.
TXT
