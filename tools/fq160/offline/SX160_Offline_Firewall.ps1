# StatExplore v1.6.0 qualification runner FQ160 - OFFLINE firewall stage (OWN-160-02, protocol G4 Part B).
# Modes:
#   Round    (elevated, ONE prompt): disk inventory = contract list; positive control 1 (bundled Rscript probe succeeds);
#            state BEFORE; one OUTBOUND-block rule per bundled program (program path only, all profiles, no other filter),
#            named SX160-OFFLINE-<stamp>-<n>; every rule verified in the ActiveStore with all its filters; state DURING;
#            socket monitor of every process whose image is under the portable; positive control 2 (bundled probe fails,
#            unblocked python control succeeds); the workload (python f160_offline.py workload); then ALWAYS (finally)
#            removes exactly those rules, verifies every name absent (persistent + active store), state AFTER, compares
#            unrelated rules / profile settings, positive control 3 (bundled probe succeeds again).
#   Cleanup  (elevated): removes ONLY rules named SX160-OFFLINE-<stamp>-* (recovery after a killed run).
#   DryRun   (NOT elevated): inventory, state capture, positive control 1, New-NetFirewallRule -WhatIf; creates nothing.
#   Monitor  (child of Round / DryRun): samples TCP connections / UDP endpoints of portable processes until a stop file.
# Never touches another rule, a firewall profile or a default. Not elevated => BLOCKED (exit 3), nothing created.
# The workload is started from this elevated session (known limitation, protocol Part B): program-path rules apply
# regardless of integrity level.
param(
    [ValidateSet("Round", "Cleanup", "DryRun", "Monitor")][string]$Mode = "Round",
    [string]$Portable = "",
    [string]$Out = "",
    [string]$Stamp = "",
    [string]$Contract = "",
    [string]$Python = "",
    [string]$Runner = "",
    [string]$Work = "",
    [string]$StopFile = "",
    [string]$PhaseFile = "",
    [int]$IntervalMs = 1000
)
$ErrorActionPreference = "Stop"
$StageVersion = "1.0.0-F160.0"
$RulePrefixRoot = "SX160-OFFLINE-"
$StampRx = '^\d{8}_\d{6}_[0-9a-f]{8}$'

