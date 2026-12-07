# StatExplore 1.4.0-alpha.6 — safe install, upgrade and rollback on an existing computer

This guide is for testing alpha.6 on a computer that already has StatExplore (1.3.6 or an earlier alpha) and real
projects. It follows directive §6: use isolated profiles and copied projects, and never overwrite working data.

## Where StatExplore keeps things

| What | Normal location | With `--profile <dir>` |
|---|---|---|
| Program, Python runtime, R, R library | install folder (default `C:\Program Files\StatExplore`) or the portable folder | unchanged |
| Settings (window layout, recent files, favourites, pinned variables) | registry `HKCU\Software\StatExplore\StatExplore` | `<dir>\settings.ini` |
| Autosave / recovery copies | `%LOCALAPPDATA%\StatExplore\...` | `<dir>\recovery` |
| R Console import snapshots | `%LOCALAPPDATA%\StatExplore\snapshots` | `<dir>\snapshots` |
| Packages you install from the R Console | `%LOCALAPPDATA%\StatExplore\R\<version>\user-library` | under `<dir>` |
| Log | default log location | `<dir>\statexplore.log` |
| Your projects (`.sxp`) and data | wherever you saved them | unchanged; never moved or rewritten by an upgrade |

`STATEXPLORE_PROFILE_DIR=<dir>` has the same effect as `--profile <dir>`. Explicit `STATEXPLORE_RECOVERY_DIR` and
`STATEXPLORE_USER_LIB_ROOT` still take precedence. A missing profile folder is refused (exit code 2), not created.

## Step 1 — trial alongside the installed version (recommended first)

1. Extract `StatExplore-1.4.0-alpha.6-portable.zip` into a new folder, e.g. `D:\SX\alpha6`. Keep the path short: the
   export guard refuses destinations whose full paths would exceed the Windows path limit (see EXT-A5-06 in the
   release notes).
2. Create an empty profile folder, e.g. `D:\SX\profile-alpha6`.
3. COPY the projects you want to test into e.g. `D:\SX\projects-copy` (copy, do not move).
4. Start `D:\SX\alpha6\StatExplore.exe --profile D:\SX\profile-alpha6` (a shortcut with this target is easiest).
5. Open the copied projects. Saving writes only the copies; your installed version's settings and recovery folder are
   not touched.

Projects saved by alpha.6 may contain records newer versions read and older versions do not (for example typed
schema 0.10). Keep the originals for use with the older version.

## Step 2 — installed upgrade

1. Close StatExplore. Back up:
   - your project folders (copy them);
   - settings: `reg export "HKCU\Software\StatExplore" "%USERPROFILE%\Desktop\statexplore-settings.reg"`.
2. Keep the Setup of the version you are upgrading from (e.g. `StatExplore-1.3.6-Setup.exe`) for rollback.
3. Run `StatExplore-1.4.0-alpha.6-Setup.exe` into the same folder. From alpha.6, Setup first removes the old bundled
   `_internal`, `R` and `rlib` folders, so no files of the earlier version remain (the testing adapter's runtime
   inventory checks the installed files exactly). Nothing outside the install folder is removed.
4. Start StatExplore normally (no profile): it uses your existing settings.

## Rollback

1. Close StatExplore.
2. Run the earlier Setup into the same folder. (Setups before alpha.6 do not clear old files first; for a clean
   rollback, uninstall alpha.6 via Windows Settings > Apps first, then install the earlier version.)
3. If the earlier version misbehaves with settings written by alpha.6, restore them:
   `reg import "%USERPROFILE%\Desktop\statexplore-settings.reg"`.
4. Use your original (not alpha.6-saved) project copies with the earlier version.

The portable trial folder and its profile folder can simply be deleted.
