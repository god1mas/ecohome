# Phase 2.10 — GitHub release preparation

The `develop/v2.0` branch contains phase commits 2.02–2.09 and draft release/PR notes. Stable v1 tags were inspected without modification: `v1.0.0` points to `ecfc5f681ca69c4c3e2bc59d5fb5ddbd76bfbb74`; `v1.0.0-mvp` points to `a61ca043cd32c56274e8ca0d8343cc0646bd74a3`. The Git-eligible secret scan found zero findings; private credential files, generated runtime data/model, dependencies and build artifacts remain ignored. No new package lock or Python lock changes occurred.

The first fast-forward push to `origin/develop/v2.0` succeeded (`ecfc5f6..bc5abab`) without force. The final documentation update is pushed separately and verified against remote HEAD. **No merge to main and no stable v2 tag**: live broker ACL and private Wokwi v2 checks are outstanding, and the user requested approval before final release. The source branch is reviewable but release readiness is blocked.