function Now { (Get-Date).ToString("o") }
function Write-Evidence([string]$Name, $Obj) {
    ConvertTo-Json -InputObject $Obj -Depth 10 | Set-Content -LiteralPath (Join-Path $Out $Name) -Encoding UTF8
}
function Test-Elevated {
    $p = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    return [bool]$p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Norm([string]$P) { return [System.IO.Path]::GetFullPath($P).TrimEnd('\') }
function Under([string]$Path, [string]$Root) {
    if (-not $Path) { return $false }
    return $Path.StartsWith((Norm $Root) + '\', [System.StringComparison]::OrdinalIgnoreCase)
}

# ------------------------------------------------------------------------------------------------ Monitor mode
if ($Mode -eq "Monitor") {
    # Supplementary evidence only (11 Offline: a socket monitor alone is never a PASS). Rows are classified; the
    # verifier recomputes the verdict from the rows, never from this script's summary.
    $root = Norm $Portable
    "time,phase,pid,image_rel,proto,local,remote,state,class" | Out-File -LiteralPath $Out -Encoding utf8
    $n = 0; $unread = @{}
    # names of every executable on disk under the portable: only processes with such a name are resolved to a path
    $names = @(Get-ChildItem -LiteralPath $root -Recurse -File -Force | Where-Object { $_.Extension -ieq '.exe' -or $_.Extension -ieq '.com' } |
        ForEach-Object { $_.BaseName } | Sort-Object -Unique)
    $connected = @('Established', 'CloseWait', 'FinWait1', 'FinWait2', 'Closing', 'LastAck')
    while (-not (Test-Path -LiteralPath $StopFile)) {
        $t = Now
        $phase = "UNKNOWN"
        if ($PhaseFile -and (Test-Path -LiteralPath $PhaseFile)) { $phase = ((Get-Content -LiteralPath $PhaseFile -Raw) -replace '\s', '') }
        $ids = @{}
        foreach ($p in @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $names -contains $_.Name })) {
            $path = $null
            try { $path = $p.Path } catch { $path = $null }
            if (-not $path) {
                # an exited process is not unreadable: re-check that it still exists before recording it
                $again = Get-Process -Id $p.Id -ErrorAction SilentlyContinue
                $same = $true
                if ($again) { try { $same = ($again.StartTime -eq $p.StartTime) } catch { $same = $true } }
                if ($again -and $same) { try { $path = $again.Path } catch { $path = $null } }
                if (-not $path -and $again) { $unread["$($p.Name):$($p.Id)"] = $true }
            }
            if ($path -and (Under $path $root)) { $ids[[int]$p.Id] = $path.Substring($root.Length + 1).Replace('\', '/') }
        }
        if ($ids.Count -gt 0) {
            foreach ($c in (Get-NetTCPConnection -ErrorAction SilentlyContinue | Where-Object { $ids.ContainsKey([int]$_.OwningProcess) })) {
                $ra = "$($c.RemoteAddress)"
                $loop = ($ra -in @('127.0.0.1', '::1', '0.0.0.0', '::')) -or $ra.StartsWith('127.')
                $st = "$($c.State)"
                $cls = if ($loop) { 'loopback' } elseif ($st -eq 'Listen') { 'LISTEN' } elseif ($connected -contains $st) { 'EXTERNAL_CONNECTED' } elseif ($st -eq 'SynSent') { 'EXTERNAL_ATTEMPT' } else { 'EXTERNAL_OTHER' }
                "$t,$phase,$($c.OwningProcess),$($ids[[int]$c.OwningProcess]),TCP,$($c.LocalAddress):$($c.LocalPort),$($ra):$($c.RemotePort),$st,$cls" | Out-File -LiteralPath $Out -Append -Encoding utf8
            }
            foreach ($u in (Get-NetUDPEndpoint -ErrorAction SilentlyContinue | Where-Object { $ids.ContainsKey([int]$_.OwningProcess) })) {
                $la = "$($u.LocalAddress)"
                $cls = if ($la -in @('127.0.0.1', '::1') -or $la.StartsWith('127.')) { 'loopback' } else { 'UDP_BOUND' }
                "$t,$phase,$($u.OwningProcess),$($ids[[int]$u.OwningProcess]),UDP,$($la):$($u.LocalPort),,,$cls" | Out-File -LiteralPath $Out -Append -Encoding utf8
            }
        }
        "$t,$phase,,,SAMPLE,,,$($ids.Count),$(@($ids.Values | Sort-Object -Unique) -join ';')" | Out-File -LiteralPath $Out -Append -Encoding utf8
        $n++
        Start-Sleep -Milliseconds $IntervalMs
    }
    "$(Now),END,,,END,,,$n,unreadable=$(@($unread.Keys) -join ';')" | Out-File -LiteralPath $Out -Append -Encoding utf8
    exit 0
}

# ------------------------------------------------------------------------------------------------ helpers
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$C = Get-Content -LiteralPath $Contract -Raw -Encoding UTF8 | ConvertFrom-Json

function Get-Inventory {
    # every *.exe / *.com under the portable, relative, forward slashes, ordinal-sorted (case kept as on disk)
    $root = Norm $Portable
    $items = @(Get-ChildItem -LiteralPath $root -Recurse -File -Force -ErrorAction Stop |
        Where-Object { $_.Extension -ieq '.exe' -or $_.Extension -ieq '.com' } |
        ForEach-Object { $_.FullName.Substring($root.Length + 1).Replace('\', '/') })
    [System.Array]::Sort($items, [System.StringComparer]::Ordinal)
    return , $items
}
function Get-RulesWithPrefix([string]$P, [string]$Store = "PersistentStore") {
    @(Get-NetFirewallRule -PolicyStore $Store -ErrorAction SilentlyContinue | Where-Object { $_.Name.StartsWith($P, [System.StringComparison]::Ordinal) })
}
function Get-RuleSnapshot([string]$Store) {
    @(Get-NetFirewallRule -PolicyStore $Store -ErrorAction Stop | Sort-Object Name | ForEach-Object {
        [ordered]@{ Name = $_.Name; DisplayName = "$($_.DisplayName)"; Group = "$($_.Group)"; Direction = "$($_.Direction)"
                    Action = "$($_.Action)"; Enabled = "$($_.Enabled)"; Profile = "$($_.Profile)"; EdgeTraversalPolicy = "$($_.EdgeTraversalPolicy)" } })
}
$ProfileFields = @('Name', 'Enabled', 'DefaultInboundAction', 'DefaultOutboundAction', 'AllowLocalFirewallRules', 'AllowLocalIPsecRules',
    'AllowInboundRules', 'AllowUserApps', 'AllowUserPorts', 'AllowUnicastResponseToMulticast', 'NotifyOnListen', 'EnableStealthModeForIPsec',
    'LogFileName', 'LogMaxSizeKilobytes', 'LogAllowed', 'LogBlocked', 'LogIgnored', 'DisabledInterfaceAliases')
function Get-ProfileSnapshot([string]$Store) {
    @(Get-NetFirewallProfile -PolicyStore $Store -ErrorAction Stop | Sort-Object Name | ForEach-Object {
        $o = [ordered]@{}; foreach ($f in $ProfileFields) { $o[$f] = "$($_.$f)" }; $o })
}
# One state capture (BEFORE / DURING / AFTER). Each command records its own error instead of aborting the round, so a
# command that needs elevation is visible in the dry run; the verifier treats a missing capture as invalid evidence.
function Save-State([string]$Tag) {
    $s = [ordered]@{ tag = $Tag; time = (Now); errors = [ordered]@{} }
    foreach ($store in @("PersistentStore", "ActiveStore")) {
        try { Write-Evidence "profiles_$($Tag)_$store.json" @(Get-ProfileSnapshot $store); $s["profiles_$store"] = $true }
        catch { $s.errors["profiles_$store"] = "$_"; $s["profiles_$store"] = $false }
        try { Write-Evidence "rules_$($Tag)_$store.json" @(Get-RuleSnapshot $store); $s["rules_$store"] = $true }
        catch { $s.errors["rules_$store"] = "$_"; $s["rules_$store"] = $false }
    }
    try {
        # network name (SSID) deliberately not recorded (privacy); category and connectivity are
        $cp = @(Get-NetConnectionProfile -ErrorAction Stop | Sort-Object InterfaceIndex | ForEach-Object {
            [ordered]@{ InterfaceAlias = "$($_.InterfaceAlias)"; NetworkCategory = "$($_.NetworkCategory)"
                        IPv4Connectivity = "$($_.IPv4Connectivity)"; IPv6Connectivity = "$($_.IPv6Connectivity)" } })
        Write-Evidence "connection_profile_$Tag.json" $cp; $s.connection_profile = $true
    } catch { $s.errors.connection_profile = "$_"; $s.connection_profile = $false }
    try {
        $rc = Invoke-Logged (Join-Path $Out "netsh_allprofiles_$Tag.txt") "netsh.exe" @('advfirewall', 'show', 'allprofiles')
        $s.netsh = ($rc -eq 0)
        if (-not $s.netsh) { $s.errors.netsh = "exit $rc" }
    } catch { $s.errors.netsh = "$_"; $s.netsh = $false }
    try { $null = Invoke-Logged (Join-Path $Out "netstat_$Tag.txt") "netstat.exe" @('-ano') } catch { $s.errors.netstat = "$_" }
    Write-Evidence "state_$Tag.json" $s
    return $s
}
# One created rule as the effective (ActiveStore) policy holds it: identity, action and every filter that could narrow it.
function Get-RuleState([string]$Name, [string]$ExpectedPath, [string]$Store) {
    $rule = Get-NetFirewallRule -Name $Name -PolicyStore $Store -ErrorAction SilentlyContinue
    if (-not $rule) { return [ordered]@{ name = $Name; store = $Store; present = $false; verified = $false } }
    $app = $rule | Get-NetFirewallApplicationFilter
    $port = $rule | Get-NetFirewallPortFilter
    $addr = $rule | Get-NetFirewallAddressFilter
    $ift = $rule | Get-NetFirewallInterfaceTypeFilter
    $ifc = $rule | Get-NetFirewallInterfaceFilter
    $svc = $rule | Get-NetFirewallServiceFilter
    $sec = $rule | Get-NetFirewallSecurityFilter
    $st = [ordered]@{
        name = $Name; store = $Store; present = $true; direction = "$($rule.Direction)"; action = "$($rule.Action)"
        enabled = "$($rule.Enabled)"; profile = "$($rule.Profile)"; program = "$($app.Program)"; package = "$($app.Package)"
        protocol = "$($port.Protocol)"; local_port = "$($port.LocalPort)"; remote_port = "$($port.RemotePort)"
        icmp_type = "$($port.IcmpType)"; dynamic_target = "$($port.DynamicTarget)"
        local_address = "$($addr.LocalAddress)"; remote_address = "$($addr.RemoteAddress)"
        interface_type = "$($ift.InterfaceType)"; interface_alias = "$($ifc.InterfaceAlias)"; service = "$($svc.Service)"
        local_user = "$($sec.LocalUser)"; remote_user = "$($sec.RemoteUser)"; remote_machine = "$($sec.RemoteMachine)"
        authentication = "$($sec.Authentication)"; encryption = "$($sec.Encryption)"
    }
    $programOk = [string]::Equals($st.program, $ExpectedPath, [System.StringComparison]::OrdinalIgnoreCase)
    $anyOk = $true
    foreach ($k in @('profile', 'protocol', 'local_port', 'remote_port', 'icmp_type', 'dynamic_target', 'local_address', 'remote_address',
            'interface_type', 'interface_alias', 'service', 'local_user', 'remote_user', 'remote_machine')) { if ($st[$k] -ne 'Any') { $anyOk = $false } }
    if (-not ($st.package -eq '' -or $st.package -eq 'Any')) { $anyOk = $false }
    if ($st.authentication -ne 'NotRequired' -or $st.encryption -ne 'NotRequired') { $anyOk = $false }
    $st.program_matches = $programOk
    $st.scope_program_only = $anyOk
    $st.verified = [bool]($st.direction -eq 'Outbound' -and $st.action -eq 'Block' -and $st.enabled -eq 'True' -and $programOk -and $anyOk)
    return $st
}
# Native commands: Windows PowerShell 5.1 turns a native stderr line into a terminating error under
# ErrorActionPreference=Stop with 2>&1, so every native call runs with a function-local 'Continue'.
function Invoke-Logged([string]$Log, [string]$Exe, [string[]]$ArgList) {
    $ErrorActionPreference = "Continue"
    & $Exe @ArgList 2>&1 | ForEach-Object { "$_" } | Out-File -LiteralPath $Log -Encoding UTF8
    return $LASTEXITCODE
}
function Invoke-Probe([int]$Step) {
    $f = Join-Path $Out "probe_step$Step.json"
    $null = Invoke-Logged (Join-Path $Out "probe_step$($Step)_console.log") $Python @('-B', $Runner, 'probe', '--step', "$Step",
        '--portable', $Portable, '--contract', $Contract, '--out', $f)
    if (-not (Test-Path -LiteralPath $f)) { return [ordered]@{ step = $Step; recorded = $false } }
    return (Get-Content -LiteralPath $f -Raw -Encoding UTF8 | ConvertFrom-Json)
}
function Get-PortableProcs {
    $root = Norm $Portable
    @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $pp = $null; try { $pp = $_.Path } catch {}; Under $pp $root } |
        ForEach-Object { [ordered]@{ pid = $_.Id; image_rel = $_.Path.Substring($root.Length + 1).Replace('\', '/') } })
}
function Start-Monitor([string]$Csv, [string]$Stop, [string]$Phase) {
    $a = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Mode Monitor -Portable `"$Portable`" -Out `"$Csv`" -StopFile `"$Stop`" -PhaseFile `"$Phase`" -IntervalMs $([int]$C.monitor.interval_ms)"
    $p = Start-Process -FilePath "powershell.exe" -ArgumentList $a -WindowStyle Hidden -PassThru
    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
        if ((Test-Path -LiteralPath $Csv) -and ((Get-Content -LiteralPath $Csv | Select-String -SimpleMatch ',SAMPLE,').Count -gt 0)) { return $p }
        Start-Sleep -Milliseconds 250
    }
    return $null
}
function Stop-Monitor($P, [string]$Stop) {
    "stop" | Set-Content -LiteralPath $Stop
    if ($P) { try { Wait-Process -Id $P.Id -Timeout 30 -ErrorAction Stop } catch { try { Stop-Process -Id $P.Id -Force } catch {} ; return $false } }
    return $true
}

$programs = @($C.programs)
$result = [ordered]@{
    stage = "offline_firewall"; stage_version = $StageVersion; mode = $Mode; stamp = $Stamp; started = (Now)
    known_limitation = "workload started from this elevated session (protocol Part B); program-path rules apply regardless of integrity level"
    programs_contract = $programs; inventory_from_disk = @(); inventory_equal = $false
    elevated = (Test-Elevated); status = "BLOCKED"; reason = ""; stale_rules = @(); portable_procs_before_rules = @()
    rules_created = @(); rules_activestore = @(); rules_persistent = @(); rules_verified = $false
    monitor_started = $false; monitor_stopped = $null; workload_started = $false; workload_exit = $null
    stray_after_workload = @(); removal_errors = @(); removed_names_absent = @(); removal_verified = $false
    unrelated_rules_unchanged = $null; profiles_unchanged = $null; times = [ordered]@{}; whatif = @()
}

# ------------------------------------------------------------------------------------------------ DryRun mode
if ($Mode -eq "DryRun") {
    # Non-elevated rehearsal of every step that needs no privilege. Creates NO rule (New-NetFirewallRule -WhatIf only).
    $result.status = "DRY_RUN"
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $result.inventory_from_disk = Get-Inventory
    $result.inventory_equal = (($result.inventory_from_disk -join '|') -ceq ($programs -join '|'))
    $result.times.inventory_s = $sw.Elapsed.TotalSeconds; $sw.Restart()
    $result.state_before = Save-State "before"
    $result.times.state_capture_s = $sw.Elapsed.TotalSeconds; $sw.Restart()
    $result.prefix_rules_before = @(Get-RulesWithPrefix $RulePrefixRoot).Count
    $i = 0
    foreach ($rel in $result.inventory_from_disk) {
        $i++
        $path = (Resolve-Path -LiteralPath (Join-Path $Portable $rel)).ProviderPath
        $name = "$RulePrefixRoot$('00000000_000000_00000000')-$i"
        try {
            New-NetFirewallRule -Name $name -DisplayName $name -Direction Outbound -Action Block -Program $path -Profile Any -Enabled True -WhatIf 2>&1 | Out-Null
            $result.whatif += [ordered]@{ name = $name; program_rel = $rel; whatif_ok = $true }
        } catch { $result.whatif += [ordered]@{ name = $name; program_rel = $rel; whatif_ok = $false; error = "$_" } }
    }
    $result.times.whatif_s = $sw.Elapsed.TotalSeconds; $sw.Restart()
    $result.prefix_rules_after = @(Get-RulesWithPrefix $RulePrefixRoot).Count
    $result.no_rule_created = ($result.prefix_rules_after -eq 0)
    if ($Python -and $Runner) {
        $csv = Join-Path $Out "netmon.csv"; $stop = Join-Path $Out "netmon.stop"; $ph = Join-Path $Out "phase.txt"
        "PRE" | Set-Content -LiteralPath $ph
        $mp = Start-Monitor $csv $stop $ph
        $result.monitor_started = [bool]$mp
        $result.probe_step1 = Invoke-Probe 1
        $result.times.probe1_s = $sw.Elapsed.TotalSeconds; $sw.Restart()
        Start-Sleep -Seconds 2
        $result.monitor_stopped = Stop-Monitor $mp $stop
    }
    $result.finished = (Now)
    Write-Evidence "offline_firewall_dryrun.json" $result
    exit 0
}

# ------------------------------------------------------------------------------------------------ Round / Cleanup
if ($Stamp -notmatch $StampRx) {
    $result.reason = "REFUSED[BINDING_MALFORMED]: invalid stamp '$Stamp'"
    Write-Evidence "offline_firewall.json" $result
    exit 2
}
$Prefix = "$RulePrefixRoot$Stamp-"
if (-not $result.elevated) {
    $result.reason = "REFUSED[NOT_ELEVATED]: an elevated prompt is required; no firewall rule was created (BLOCKED, never PASS)"
    Write-Evidence $(if ($Mode -eq "Cleanup") { "offline_firewall_cleanup.json" } else { "offline_firewall.json" }) $result
    exit 3
}
if ($Mode -eq "Cleanup") {
    $left = @(Get-RulesWithPrefix $Prefix "PersistentStore")
    $result.cleanup_found = @($left | ForEach-Object { $_.Name })
    foreach ($r in $left) { try { Remove-NetFirewallRule -Name $r.Name -ErrorAction Stop } catch { $result.removal_errors += "$($r.Name): $_" } }
    $result.removal_verified = (@(Get-RulesWithPrefix $Prefix "PersistentStore").Count -eq 0) -and (@(Get-RulesWithPrefix $Prefix "ActiveStore").Count -eq 0)
    $result.status = $(if ($result.removal_verified) { "CLEANUP_DONE" } else { "REVIEW_REQUIRED" })
    $result.finished = (Now)
    Write-Evidence "offline_firewall_cleanup.json" $result
    exit $(if ($result.removal_verified) { 0 } else { 1 })
}

# ---- Round: pre-rule checks (any failure => BLOCKED, nothing created)
$result.inventory_from_disk = Get-Inventory
$result.inventory_equal = (($result.inventory_from_disk -join '|') -ceq ($programs -join '|'))
if (-not $result.inventory_equal) {
    $result.reason = "REFUSED[INVENTORY_MISMATCH]: the executables on disk differ from the contract list; no rule was created"
    Write-Evidence "offline_firewall.json" $result
    exit 5
}
$stale = @(Get-RulesWithPrefix $RulePrefixRoot "PersistentStore") + @(Get-RulesWithPrefix $RulePrefixRoot "ActiveStore")
if ($stale.Count -gt 0) {
    $result.stale_rules = @($stale | ForEach-Object { $_.Name } | Sort-Object -Unique)
    $result.reason = "BLOCKED: stale SX160-OFFLINE-* rule(s) exist; run the cleanup for their stamp first"
    Write-Evidence "offline_firewall.json" $result
    exit 4
}
$paths = @()
foreach ($rel in $programs) { $paths += [ordered]@{ rel = $rel; path = (Resolve-Path -LiteralPath (Join-Path $Portable $rel)).ProviderPath } }

$csv = Join-Path $Out "netmon.csv"; $stopf = Join-Path $Out "netmon.stop"; $phf = Join-Path $Out "phase.txt"
"PRE" | Set-Content -LiteralPath $phf
$mon = Start-Monitor $csv $stopf $phf
$result.monitor_started = [bool]$mon
$result.times.monitor_started = (Now)
if (-not $result.monitor_started) {
    $result.monitor_stopped = Stop-Monitor $mon $stopf
    $result.reason = "BLOCKED: the socket monitor did not start; no rule was created"
    Write-Evidence "offline_firewall.json" $result
    exit 7
}
$result.probe_step1 = Invoke-Probe 1
$result.times.probe1_end = (Now)
if (-not ($result.probe_step1.bundled.outcome -eq 'CONNECTED')) {
    $result.monitor_stopped = Stop-Monitor $mon $stopf
    $result.reason = "BLOCKED: positive control step 1 failed (the bundled probe could not connect before any rule existed)"
    Write-Evidence "offline_firewall.json" $result
    exit 6
}
$result.state_before = Save-State "before"
$result.portable_procs_before_rules = @(Get-PortableProcs)
$created = @()
try {
    $i = 0
    foreach ($e in $paths) {
        $i++
        $name = "$Prefix$i"
        New-NetFirewallRule -Name $name -DisplayName $name -Group "SX160 offline qualification (temporary)" `
            -Description "StatExplore v1.6.0 offline qualification; temporary, removed by the runner" `
            -Direction Outbound -Action Block -Program $e.path -Profile Any -Enabled True | Out-Null
        $created += $name
        $result.rules_created += [ordered]@{ name = $name; program_rel = $e.rel; program = $e.path }
    }
    $result.times.rules_created = (Now)
    # verify in the EFFECTIVE store (retry: the active store can lag the persistent one briefly)
    $allOk = $false
    for ($try = 0; $try -lt 10 -and -not $allOk; $try++) {
        if ($try -gt 0) { Start-Sleep -Milliseconds 500 }
        $act = @(); $per = @(); $allOk = ($created.Count -eq $programs.Count)
        $i = 0
        foreach ($e in $paths) {
            $i++
            $a = Get-RuleState "$Prefix$i" $e.path "ActiveStore"; $act += $a
            $per += (Get-RuleState "$Prefix$i" $e.path "PersistentStore")
            $allOk = $allOk -and $a.verified
        }
        $extra = @(Get-RulesWithPrefix $RulePrefixRoot "ActiveStore" | Where-Object { $created -notcontains $_.Name })
        $allOk = $allOk -and ($extra.Count -eq 0)
    }
    $result.rules_activestore = $act; $result.rules_persistent = $per
    $result.rules_extra_activestore = @($extra | ForEach-Object { $_.Name })
    $result.rules_verified = $allOk
    $result.times.rules_verified = (Now)
    "BLOCKED" | Set-Content -LiteralPath $phf
    $result.state_during = Save-State "during"
    if (-not $allOk) { throw "a program has no verified rule in the ActiveStore (missing, extra, wrong path or narrowed); workload not run" }
    $result.probe_step2 = Invoke-Probe 2
    $result.times.probe2_end = (Now)
    $p2 = $result.probe_step2
    if (-not ($p2.bundled.outcome -eq 'ERROR' -and $p2.control.outcome -eq 'CONNECTED')) {
        throw "positive control step 2 failed (bundled probe must fail and the unblocked control must connect); workload not run"
    }
    if (@(Get-PortableProcs).Count -gt 0) { throw "a portable process is already running before the workload" }
    $result.workload_started = $true
    $result.times.workload_start = (Now)
    $result.workload_exit = Invoke-Logged (Join-Path $Out "workload_console.log") $Python @('-B', $Runner, 'workload', '--work', $Work,
        '--out', $Out, '--contract', $Contract, '--portable', $Portable)
    $result.times.workload_end = (Now)
    $stray = @(Get-PortableProcs)
    $result.stray_after_workload = $stray
    foreach ($s in $stray) { try { Stop-Process -Id $s.pid -Force } catch {} }
} catch {
    $result.reason = "error: $_"
} finally {
    foreach ($name in $created) {
        try { Remove-NetFirewallRule -Name $name -ErrorAction Stop } catch { $result.removal_errors += "$($name): $_" }
    }
    Start-Sleep -Milliseconds 500
    foreach ($name in $created) {
        $result.removed_names_absent += [ordered]@{ name = $name
            absent_persistent = (-not (Get-NetFirewallRule -Name $name -PolicyStore PersistentStore -ErrorAction SilentlyContinue))
            absent_active = (-not (Get-NetFirewallRule -Name $name -PolicyStore ActiveStore -ErrorAction SilentlyContinue)) }
    }
    $result.prefix_left_persistent = @(Get-RulesWithPrefix $Prefix "PersistentStore").Count
    $result.prefix_left_active = @(Get-RulesWithPrefix $Prefix "ActiveStore").Count
    $result.removal_verified = ($result.prefix_left_persistent -eq 0) -and ($result.prefix_left_active -eq 0) -and
        (@($result.removed_names_absent | Where-Object { -not ($_.absent_persistent -and $_.absent_active) }).Count -eq 0)
    $result.times.rules_removed = (Now)
    "POST" | Set-Content -LiteralPath $phf
    $result.state_after = Save-State "after"
    try {
        $b = Get-Content -LiteralPath (Join-Path $Out "rules_before_PersistentStore.json") -Raw
        $a = Get-Content -LiteralPath (Join-Path $Out "rules_after_PersistentStore.json") -Raw
        $result.unrelated_rules_unchanged = ($a -ceq $b)
        $pb = (Get-Content -LiteralPath (Join-Path $Out "profiles_before_ActiveStore.json") -Raw) + (Get-Content -LiteralPath (Join-Path $Out "profiles_before_PersistentStore.json") -Raw)
        $pa = (Get-Content -LiteralPath (Join-Path $Out "profiles_after_ActiveStore.json") -Raw) + (Get-Content -LiteralPath (Join-Path $Out "profiles_after_PersistentStore.json") -Raw)
        $result.profiles_unchanged = ($pa -ceq $pb)
    } catch { $result.reason += " | state comparison error: $_" }
    if ($created.Count -gt 0) { $result.probe_step3 = Invoke-Probe 3 }
    $result.times.probe3_end = (Now)
    Start-Sleep -Seconds 2
    $result.monitor_stopped = Stop-Monitor $mon $stopf
    $good = $result.rules_verified -and $result.workload_exit -eq 0 -and $result.removal_verified -and
        $result.unrelated_rules_unchanged -and $result.profiles_unchanged -and (@($result.stray_after_workload).Count -eq 0)
    $result.status = $(if ($good) { "STAGE_COMPLETE" } else { "REVIEW_REQUIRED" })
    $result.finished = (Now)
    Write-Evidence "offline_firewall.json" $result
}
if ($result.status -eq "STAGE_COMPLETE") { exit 0 } else { exit 1 }
