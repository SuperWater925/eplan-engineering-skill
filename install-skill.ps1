[CmdletBinding()]
param(
    [string[]]$Clients = @('all'),
    [string]$TargetDir,
    [switch]$RunSetup,
    [switch]$DryRun,
    [switch]$Force,
    [string]$BackupRoot
)

$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath($PSScriptRoot)
$skillName = 'eplan-engineering'
$configRelative = 'config/eplan-skill.config.json'
$clientNames = @('codex', 'claude', 'gemini')
$selected = @($Clients -split ',' | ForEach-Object { $_.Trim().ToLowerInvariant() } | Select-Object -Unique)
if (-not $selected -or @($selected | Where-Object { $_ -notin ($clientNames + 'all') }).Count) {
    throw 'Choose codex, claude, gemini, or all for -Clients.'
}
if ('all' -in $selected) { $selected = $clientNames }

function Get-AbsolutePath([string]$Path) {
    $expanded = [Environment]::ExpandEnvironmentVariables($Path)
    $full = [IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($expanded))
    if ($full.Length -gt [IO.Path]::GetPathRoot($full).Length) {
        return $full.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    }
    return $full
}

function Test-SameOrChild([string]$Path, [string]$Parent) {
    $separator = [IO.Path]::DirectorySeparatorChar
    $prefix = $Parent.TrimEnd($separator, [IO.Path]::AltDirectorySeparatorChar) + $separator
    return $Path.Equals($Parent, [StringComparison]::OrdinalIgnoreCase) -or
        $Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)
}

function Assert-PlainTarget([string]$Path, [string]$StopBeforeAncestor = $null) {
    if (Test-SameOrChild $source $Path) { throw "Target overlaps the source checkout: $Path" }
    if (Test-SameOrChild $Path $source) { throw "Target overlaps the source checkout: $Path" }
    $checkReparse = $true
    for ($part = $Path; $part; $part = [IO.Path]::GetDirectoryName($part)) {
        if (Test-Path -LiteralPath $part) {
            $item = Get-Item -LiteralPath $part -Force
            if (-not $item.PSIsContainer) {
                throw "Target or parent is a file: $part"
            }
            if ($checkReparse -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Target is a reparse point: $part"
            }
        }
        if ($StopBeforeAncestor) {
            if ($part.Equals($StopBeforeAncestor, [StringComparison]::OrdinalIgnoreCase)) {
                $checkReparse = $false
            }
        } else {
            # Check ReparsePoint only on $Path itself; allow OS-redirected ancestors ($HOME, %LOCALAPPDATA%, OneDrive).
            $checkReparse = $false
        }
    }
}

function Test-InSkillScan([string]$Path) {
    foreach ($scanRoot in $scanRoots) {
        if (Test-SameOrChild $Path $scanRoot) { return $true }
    }
    return $false
}

function Remove-InstallerDirectory([string]$Path, [string]$Parent) {
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) { return }
    $resolved = (Resolve-Path -LiteralPath $Path).ProviderPath
    if ($resolved -ne $Path -or [IO.Path]::GetDirectoryName($resolved) -ne $Parent) {
        throw "Refusing to remove a directory outside its expected parent: $Path"
    }
    Assert-PlainTarget $resolved
    foreach ($target in $targets) {
        if (Test-SameOrChild $target.target $resolved) {
            throw "Refusing to remove a directory containing a skill target: $Path"
        }
    }
    [IO.Directory]::Delete($resolved, $true)
}

function Get-InstallAction([string]$Destination) {
    Assert-PlainTarget $Destination
    if (-not (Test-Path -LiteralPath $Destination -PathType Container)) { return 'install' }
    if (-not $Force) { return 'skip-existing' }
    if (-not (Test-InstalledSkill $Destination) -and
        (Get-ChildItem -LiteralPath $Destination -Force | Select-Object -First 1)) {
        throw "Refusing to replace a nonempty directory that is not an EPLAN skill: $Destination"
    }
    return 'replace'
}

function Get-ClientPath([string]$Client) {
    switch ($Client) {
        'codex' {
            $base = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ('.' + 'codex') }
            return Join-Path $base "skills/$skillName"
        }
        'claude' {
            $base = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME ('.' + 'claude') }
            return Join-Path $base "skills/$skillName"
        }
        'gemini' { return Join-Path $HOME ('.' + "gemini/config/skills/$skillName") }
    }
}

