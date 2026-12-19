# Optional private Workbench

Workstation installs its own programs, OS settings and portable configuration.
It does not invoke or depend on an external work-environment repository.

Private Workbench is independent and runs only when explicitly selected:

```bash
bash bootstrap.sh --apply --with-workbench
```

```powershell
./bootstrap.ps1 -Apply -WithWorkbench
```

`catalog/workbench.json` pins the reviewed private source and SSH remote.
The selected option requires GitHub/SSH authentication and repository access.
Default setup has no dependency on this private source. Preview writes nothing
and does not clone, fetch, authenticate or execute the private installer.

The checkout defaults to `~/code/workbench`. A clean older checkout can only
fast-forward to the reviewed revision. Dirty, divergent, mismatched or newer
sources stop rather than being reset or moved. The installer uses its normal
`apply` conflict checks without `--replace`; existing local edits remain protected.

Private instructions, credentials, TODOs and queues are not copied into this
public repository. Workbench does not migrate every dependency, helper or skill.
Actual private setup, authentication and instruction loading still need validation
on the target machine. Tests use disposable homes and fake Git/installer adapters.
