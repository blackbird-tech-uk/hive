# UK pilot testing checklist

Pending physical verification after return to the UK. Do not install the provisioning branch as-is. Integrate enrolment recovery and background API fixes, reconcile migrations, verify CI and preserve signing identity and existing enrolment first.

- [ ] Detect configured Android device name on LB164; confirm LB asset format and manual fallback.
- [ ] QR enrolment on spare scanner; preserve existing device history.
- [ ] Verify remote keyboard disable and restore, including background operation.
- [ ] Launch Unitech Software Update and Shield from HIVE; verify actual app permissions.
- [ ] Verify firmware and security patch reporting.
- [ ] Test organization-scoped App Library approvals, permission denial and downgrade protection.
- [ ] Detect missing, disabled, outdated and stale app inventory.
- [ ] Verify automatic post-enrolment inventory and compliance checks once implemented.
- [ ] Test Wi-Fi reconnection, reboot and overnight stability.
- [ ] Test bulk event assignment and scanner inspections once integrated.
- [ ] Verify active-event maintenance restrictions before any automated installation.

Start with LB164 and a spare scanner, then a controlled 5–10 device UK pilot. No production rollout until release gates pass.