$excludedNames = @('.git', '__pycache__', '.pytest_cache', '.venv', 'output', 'release',
    'local-bin', 'bin', 'obj', 'eplan-skill.config.json', 'project-standard-overrides.json',
    'project-spec.json', 'eplan-working-copy.json', 'state.json', 'pending.json', 'merge.lock',
    'intake-report.json', 'parts-plan.json')
$excludedExtensions = @('.pyc', '.pyo', '.tmp', '.log', '.xlsx', '.xls', '.zip', '.7z', '.rar',
    '.alk', '.adb', '.elk', '.edb', '.zw1', '.zw6', '.zw9', '.fn1', '.ema', '.emp', '.f18', '.sdb', '.pdb')
$prebuiltNames = @('EplanEngineering.DataPortalBridge.dll', 'EplanApiLauncher.exe',
    'EplanApiRuntime.dll', 'NativeLauncher.exe', 'ProductionMergeWorker.dll',
    'MergeOperations.dll', 'BackupActionOperations.dll')

$publicFramesDir = Get-AbsolutePath (Join-Path $source 'templates/frames')
$publicFormsDir = Get-AbsolutePath (Join-Path $source 'templates/forms')

function Test-AllowedTemplateAsset([IO.FileSystemInfo]$Item) {
    if ($Item.PSIsContainer) { return $false }
    $parent = Get-AbsolutePath (Split-Path -Parent $Item.FullName)
    if ($Item.Extension.Equals('.fn1', [StringComparison]::OrdinalIgnoreCase) -and
        (Test-SameOrChild $parent $publicFramesDir)) { return $true }
    if ($Item.Extension.Equals('.f18', [StringComparison]::OrdinalIgnoreCase) -and
        (Test-SameOrChild $parent $publicFormsDir)) { return $true }
    return $false
}

function Copy-DeliveryEntry([IO.FileSystemInfo]$Item, [string]$Destination) {
    if ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) { return }
    if ($Item.Name -in $excludedNames -or
        ($Item.Extension -in $excludedExtensions -and -not (Test-AllowedTemplateAsset $Item)) -or
        $Item.Name -like '*.local.*' -or $Item.Name -like '.env*' -or $Item.Name -like '.qa-*') { return }
    if ($Item.PSIsContainer) {
        [void][IO.Directory]::CreateDirectory($Destination)
        foreach ($child in Get-ChildItem -LiteralPath $Item.FullName -Force) {
            Copy-DeliveryEntry $child (Join-Path $Destination $child.Name)
        }
        return
    }
    if ($Item.Extension -in @('.dll', '.exe') -and
        ($Item.Name -notin $prebuiltNames -or
         (Split-Path -Parent $Item.FullName) -ne (Get-AbsolutePath (Join-Path $source 'runtime/prebuilt/eplan2027')))) { return }
    [IO.File]::Copy($Item.FullName, $Destination)
}

function Test-InstalledSkill([string]$Directory) {
    $metadata = Join-Path $Directory 'SKILL.md'
    return (Test-Path -LiteralPath $metadata -PathType Leaf) -and
        ((Get-Content -LiteralPath $metadata -Raw -Encoding UTF8) -match '(?m)^name:[ \t]*eplan-engineering[ \t]*\r?$')
}

function Get-SkillSourceReceipt {
    $repository = 'SuperWater925/eplan-engineering-skill'
    try {
        if (Test-Path -LiteralPath (Join-Path $source '.git')) {
            # Pin the gitdir so an unrelated parent repository cannot supply the revision.
            $git = (Get-Command git -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
            $origin = & $git -C $source --git-dir=.git config --local --get remote.origin.url 2>$null
            if ($LASTEXITCODE -ne 0 -or
                $origin -notmatch '^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)SuperWater925/eplan-engineering-skill(?:\.git)?/?$') {
                return
            }
            $commit = & $git -C $source --git-dir=.git rev-parse --verify 'HEAD^{commit}' 2>$null
            if ($LASTEXITCODE -ne 0) { return }
        } else {
            # git archive expands the placeholder; a plain unversioned copy can omit it.
            $receiptPath = Join-Path $source 'config/skill-source.json'
            if (-not (Test-Path -LiteralPath $receiptPath -PathType Leaf)) { return }
            $receipt = Get-Content -Raw -LiteralPath $receiptPath -Encoding UTF8 | ConvertFrom-Json
            if ($receipt.repository -ne $repository) { return }
            $commit = $receipt.commit
        }
        if ($commit -is [string] -and $commit -match '\A[0-9a-f]{40}\z') {
            return [ordered]@{ repository = $repository; commit = $commit.ToLowerInvariant() }
        }
    } catch {
        # Source identification is optional. An unknown baseline must not block installation.
        return
    }
}

function Test-WindowsAppsPythonStub([string]$ExecutablePath) {
    return $ExecutablePath -match '(?i)[\\/]Microsoft[\\/]WindowsApps[\\/]python[^\\/]*\.exe$'
}

function Test-PythonVersionOk([string]$ExecutablePath, [string[]]$PrefixArgs) {
    $prevPref = $ErrorActionPreference
    $prevNative = $PSNativeCommandUseErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $PSNativeCommandUseErrorActionPreference = $false
        $probeArgs = @($PrefixArgs) + @('-c', 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)')
        & $ExecutablePath @probeArgs *> $null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $prevPref
        $PSNativeCommandUseErrorActionPreference = $prevNative
    }
}

