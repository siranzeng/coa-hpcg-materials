param([Parameter(Mandatory=$true)][string]$ProjectPath, [Parameter(Mandatory=$true)][string]$EvidenceDirectory)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$csv = Join-Path $EvidenceDirectory 'host-power-samples.csv'
$powerLog = Join-Path $EvidenceDirectory 'host-power.log'
$utf8 = [Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllText($csv, "timestamp,power_line_status" + [char]10, $utf8)
function Log-Power([string]$Label) {
    $status = [string][System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus
    $scheme = powercfg.exe /GetActiveScheme | Out-String
    [IO.File]::AppendAllText($powerLog, "$Label $(Get-Date -Format o)" + [char]10 + "PowerLineStatus=$status" + [char]10 + $scheme, $utf8)
    if ($scheme -notmatch '381b4222-f694-41f0-9685-ff5bb260df2e') {
        throw "The Windows power plan differs from Balanced at $Label."
    }
}
function Sample-Line {
    $status = [string][System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus
    [IO.File]::AppendAllText($csv, "$(Get-Date -Format o),$status" + [char]10, $utf8)
}
Log-Power 'start'
Sample-Line
$exp = "$ProjectPath/materials/experiments"
$process = [Diagnostics.Process]::new()
$process.StartInfo.FileName = 'wsl.exe'
$process.StartInfo.UseShellExecute = $false
$process.StartInfo.CreateNoWindow = $true
$arguments = @('-d', 'Ubuntu-24.04', '-u', 'zengsitian', '--exec', 'python3',
    "$ProjectPath/core/course/compare_symgs_wavefront.py", "$ProjectPath/build/hpcg-build-qtjmtwb4/build/bin/xhpcg",
    "$exp/compact-csr/raw", "$exp/symgs-wavefront/wavefront_observer.cpp", "$exp/symgs-wavefront/raw",
    '--wavefront-revision', '1bacbe75f325e878ce11db91d7660014d943942d')
foreach ($item in $arguments) { [void]$process.StartInfo.ArgumentList.Add($item) }
[void]$process.Start()
while (-not $process.WaitForExit(2000)) { Sample-Line }
$exitCode = $process.ExitCode
$process.Dispose()
Sample-Line
Log-Power 'end'
$policies = @(Import-Csv -LiteralPath $csv | Select-Object -ExpandProperty power_line_status -Unique)
$policies
if ($exitCode -ne 0) { exit $exitCode }
if ($policies.Count -ne 1 -or $policies[0] -notin @('Online', 'Offline')) {
    throw 'The power line changed while the timed runs were executing.'
}
