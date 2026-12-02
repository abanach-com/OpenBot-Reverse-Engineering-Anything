# AgentEnv Construction Playbook

## Select the export format

For a web fixture made entirely from synthetic data, use the saved-HAR export described in the environment skill. Inspect the generated manifest, coverage and file inventory, then test the agreed state transitions. [Web export](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments-quickstart.md).

For an original Linux desktop Notes fixture, use a configured Linux build host and an isolated desktop with no personal accounts. The upstream build computer captures the fixture's own UI. Mark the initial and saved states, retain the checkpoint evidence, and export only the measured fixture task to the assigned folder. Run the independent task check after a fresh start. Record the captured transition, the measured outcome and teardown status. When the host or reproducible fixture package is unavailable, label the local UI package and keep desktop AgentEnv export unverified. [Linux build computer](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/desktop-build-computer.md), [Desktop task capture and export](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/desktop-build-witness.md).

Use this runbook on [OpenBot](https://github.com/nightly-labs/openbot) channel tasks with [REA: Reverse Engineer Anything](https://github.com/morluto/rea).

1. Admit an authored fixture or an approved sanitized observation set with visible requirements. Define the allowed start states, actions, and outcomes before authoring.
2. When supported, inspect the `environment-manifest` and `environment-coverage` views of a retained synthetic capture. Use the report for fixture coverage planning. Keep observed host names, request bodies, and live target access outside the fixture.
3. Author local web or desktop UI assets, synthetic records, and explicit local state transitions. Use the fixture's own presentation. A test can act on its public UI controls and assert visible outcomes. Use local fixture state with no endpoint replay, account access, arbitrary script execution, or third-party application launch.
4. Package the authored assets, fixture manifest, reset instructions, and acceptance cases. Inspect the package contents for restricted data and external dependencies. Describe the format actually used, including any gap between a local fixture package and upstream AgentEnv support.
5. Give QA the frozen package digest and observable cases. Record both covered behavior and required behavior that lacks its own witness.

## Example check

The original Notes fixture opens with one synthetic row. Save changes the visible count to two. Reset restores one. A desktop fixture supports the same behavior in an independently authored layout.

## Upstream references

[REA agent environment format](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/agent-environments.md), [Offline environment views](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/guides/web/web-network-captures.md), [Captured desktop state](https://github.com/morluto/rea/blob/7616dea80244a2c195214764e7718466ecd2ecb5/docs/desktop-application-state.md).