function Get-PythonCommand {
    $specs = @(
        @{ Name = 'python'; Prefix = @() }
        @{ Name = 'python3'; Prefix = @() }
        @{ Name = 'py'; Prefix = @('-3') }
    )
    foreach ($spec in $specs) {
        $candidates = @(Get-Command $spec.Name -All -CommandType Application -ErrorAction SilentlyContinue)
        foreach ($cmd in $candidates) {
            $exe = $cmd.Source
            if (-not $exe -or (Test-WindowsAppsPythonStub $exe)) { continue }
            if (Test-PythonVersionOk $exe $spec.Prefix) {
                return @{ Path = $exe; Flags = @($spec.Prefix) + @('-B') }
            }
        }
    }
    throw 'Install Python 3.10 or newer (not the Microsoft Store WindowsApps stub), then run the installer with -RunSetup.'
}

function Invoke-PythonScript([hashtable]$Python, [string[]]$ScriptArgs) {
    $prevPref = $ErrorActionPreference
    $prevNative = $PSNativeCommandUseErrorActionPreference
    $stderrFile = [IO.Path]::GetTempFileName()
    try {
        $ErrorActionPreference = 'Continue'
        $PSNativeCommandUseErrorActionPreference = $false
        $allArgs = @($Python.Flags) + $ScriptArgs
        $stdout = & $Python.Path @allArgs 2> $stderrFile
        $code = $LASTEXITCODE
        $stderr = if (Test-Path -LiteralPath $stderrFile) {
            Get-Content -LiteralPath $stderrFile -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
        } else { '' }
        return @{
            ExitCode = $code
            StdOut = @($stdout | ForEach-Object { "$_" })
            StdErr = if ($stderr) { $stderr.Trim() } else { '' }
        }
    } finally {
        $ErrorActionPreference = $prevPref
        $PSNativeCommandUseErrorActionPreference = $prevNative
        if (Test-Path -LiteralPath $stderrFile) {
            Remove-Item -LiteralPath $stderrFile -Force -ErrorAction SilentlyContinue
        }
    }
}

$targets = @()
foreach ($client in $selected) {
    $requestedPath = if ($TargetDir) { $TargetDir } else { Get-ClientPath $client }
    $destination = Get-AbsolutePath $requestedPath
    Assert-PlainTarget $destination
    $same = @($targets | Where-Object { $_.target -eq $destination })
    if ($same.Count) {
        $same[0].clients += $client
        continue
    }
    foreach ($other in $targets) {
        if ((Test-SameOrChild $other.target $destination) -or (Test-SameOrChild $destination $other.target)) {
            throw "Skill targets overlap: $destination and $($other.target)"
        }
    }
    $action = Get-InstallAction $destination
    $targets += [ordered]@{
        clients = @($client); target = $destination; action = $action
        configPath = Join-Path $destination $configRelative
        configStatus = $null; setupStatus = $null; backupPath = $null
        cleanedLegacyBackups = @(); error = $null
    }
}

$scanRoots = @($targets | ForEach-Object { [IO.Path]::GetDirectoryName($_.target) })
$systemTemp = Get-AbsolutePath ([IO.Path]::GetTempPath())
if ([string]::IsNullOrWhiteSpace($BackupRoot)) {
    $backupBase = if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) { $systemTemp } else { $env:LOCALAPPDATA }
    $BackupRoot = Join-Path $backupBase 'eplan-engineering-skill/backups'
}
$backupDirectory = Get-AbsolutePath $BackupRoot
Assert-PlainTarget $backupDirectory
if (Test-InSkillScan $backupDirectory) {
    throw "BackupRoot must be outside the client skill scan directories: $backupDirectory"
}

