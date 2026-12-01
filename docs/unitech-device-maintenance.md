# Unitech device maintenance

## Reference device: LB164 (EA660, Android 13)

Observed 2026-12-01:
- Firmware: AURORA_MR7_V01.00_20260317_user
- Security patch: 2026-02-05
- Software Update: com.unitech.usus (launcher verified using ADB)
- Shield: com.unitech.genericupdate/.UpdateMainActivity (explicit activity verified using ADB)
- StageGO: com.unitech.stagego2, version 2.4.0.2

Software Update reported seven available updates: AppCtrlService, dmservice, Enterprise Keyboard, Logger, MoboLink, selfupdate and StageGO. Five optional new apps were also offered. Do not install optional apps automatically.

## Agent implementation

Expose maintenance actions from the foreground HIVE UI. Use the fixed vendor package/activity identifiers, declare package visibility where required, catch ActivityNotFoundException and SecurityException, and display a useful error if unavailable. ADB launch success does not establish ordinary app launch permission. Test both actions on LB164.

Report Build.DISPLAY and Build.VERSION.SECURITY_PATCH through a versioned authenticated heartbeat contract. Preserve enrolment and existing inventory. Show installed values separately from approved or vendor-published target versions; do not infer update availability from age alone.

## Update workflow

Use exact package matching and numeric version codes against an explicitly approved profile. Keep unknown and stale inventory distinct from compliant. Investigate documented vendor update APIs before attempting automatic update detection or installation. Do not scrape protected screens or bypass installation consent.

Use approved signed artifacts, verify package identity and signing compatibility, and verify installed versions after updates. Never downgrade automatically. Separate application updates from firmware updates. Require explicit maintenance approval for firmware and reboot operations. Block automated updates during active event assignments; unknown assignment state must fail closed. Stage updates on a test scanner before fleet rollout.

## Acceptance checks

- HIVE opens both vendor utilities from foreground on LB164.
- Missing utilities produce a clear unsupported message.
- Firmware and patch values match Android settings.
- Existing device identity and credentials survive agent upgrades.
- No automatic update or optional app installation occurs during discovery.
- Update availability and completion are only reported when verified.
- No production deployment until review and tests pass.
