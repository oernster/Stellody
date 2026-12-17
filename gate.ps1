# Every check, run against the project's own virtual environment.
#
# It exists because the environment the checks ran in drifted from the one the
# application runs in, with nothing noticing. PyAV was installed into the system
# Python while `python main.py` used the venv, so the whole suite reported green
# while M4A could not be played at all: the gate was testing a machine nobody
# was using. Naming the interpreter here is what stops the two coming apart.
#
# Each step reads its own exit code rather than its output. A coverage-gated
# pytest can end on a line saying every test passed while the coverage floor
# fails the run: measured 2026-12-17, "1232 passed" with exit code 1.

$ErrorActionPreference = "Stop"
$env:QT_QPA_PLATFORM = "offscreen"

$python = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "No virtual environment at $python. Create one, then: venv\Scripts\python.exe -m pip install -r requirements-dev.txt" }

Write-Output "Running the gate with $python"

& $python -m black --check .
if ($LASTEXITCODE -ne 0) { throw "black would reformat files" }

& $python -m flake8
if ($LASTEXITCODE -ne 0) { throw "flake8 found problems" }

& $python -m ruff check .
if ($LASTEXITCODE -ne 0) { throw "ruff found problems" }

# One worker per core the machine has, counted at run time: measured
# 2026-12-08 on 24 cores, 83 seconds against fourteen minutes in one process.
# Coverage is gathered from every worker and the floor applies to the whole.
& $python -m pytest tests -n auto
if ($LASTEXITCODE -ne 0) { throw "the test suite failed" }

Write-Output "Gate green."