$failed = $false
if (-not $DryRun) {
    $mutex = [Threading.Mutex]::new($false, 'Local\eplan-engineering-skill-install')
    try {
        try { [void]$mutex.WaitOne() }
        catch [Threading.AbandonedMutexException] { }
        foreach ($entry in $targets) {
            try {
                # Recheck the target before staging so the plan reflects the current install.
                $entry.action = Get-InstallAction $entry.target
                if ($entry.action -ne 'skip-existing') {
                    if ($RunSetup -and -not $python) {
                        $python = Get-PythonCommand
                    }
                    $parent = [IO.Path]::GetDirectoryName($entry.target)
                    $client = $entry.clients[0]
                    $timestamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ', [Globalization.CultureInfo]::InvariantCulture)
                    $label = "$client-$timestamp-" + [Guid]::NewGuid().ToString('N')
                    $transaction = Join-Path $backupDirectory $label
                    $previous = Join-Path $transaction 'previous'
                    $workingRoot = $backupDirectory
                    $targetVolume = [IO.Path]::GetPathRoot($entry.target)
                    $separateVolume = [IO.Path]::GetPathRoot($backupDirectory) -ne $targetVolume
                    if ($separateVolume) {
                        # Directory renames require a same-volume handoff outside the scan roots.
                        $workingRoot = $systemTemp
                        if ([IO.Path]::GetPathRoot($workingRoot) -ne $targetVolume -or
                            (Test-InSkillScan $workingRoot)) {
                            throw 'Choose a BackupRoot on the target volume and outside the client skill scan directories.'
                        }
                    }
                    $working = if ($separateVolume) { Join-Path $workingRoot "$skillName-$label" } else { $transaction }
                    Assert-PlainTarget $working
                    $staged = Join-Path $working $skillName
                    $parked = Join-Path $working 'previous'
                    $installed = $false
                    try {
                        [void][IO.Directory]::CreateDirectory($staged)
                        $publicEntries = @('SKILL.md', 'README.md', 'README_EN.md', 'LICENSE', 'CHANGELOG.md',
                            'CONTRIBUTING.md', 'SECURITY.md', 'requirements.txt', '.gitignore', '.gitattributes',
                            '.github', 'setup.ps1', 'install-skill.ps1', 'agents', 'catalog', 'references',
                            'rules', 'runtime', 'scripts', 'templates', 'tests', 'examples')
                        foreach ($name in $publicEntries) {
                            $path = Join-Path $source $name
                            if (Test-Path -LiteralPath $path) {
                                Copy-DeliveryEntry (Get-Item -LiteralPath $path -Force) (Join-Path $staged $name)
                            }
                        }
                        [void][IO.Directory]::CreateDirectory((Join-Path $staged 'config'))
                        $example = 'config/eplan-skill.config.example.json'
                        Copy-DeliveryEntry (Get-Item -LiteralPath (Join-Path $source $example)) (Join-Path $staged $example)
                        $sourceReceipt = Get-SkillSourceReceipt
                        if ($sourceReceipt) {
                            [IO.File]::WriteAllText((Join-Path $staged 'config/skill-source.json'),
                                ($sourceReceipt | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
                        }
                        if (-not (Test-InstalledSkill $staged)) { throw 'Source is missing valid SKILL.md metadata.' }
                        if (Test-Path -LiteralPath $entry.configPath -PathType Leaf) {
                            $localFile = Get-Item -LiteralPath $entry.configPath -Force
                            if ($localFile.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                                throw 'The existing local configuration or its parent is a reparse point.'
                            }
                            Assert-PlainTarget $localFile.DirectoryName $entry.target
                            [IO.File]::Copy($localFile.FullName, (Join-Path $staged $configRelative))
                        }

                        if ((Get-InstallAction $entry.target) -ne $entry.action) {
                            throw "The skill target changed during staging: $($entry.target)"
                        }
                        [void][IO.Directory]::CreateDirectory($parent)
                        if ($entry.action -eq 'replace') {
                            [IO.Directory]::Move($entry.target, $parked)
                            if ($separateVolume) {
                                # Preserve links as links when copying the parked backup to another drive.
                                $PSNativeCommandUseErrorActionPreference = $false
                                $robocopy = Join-Path ([Environment]::SystemDirectory) 'robocopy.exe'
                                & $robocopy $parked $previous /E /SL /SJ /R:0 /W:0 | Out-Null
                                if ($LASTEXITCODE -ge 8) { throw "Copying the backup failed with Robocopy exit code $LASTEXITCODE." }
                            }
                        }
                        [IO.Directory]::Move($staged, $entry.target)
                        $installed = $true
                    } catch {
                        if ((Test-Path -LiteralPath $parked) -and -not (Test-Path -LiteralPath $entry.target)) {
                            [IO.Directory]::Move($parked, $entry.target)
                        }
                        throw
                    } finally {
                        $hasParkedSkill = Test-Path -LiteralPath $parked -PathType Container
                        if ($installed -and $hasParkedSkill) { $entry.backupPath = $previous }
                        elseif ($hasParkedSkill) { $entry.backupPath = $parked }
                        if ($separateVolume -and -not $installed) {
                            Remove-InstallerDirectory $transaction $backupDirectory
                        }
                        if (-not $hasParkedSkill -or ($separateVolume -and $installed)) {
                            Remove-InstallerDirectory $working $workingRoot
                        }
                    }
                    if ($entry.backupPath) {
                        $backupPattern = '^' + $client + '-[0-9]{8}T[0-9]{13}Z-[a-f0-9]{32}$'
                        $oldBackups = Get-ChildItem -LiteralPath $backupDirectory -Directory -Force |
                            Where-Object { $_.Name -match $backupPattern -and
                                -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
                                (Test-Path -LiteralPath (Join-Path $_.FullName 'previous') -PathType Container) } |
                            Sort-Object Name -Descending | Select-Object -Skip 2
                        foreach ($old in $oldBackups) {
                            if ($old.FullName -ne $transaction) { Remove-InstallerDirectory $old.FullName $backupDirectory }
                        }
                    }
                    if ($Force) {
                        foreach ($legacy in Get-ChildItem -LiteralPath $parent -Directory -Filter "$skillName-install-*" -Force) {
                            if ($legacy.FullName -eq $entry.target -or
                                ($legacy.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
                            Remove-InstallerDirectory $legacy.FullName $parent
                            $entry.cleanedLegacyBackups += $legacy.FullName
                        }
                    }
                }
                if (Test-Path -LiteralPath $entry.configPath -PathType Leaf) { $entry.configStatus = 'preserved' }
                if ($RunSetup -and $entry.action -ne 'skip-existing') {
                    if (-not $entry.configStatus) {
                        $init = Join-Path $entry.target 'scripts/init_local_config.py'
                        $initResult = Invoke-PythonScript $python @($init, '--auto', '--output', $entry.configPath)
                        if ($initResult.ExitCode -ne 0) {
                            $detail = if ($initResult.StdErr) { " ($($initResult.StdErr))" } else { '' }
                            throw "Local configuration failed with exit code $($initResult.ExitCode)$detail."
                        }
                        $config = ($initResult.StdOut -join [Environment]::NewLine | ConvertFrom-Json).config
                        $entry.configStatus = 'generated'
                    } else {
                        $config = Get-Content -LiteralPath $entry.configPath -Raw -Encoding UTF8 | ConvertFrom-Json
                    }
                    if (-not $config.eplanPlatformBin -or -not $config.eplanVariantBin) {
                        $entry.setupStatus = 'skipped-no-matching-eplan'
                        continue
                    }
                    $bootstrap = Join-Path $entry.target 'scripts/bootstrap_runtime.py'
                    $bootResult = Invoke-PythonScript $python @($bootstrap, '--config', $entry.configPath, '--install-python-deps')
                    if ($bootResult.ExitCode -ne 0) {
                        $detail = ($bootResult.StdOut + @($bootResult.StdErr) | Where-Object { $_ }) -join ' '
                        throw "Runtime setup failed: $detail"
                    }
                    $entry.setupStatus = 'ready'
                }
            } catch {
                $entry.error = $_.Exception.Message
                $failed = $true
            }
        }
    } finally {
        $mutex.ReleaseMutex()
        $mutex.Dispose()
    }
}

[ordered]@{ source = $source; dryRun = [bool]$DryRun; runSetup = [bool]$RunSetup
    force = [bool]$Force; backupRoot = $backupDirectory; installations = $targets; passed = -not $failed } | ConvertTo-Json -Depth 6
if ($failed) { exit 1 }
