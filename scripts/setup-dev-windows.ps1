# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
<#
.SYNOPSIS
    Prepares a Windows developer environment for jura_bot on a chosen drive.

.DESCRIPTION
    Creates the folders and sets USER environment variables so that Ollama models,
    the uv cache and Python installs, Hugging Face downloads, pre-commit hooks and the
    jura_bot data directory live under -Root (for example D:\) instead of C:.
    Adds Ollama and Tesseract to the user PATH if they are installed under -Root\Programs.

    Safe by design:
      * needs no administrator rights; changes only the current user's variables;
      * idempotent: running it again changes nothing;
      * never replaces PATH, only appends missing entries (no duplicates);
      * never overwrites a variable that already has a different value (use -Force);
      * -WhatIf shows what would happen without changing anything;
      * -Undo removes exactly what this script set.

    It does not download or run installers. Install Ollama and Tesseract first; see
    docs/development/setup.md.

.EXAMPLE
    .\scripts\setup-dev-windows.ps1 -WhatIf          # dry run
.EXAMPLE
    .\scripts\setup-dev-windows.ps1                  # use D:\
.EXAMPLE
    .\scripts\setup-dev-windows.ps1 -Root E:\ -ClaudeCode
.EXAMPLE
    .\scripts\setup-dev-windows.ps1 -Undo
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    # Drive or folder that receives tools, models and caches.
    [string]$Root = 'D:\',
    # Also move the Claude Code temporary folder (CLAUDE_CODE_TMPDIR).
    [switch]$ClaudeCode,
    # Overwrite variables that already point somewhere else.
    [switch]$Force,
    # Remove the variables and PATH entries this script sets.
    [switch]$Undo
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([Environment]::OSVersion.Platform -ne 'Win32NT') {
    throw 'This script is for Windows. On Linux and macOS see docs/development/setup.md.'
}

$Root = $Root.TrimEnd('\') + '\'

$variables = [ordered]@{
    OLLAMA_MODELS         = Join-Path $Root 'ollama\models'
    UV_CACHE_DIR          = Join-Path $Root '.uv-cache'
    UV_PYTHON_INSTALL_DIR = Join-Path $Root 'uv\python'
    HF_HOME               = Join-Path $Root 'hf-cache'
    PRE_COMMIT_HOME       = Join-Path $Root 'pre-commit-cache'
    JURA_DATA_DIR         = Join-Path $Root 'jura_bot-data'
}
if ($ClaudeCode) { $variables['CLAUDE_CODE_TMPDIR'] = Join-Path $Root 'claude-tmp' }

# Folder that must be on PATH -> executable that proves the program is installed there.
$pathEntries = [ordered]@{
    (Join-Path $Root 'Programs\Ollama')        = 'ollama.exe'
    (Join-Path $Root 'Programs\Tesseract-OCR') = 'tesseract.exe'
}

function Get-NormalizedPath([string]$PathValue) {
    return $PathValue.Trim().TrimEnd('\').ToLowerInvariant()
}

function Get-UserPathList {
    $raw = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not $raw) { return @() }
    return @($raw -split ';' | Where-Object { $_.Trim() })
}

$report = New-Object System.Collections.Generic.List[object]
function Add-Row([string]$Name, [string]$Value, [string]$Status) {
    if ($WhatIfPreference -and $Status -in @('set', 'added', 'removed', 'overwritten')) {
        $Status = "would be $Status (dry run)"
    }
    $report.Add([pscustomobject]@{ Item = $Name; Value = $Value; Status = $Status })
}

if ($Undo) {
    foreach ($name in $variables.Keys) {
        $current = [Environment]::GetEnvironmentVariable($name, 'User')
        if ($current -and ((Get-NormalizedPath $current) -eq (Get-NormalizedPath $variables[$name]))) {
            if ($PSCmdlet.ShouldProcess($name, 'Remove user environment variable')) {
                [Environment]::SetEnvironmentVariable($name, $null, 'User')
            }
            Add-Row $name $current 'removed'
        } else {
            Add-Row $name $current 'left alone (not set by this script)'
        }
    }
    $targets = @($pathEntries.Keys | ForEach-Object { Get-NormalizedPath $_ })
    $before = Get-UserPathList
    $after = @($before | Where-Object { $targets -notcontains (Get-NormalizedPath $_) })
    if ($after.Count -ne $before.Count) {
        if ($PSCmdlet.ShouldProcess('PATH (user)', 'Remove Ollama and Tesseract entries')) {
            [Environment]::SetEnvironmentVariable('Path', ($after -join ';'), 'User')
        }
        Add-Row 'PATH' ($pathEntries.Keys -join '; ') 'removed'
    }
    $report | Format-Table -AutoSize
    Write-Output 'Folders and downloaded models were not deleted.'
    return
}

# 1. Folders and variables
foreach ($name in $variables.Keys) {
    $target = $variables[$name]
    $current = [Environment]::GetEnvironmentVariable($name, 'User')

    if (-not (Test-Path -LiteralPath $target)) {
        if ($PSCmdlet.ShouldProcess($target, 'Create folder')) {
            New-Item -ItemType Directory -Force -Path $target | Out-Null
        }
    }

    if ($current -and ((Get-NormalizedPath $current) -eq (Get-NormalizedPath $target))) {
        Add-Row $name $target 'already set'
    } elseif ($current -and -not $Force) {
        Add-Row $name $current "kept (differs; -Force sets $target)"
    } else {
        if ($PSCmdlet.ShouldProcess($name, "Set user environment variable to $target")) {
            [Environment]::SetEnvironmentVariable($name, $target, 'User')
        }
        Add-Row $name $target ($(if ($current) { 'overwritten' } else { 'set' }))
    }
}

# 2. PATH: append only, never replace
$userPath = Get-UserPathList
$known = @($userPath | ForEach-Object { Get-NormalizedPath $_ })
$toAdd = New-Object System.Collections.Generic.List[string]
foreach ($dir in $pathEntries.Keys) {
    $exe = Join-Path $dir $pathEntries[$dir]
    if ($known -contains (Get-NormalizedPath $dir)) {
        Add-Row 'PATH' $dir 'already on PATH'
    } elseif (-not (Test-Path -LiteralPath $exe)) {
        Add-Row 'PATH' $dir "skipped ($($pathEntries[$dir]) not installed there)"
    } else {
        $toAdd.Add($dir)
        Add-Row 'PATH' $dir 'added'
    }
}
if ($toAdd.Count -gt 0) {
    $newPath = @($userPath) + $toAdd
    if ($PSCmdlet.ShouldProcess('PATH (user)', "Append $($toAdd -join '; ')")) {
        [Environment]::SetEnvironmentVariable('Path', ($newPath -join ';'), 'User')
    }
}

$report | Format-Table -AutoSize

Write-Output @'
Next steps:
  1. Quit Ollama (tray icon -> Quit) and start it again, so it reads OLLAMA_MODELS.
  2. Close ALL terminals and your IDE; open a new terminal.
  3. In the repository:
       uv python install 3.12
       uv sync --all-extras
       uv run jura-bot doctor --install-models
       ollama pull qwen3:8b
       ollama pull bge-m3
Undo with: .\scripts\setup-dev-windows.ps1 -Undo
'@
