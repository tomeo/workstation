# Private Workbench

Workstation installs its own programs, OS settings and portable configuration.
Both bootstraps then always install the private
[Workbench](https://github.com/tomeo/workbench) configuration as the last step:

```bash
bash bootstrap.sh
```

```powershell
./bootstrap.ps1
```

The old `--with-workbench` and `-WithWorkbench` options are still accepted and
change nothing.

`catalog/workbench.json` pins the reviewed private revision. The checkout is
`~/code/tomeo/workbench`, beside this repository. Workbench is cloned and
fetched over HTTPS with the GitHub CLI's sign-in, so no SSH key is needed; an
existing checkout with an SSH origin for the same repository is reused. Without
`gh` sign-in or repository access, setup prints a warning with sign-in
instructions, skips Workbench and finishes. Sign in with `gh auth login` and run
setup again. Preview writes nothing and does not clone, fetch, authenticate or
execute the private installer.

A clean older checkout can only fast-forward to the reviewed revision. Dirty,
divergent, mismatched or newer sources stop rather than being reset or moved.
The installer uses its normal `apply` conflict checks without `--replace`;
existing local edits remain protected, and a conflict fails the last setup step.

Private instructions, credentials, TODOs and queues are not copied into this
public repository. Workbench does not migrate every dependency, helper or skill.
Tests use disposable homes and fake Git/installer adapters.
