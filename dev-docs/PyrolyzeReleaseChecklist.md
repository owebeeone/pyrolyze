# Pyrolyze pre-release checklist

- [ ] Confirm the release scope. Record supported Python versions, platforms,
  and GUI backends. If AppKit is included, pass its
  [first packaged milestone gate](AppKitNativeBackendPlan.md#a6-distribution-and-first-milestone-acceptance).
  For DearPyGui, review the [backlog](PyrolyzeDearPyGuiTodos.md) and agree
  which items must be fixed before release. Document any deferred limitations.
- [ ] Build the wheel and source distribution. Install each in a fresh
  environment using the intended release index. Verify that the dependencies
  in [pyproject.toml](../pyproject.toml) resolve without local editable
  checkouts or manually installed candidate wheels.
- [ ] Run the regression suite across the agreed support matrix. From the
  installed package, smoke-test compilation, the import hook, and a minimal
  example for each supported backend. Record the results and explain skips.
  The [developer docs](README.md#sentinel-dependency-migration) record prior
  macOS verification with candidate dependency wheels.
- [ ] Set the release version, update the [README](../README.md) with the
  agreed support and install instructions, and write release notes. Rebuild
  and repeat the artifact checks against the final version.
- [ ] Publish the verified artifacts to the intended release index and confirm
  that the released version installs from that index in a fresh environment.
