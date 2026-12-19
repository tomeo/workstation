# Explicitly selected private setup; never part of the default installation.
python "$PSScriptRoot/../../shared/workbench.py" apply
if ($LASTEXITCODE -ne 0) { throw 'Private Workbench setup failed' }
