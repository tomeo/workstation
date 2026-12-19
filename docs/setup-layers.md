# Setup sequence

On Windows and Mac, explicit apply runs the complete workstation setup and then
ws-dev-env. There is no overlap filtering or ws-dev-env selection switch.
All native program definitions, Brewfiles and Windows package scripts remain.
Each installer handles programs that are already installed through its normal
checks; workstation does not decide which overlapping packages to omit.

```bash
bash bootstrap.sh                         # Preview
bash bootstrap.sh --apply --apps --dev    # Workstation, then ws-dev-env
```

```powershell
./bootstrap.ps1          # Preview
./bootstrap.ps1 -Apply   # Workstation, then ws-dev-env
```

Mac's --apps/--dev flags still select workstation's optional groups. They do not
suppress the final ws-dev-env run, which supplies its own shared package list,
repositories, instructions and skills. VS Code and personal Claude configuration
retain their existing workstation steps. Workstation's full package definitions
are not transferred to ws-dev-env or replaced with a filtered alternative.

## Shared source and access

`catalog/layers.json` pins the reviewed SSH source revision. Apply requires
existing GitHub CLI/SSH authentication and access to the private ws-dev-env repo.
The supported integration entry point runs its shared setup without opening an
authentication flow, changing credential helpers or loading a saved personal layer.

The source checkout defaults to ~/code/wesports/ws-dev-env. Existing repository
roots are respected; fresh roots use ~/code/wesports. Dirty, divergent, mismatched
or newer source checkouts stop rather than being reset or moved. Clean older
sources can only fast-forward to the reviewed revision.

Preview describes both runs without cloning, fetching, authenticating, invoking
upstream preview scripts or installing anything. A failed ws-dev-env run is
reported as failure; earlier workstation changes are not rolled back.

## Separate private configuration

Private Workbench remains a separate explicit choice via --with-workbench on Mac
or -WithWorkbench on Windows. If selected, it runs after both main setups with
conflict preservation and backups, without --replace. Private files, credentials,
TODOs and queues are not copied into this public repo.

Legacy Herdr application configuration remains outside automatic setup pending
its separate obsolete-integration review. Its files remain in the repository.

Tests use disposable homes and fake installers to verify full provider execution,
workstation-before-ws-dev-env ordering and failure reporting on Windows/Mac.
No live-user setup runs in development/CI. Real installation, authentication,
application behavior and instruction loading still require target-machine checks.
