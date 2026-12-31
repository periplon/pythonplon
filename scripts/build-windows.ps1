#Requires -Version 7.0
<#
.SYNOPSIS
  Compile cross-emitted Windows MSVC LLVM IR shards into pythonplon.exe,
  verify PE32+ x64 headers & strict Windows/MSVC DLL imports, run live Windows
  standalone smoke tests + Tier-1 conformance, and package a deterministic .zip.
#>
param(
    [Parameter(Mandatory = $true)][string]$IrDir,
    [string]$Version = "",
    [string]$OutDir = "dist",
    [long]$SourceDateEpoch = 0
)

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false
Set-StrictMode -Version Latest

$RootDir = Split-Path -Parent $PSScriptRoot
$ResolvedIrDir = [System.IO.Path]::GetFullPath((Resolve-Path -LiteralPath $IrDir).Path)
$ResolvedOutDir = if ([System.IO.Path]::IsPathRooted($OutDir)) {
    [System.IO.Path]::GetFullPath($OutDir)
} else {
    [System.IO.Path]::GetFullPath((Join-Path (Get-Location).Path $OutDir))
}

function Assert-PathInside {
    param([string]$BaseDir, [string]$CandidatePath, [string]$Label, [switch]$AllowBaseDir)
    $baseTrimmed = [System.IO.Path]::GetFullPath($BaseDir).TrimEnd('\', '/')
    $baseFull = $baseTrimmed + '\'
    $candFull = [System.IO.Path]::GetFullPath($CandidatePath)
    $inside = $candFull.StartsWith($baseFull, [System.StringComparison]::OrdinalIgnoreCase) -or
              ($AllowBaseDir -and $candFull.Equals($baseTrimmed, [System.StringComparison]::OrdinalIgnoreCase))
    if (-not $inside) {
        throw "Path traversal rejected for ${Label}: '$CandidatePath' escapes '$BaseDir'"
    }
    return $candFull
}

function Assert-SafeCflag {
    param([string]$Flag, [string]$Source)
    # Strict case-sensitive allowlist of portable clang codegen/warning flags
    # (blocks -o*, -d*, -fplugin, -Xclang, @rsp, -B, non-generic -march/-mcpu, etc.).
    $allowed = '^(?:-O[0-3sz]|-g(?:0|line-tables-only)?|-w|-ffp-contract=off|-ffunction-sections|-fdata-sections|-faddrsig|-fms-runtime-lib=dll|-ffile-compilation-dir=\.|-fdebug-compilation-dir=\.|-f(?:no-)?(?:strict-aliasing|omit-frame-pointer|exceptions|rtti|merge-all-constants)|-fwrapv|-fPI[CE]|-mno-incremental-linker-compatible|-Wno-[A-Za-z0-9_-]+|-Werror=[A-Za-z0-9_-]+(?:=[0-9]+)?|-Wframe-larger-than=[0-9]+|--target=x86_64-pc-windows-msvc|-m(?:cpu|arch|tune)=(?:x86-64|generic)|-mno-[A-Za-z0-9._-]+|-std=[A-Za-z0-9+]+|-D[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.-]+)?)$'
    if ($Flag -cnotmatch $allowed) {
        throw "Disallowed compiler flag in ${Source}: '$Flag'"
    }
}

function Invoke-CaptureText {
    param([string]$ExePath, [string[]]$Arguments)
    $out = & $ExePath @Arguments
    $rc = $LASTEXITCODE
    $text = (($out | ForEach-Object { "$_" }) -join "`n").Trim()
    return [PSCustomObject]@{ ExitCode = $rc; Text = $text }
}

Push-Location -LiteralPath $RootDir
try {
    if ([string]::IsNullOrWhiteSpace($env:LIB)) {
        throw "MSVC LIB environment variable is not set; initialize Visual Studio DevShell before running build-windows.ps1"
    }

    if (-not $Version) {
        $pkg = Get-Content -LiteralPath "package.blood" -Raw
        if ($pkg -match 'version:\s*"([^"]+)"') {
            $Version = $Matches[1]
        } else {
            throw "Cannot parse version from package.blood"
        }
    }
    $Version = $Version.TrimStart("v")
    if ($Version -notmatch '^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$') {
        throw "Invalid version string: '$Version'"
    }

    if ($SourceDateEpoch -le 0) {
        $gitTs = (& git log -1 --format=%ct 2>$null)
        if ($LASTEXITCODE -eq 0 -and "$gitTs" -match '^\d+$') {
            $SourceDateEpoch = [long]$gitTs
        } else {
            $SourceDateEpoch = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        }
    }

    # Dynamically locate LLVM toolchain (avoiding MSYS2/MinGW/Cygwin pollution on PATH).
    $llvmCandidates = [System.Collections.Generic.List[string]]::new()
    if (-not [string]::IsNullOrWhiteSpace($env:LLVM_BIN_DIR)) {
        $llvmCandidates.Add($env:LLVM_BIN_DIR)
    }
    if (-not [string]::IsNullOrWhiteSpace($env:VSINSTALLDIR)) {
        $llvmCandidates.Add((Join-Path $env:VSINSTALLDIR "VC\Tools\Llvm\x64\bin"))
    }
    $vswhere = "C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path -LiteralPath $vswhere) {
        $vsInstalls = @(& $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)
        foreach ($vi in $vsInstalls) {
            if (-not [string]::IsNullOrWhiteSpace($vi)) {
                $llvmCandidates.Add((Join-Path $vi "VC\Tools\Llvm\x64\bin"))
            }
        }
    }
    $llvmCandidates.Add("C:\Program Files\LLVM\bin")

    $llvmBin = $llvmCandidates | Where-Object {
        (Test-Path -LiteralPath (Join-Path $_ "clang.exe")) -and
        (Test-Path -LiteralPath (Join-Path $_ "lld-link.exe")) -and
        (Test-Path -LiteralPath (Join-Path $_ "llvm-readobj.exe"))
    } | Select-Object -First 1

    if (-not $llvmBin) {
        $clangCmd = Get-Command clang.exe -ErrorAction SilentlyContinue
        if ($clangCmd) {
            $cand = Split-Path -Parent $clangCmd.Source
            if (($cand -notmatch '(?i)(msys|mingw|cygwin)') -and
                (Test-Path -LiteralPath (Join-Path $cand "lld-link.exe")) -and
                (Test-Path -LiteralPath (Join-Path $cand "llvm-readobj.exe"))) {
                $llvmBin = $cand
            }
        }
    }
    if (-not $llvmBin) {
        throw "Could not find MSVC-compatible LLVM toolchain (clang.exe, lld-link.exe, llvm-readobj.exe)"
    }

    $clang       = Join-Path $llvmBin "clang.exe"
    $lldLink     = Join-Path $llvmBin "lld-link.exe"
    $llvmReadobj = Join-Path $llvmBin "llvm-readobj.exe"
    Write-Host "==> Using LLVM from $llvmBin"
    & $clang --version | Select-Object -First 1

    $manifestPath = Assert-PathInside -BaseDir $ResolvedIrDir -CandidatePath (Join-Path $ResolvedIrDir "MANIFEST.txt") -Label "MANIFEST.txt"
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "Missing MANIFEST.txt in $ResolvedIrDir"
    }
    $manifestLines = @(Get-Content -LiteralPath $manifestPath)

    # Parse ordered .ll shard list from MANIFEST.txt with strict filename & containment checks.
    $llPaths = @()
    foreach ($line in $manifestLines) {
        if ($line -match '^([A-Za-z0-9._-]+\.ll) [0-9]') {
            $p = Assert-PathInside -BaseDir $ResolvedIrDir -CandidatePath (Join-Path $ResolvedIrDir $Matches[1]) -Label "IR shard"
            if (-not (Test-Path -LiteralPath $p)) { throw "Shard listed in MANIFEST.txt missing: $p" }
            $llPaths += $p
        }
    }
    if ($llPaths.Count -eq 0) {
        $llPaths = @(Get-ChildItem -LiteralPath $ResolvedIrDir -Filter "*.ll" | Sort-Object Name | ForEach-Object { $_.FullName })
    }
    if ($llPaths.Count -eq 0) {
        throw "No .ll shards found in $ResolvedIrDir"
    }

    # Parse and strictly validate cflags from MANIFEST.txt.
    $cflagsLine = ($manifestLines | Where-Object { $_ -like "cflags: *" } | Select-Object -First 1)
    $irCflags = @()
    if ($cflagsLine) {
        $irCflags = @($cflagsLine.Substring(8).Trim() -split "\s+" | Where-Object { $_ -ne "" })
    }
    if ($irCflags.Count -eq 0) {
        $irCflags = @("-O3", "-Wno-override-module", "-fms-runtime-lib=dll", "--target=x86_64-pc-windows-msvc")
    }
    if (-not ($irCflags -contains "-Wno-override-module")) { $irCflags += "-Wno-override-module" }
    if (-not ($irCflags -contains "-fms-runtime-lib=dll")) { $irCflags += "-fms-runtime-lib=dll" }
    if (-not ($irCflags | Where-Object { $_ -like "--target=*" })) { $irCflags += "--target=x86_64-pc-windows-msvc" }
    foreach ($f in $irCflags) { Assert-SafeCflag -Flag $f -Source "MANIFEST.txt cflags" }
    Write-Host ("==> Compiling $($llPaths.Count) LLVM IR shards with flags: " + ($irCflags -join " "))

    $tempBase = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } else { [System.IO.Path]::GetTempPath() }
    $work     = Join-Path $tempBase ("pythonplon-win-" + [Guid]::NewGuid().ToString("N"))
    $objDir   = Join-Path $work "obj"
    New-Item -ItemType Directory -Force -Path $objDir, $ResolvedOutDir | Out-Null

    try {
        $compileErrors = [System.Collections.Concurrent.ConcurrentBag[string]]::new()
        $llPaths | ForEach-Object -ThrottleLimit ([Environment]::ProcessorCount) -Parallel {
            $ErrorActionPreference = "Stop"
            $base = [System.IO.Path]::GetFileNameWithoutExtension($_)
            $obj  = Join-Path $using:objDir ($base + ".obj")
            $flags = @($using:irCflags)
            $errs = $using:compileErrors
            & $using:clang -c @flags $_ -o $obj
            if ($LASTEXITCODE -ne 0) {
                $errs.Add("clang.exe failed on $_ (exit $LASTEXITCODE)")
            }
        }
        if ($compileErrors.Count -gt 0) {
            throw ($compileErrors.ToArray() -join "`n")
        }

        # Compile any staged native C sources listed in MANIFEST.txt (strictly confined inside $ResolvedIrDir).
        $nativeSrcs = @()
        foreach ($line in $manifestLines) {
            if ($line -match '^native-src: ([^ ]+) [0-9]') {
                $rel = $Matches[1]
                if ($rel.StartsWith("/") -or $rel.StartsWith("\") -or $rel -match '^[A-Za-z]:' -or $rel -match '(^|[/\\])\.\.([/\\]|$)') {
                    throw "Unsafe native-src path in MANIFEST.txt: '$rel'"
                }
                $resolvedSrc = Assert-PathInside -BaseDir $ResolvedIrDir -CandidatePath (Join-Path $ResolvedIrDir ($rel.Replace("/", "\"))) -Label "native-src"
                if (-not (Test-Path -LiteralPath $resolvedSrc)) { throw "Missing native source: $resolvedSrc" }
                $nativeSrcs += [PSCustomObject]@{ Rel = $rel; FullPath = $resolvedSrc }
            }
        }
        if ($nativeSrcs.Count -gt 0) {
            $nativeCflagsLine = ($manifestLines | Where-Object { $_ -like "native-cflags: *" } | Select-Object -First 1)
            $rawNativeCflags = @()
            if ($nativeCflagsLine) {
                $rawNativeCflags = @($nativeCflagsLine.Substring(15).Trim() -split "\s+" | Where-Object { $_ -ne "" })
            }
            if ($rawNativeCflags.Count -eq 0) {
                $rawNativeCflags = @("-O3", "-fms-runtime-lib=dll", "--target=x86_64-pc-windows-msvc")
            }
            if (-not ($rawNativeCflags -contains "-fms-runtime-lib=dll")) { $rawNativeCflags += "-fms-runtime-lib=dll" }
            if (-not ($rawNativeCflags | Where-Object { $_ -like "--target=*" })) { $rawNativeCflags += "--target=x86_64-pc-windows-msvc" }

            $nativeCflags = @()
            for ($i = 0; $i -lt $rawNativeCflags.Count; $i++) {
                $tok = $rawNativeCflags[$i]
                if ($tok -eq "-I" -and ($i + 1) -lt $rawNativeCflags.Count) {
                    $i++
                    $inc = $rawNativeCflags[$i]
                    if ([System.IO.Path]::IsPathRooted($inc) -or $inc -match '(^|[/\\])\.\.([/\\]|$)') {
                        throw "Unsafe -I include path in MANIFEST.txt: '$inc'"
                    }
                    $incFull = Assert-PathInside -BaseDir $ResolvedIrDir -CandidatePath (Join-Path $ResolvedIrDir ($inc.Replace("/", "\"))) -Label "native -I" -AllowBaseDir
                    $nativeCflags += "-I"
                    $nativeCflags += $incFull
                } elseif ($tok.StartsWith("-I") -and $tok.Length -gt 2) {
                    $inc = $tok.Substring(2)
                    if ([System.IO.Path]::IsPathRooted($inc) -or $inc -match '(^|[/\\])\.\.([/\\]|$)') {
                        throw "Unsafe -I include path in MANIFEST.txt: '$inc'"
                    }
                    $incFull = Assert-PathInside -BaseDir $ResolvedIrDir -CandidatePath (Join-Path $ResolvedIrDir ($inc.Replace("/", "\"))) -Label "native -I" -AllowBaseDir
                    $nativeCflags += ("-I" + $incFull)
                } else {
                    Assert-SafeCflag -Flag $tok -Source "MANIFEST.txt native-cflags"
                    $nativeCflags += $tok
                }
            }

            Write-Host "==> Compiling $($nativeSrcs.Count) native C source(s)"
            $nativeErrors = [System.Collections.Concurrent.ConcurrentBag[string]]::new()
            $nativeSrcs | ForEach-Object -ThrottleLimit ([Environment]::ProcessorCount) -Parallel {
                $ErrorActionPreference = "Stop"
                $cname = ($_.Rel -replace '[/\\:]', '_')
                $obj = Join-Path $using:objDir ("native_" + $cname + ".obj")
                $flags = @($using:nativeCflags)
                $errs = $using:nativeErrors
                & $using:clang -c @flags $_.FullPath -o $obj
                if ($LASTEXITCODE -ne 0) {
                    $errs.Add("clang.exe failed on native source $($_.Rel) (exit $LASTEXITCODE)")
                }
            }
            if ($nativeErrors.Count -gt 0) {
                throw ($nativeErrors.ToArray() -join "`n")
            }
        }

        $objs = @(Get-ChildItem -LiteralPath $objDir -Filter "*.obj" | Sort-Object Name | ForEach-Object { $_.FullName })
        $resFiles = @(Get-ChildItem -LiteralPath $ResolvedIrDir -Filter "*.res" -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object { $_.FullName })
        $linkInputs = @($objs + $resFiles)

        $rsp = Join-Path $work "link.rsp"
        $rspLines = @($linkInputs | ForEach-Object { '"' + ($_.Replace("\", "/").Replace('"', '\"')) + '"' })
        [System.IO.File]::WriteAllText($rsp, (($rspLines -join "`n") + "`n"), [System.Text.UTF8Encoding]::new($false))

        $exe = Join-Path $work "pythonplon.exe"
        $winLibs = [System.Collections.Generic.List[string]]@(
            "kernel32.lib", "synchronization.lib", "bcrypt.lib", "ws2_32.lib",
            "advapi32.lib", "ntdll.lib", "userenv.lib", "shell32.lib",
            "legacy_stdio_definitions.lib", "oldnames.lib",
            "msvcrt.lib", "ucrt.lib", "vcruntime.lib"
        )
        # Honor any explicit safe .lib entries declared by MANIFEST.txt (fail closed on malformed tokens)
        foreach ($line in $manifestLines) {
            if ($line -like "libs: *") {
                foreach ($lib in ($line.Substring(6).Trim() -split "\s+" | Where-Object { $_ -ne "" })) {
                    if ($lib -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]*\.lib$') {
                        throw "Disallowed library entry in MANIFEST.txt libs: '$lib'"
                    }
                    if (-not $winLibs.Contains($lib)) {
                        $winLibs.Add($lib)
                    }
                }
            }
        }

        Write-Host "==> Linking $exe with lld-link.exe"
        & $lldLink /NOLOGO /Brepro /SUBSYSTEM:CONSOLE /MACHINE:X64 /STACK:8388608 `
            /NODEFAULTLIB:libcmt /OPT:REF /OPT:SAFEICF /DEBUG:NONE `
            "/OUT:$exe" "@$rsp" @winLibs
        if ($LASTEXITCODE -ne 0) {
            throw "lld-link.exe failed (exit $LASTEXITCODE)"
        }

        # Verify PE32+ x64 binary header with bounds checks (MZ, PE\0\0, machine 0x8664, magic 0x020B)
        $bytes = [System.IO.File]::ReadAllBytes($exe)
        if ($bytes.Length -lt 0x40) { throw "PE image too small ($($bytes.Length) bytes)" }
        $peOff = [System.BitConverter]::ToInt32($bytes, 0x3C)
        if ($peOff -lt 0 -or $bytes.Length -lt ($peOff + 26)) { throw "Invalid PE header offset: $peOff" }
        $isPeSig = ($bytes[$peOff] -eq 0x50 -and $bytes[$peOff + 1] -eq 0x45 -and $bytes[$peOff + 2] -eq 0x00 -and $bytes[$peOff + 3] -eq 0x00)
        $machine = [System.BitConverter]::ToUInt16($bytes, $peOff + 4)
        $magic = [System.BitConverter]::ToUInt16($bytes, $peOff + 24)
        if ($bytes[0] -ne 0x4D -or $bytes[1] -ne 0x5A -or -not $isPeSig -or $machine -ne 0x8664 -or $magic -ne 0x020B) {
            throw "Invalid PE32+ x64 image: $exe"
        }

        # Strict Windows/MSVC CRT DLL allowlist gate (fail-closed on empty output or unexpected DLLs)
        Write-Host "==> Checking COFF DLL imports against strict Windows/MSVC allowlist"
        $readobjOut = & $llvmReadobj --coff-imports $exe
        if ($LASTEXITCODE -ne 0) { throw "llvm-readobj.exe failed (exit $LASTEXITCODE)" }
        $dlls = @($readobjOut |
            Select-String -Pattern '^\s*Name:\s+(.+?)\s*$' |
            ForEach-Object { $_.Matches[0].Groups[1].Value.Trim() } |
            Sort-Object -Unique)
        if ($dlls.Count -eq 0) {
            throw "COFF DLL import parser returned 0 DLLs; refusing fail-open verification"
        }
        foreach ($d in $dlls) { Write-Host "    import: $d" }
        $allowedDllRegex = '^(?i)(KERNEL32|ADVAPI32|BCRYPT|BCRYPTPRIMITIVES|WS2_32|NTDLL|USERENV|SHELL32|OLE32|WINMM|IPHLPAPI|SYNCHRONIZATION|VCRUNTIME140(_1)?|MSVCP140|ucrtbase|api-ms-win-[A-Za-z0-9.-]+|ext-ms-win-[A-Za-z0-9.-]+)\.dll$'
        $unexpected = @($dlls | Where-Object { $_ -notmatch $allowedDllRegex })
        if ($unexpected.Count -gt 0) {
            throw "Unexpected non-Windows/non-MSVC DLL import(s): $($unexpected -join ', ')"
        }
        Write-Host "    Verified PE32+ x64 ($($bytes.Length) bytes, $($dlls.Count) allowed Windows/MSVC DLL imports)"

        Write-Host "==> Running live standalone Windows smoke tests"
        $prevStdlib = $env:PYTHONPLON_STDLIB
        $env:PYTHONPLON_STDLIB = (Join-Path $work "no-stdlib")
        try {
            $r = Invoke-CaptureText -ExePath $exe -Arguments @("--version")
            if ($r.ExitCode -ne 0 -or $r.Text -ne "Python 3.9.6 (pythonplon)") {
                throw "Unexpected --version output: '$($r.Text)' (exit $($r.ExitCode))"
            }
            $r = Invoke-CaptureText -ExePath $exe -Arguments @("-V")
            if ($r.ExitCode -ne 0 -or $r.Text -ne "Python 3.9.6 (pythonplon)") {
                throw "Unexpected -V output: '$($r.Text)' (exit $($r.ExitCode))"
            }
            $r = Invoke-CaptureText -ExePath $exe -Arguments @("-c", "print(sum(i * i for i in range(10)))")
            if ($r.ExitCode -ne 0 -or $r.Text -ne "285") {
                throw "Unexpected -c output: '$($r.Text)' (exit $($r.ExitCode))"
            }
            $r = Invoke-CaptureText -ExePath $exe -Arguments @("-c", "print(2 ** 128)")
            if ($r.ExitCode -ne 0 -or $r.Text -ne "340282366920938463463374607431768211456") {
                throw "Unexpected BigInt output: '$($r.Text)' (exit $($r.ExitCode))"
            }

            $shimCode = @'
import math, re, hashlib, os, zlib, _thread
assert len(os.urandom(16)) == 16
m = re.match(r"(\w+)=(\d+)", "k=42")
assert zlib.decompress(zlib.compress(b"pythonplon")) == b"pythonplon"
done = _thread.allocate_lock()
done.acquire()
res = []
def worker():
    res.append(7)
    done.release()
_thread.start_new_thread(worker, ())
done.acquire()
h = hashlib.sha256(b"ok").hexdigest()[:8]
print(f"{math.isqrt(144)}:{m.group(1)}:{m.group(2)}:{h}:{res[0]}")
'@
            $r = Invoke-CaptureText -ExePath $exe -Arguments @("-c", $shimCode)
            if ($r.ExitCode -ne 0 -or $r.Text -ne "12:k:42:2689367b:7") {
                throw "Unexpected shim/thread output: '$($r.Text)' (exit $($r.ExitCode))"
            }

            # File execution + sys.argv + host filesystem write/read (relative path in $work)
            $scriptPath = Join-Path $work "hello.py"
            $helloCode = @'
import sys
with open("win_probe.txt", "w") as f:
    f.write("hello-win-fs")
with open("win_probe.txt", "r") as f:
    print(f.read(), sys.argv[1])
'@
            [System.IO.File]::WriteAllText($scriptPath, $helloCode, [System.Text.UTF8Encoding]::new($false))
            Push-Location -LiteralPath $work
            try {
                $r = Invoke-CaptureText -ExePath $exe -Arguments @($scriptPath, "win-ok")
            } finally {
                Pop-Location
            }
            if ($r.ExitCode -ne 0 -or $r.Text -ne "hello-win-fs win-ok") {
                throw "File execution/FS smoke failed: '$($r.Text)' (exit $($r.ExitCode))"
            }

            # Error exit codes: --max-steps (1), missing -c arg (64), missing file (2), syntax error (1)
            & $exe --max-steps 50 -c "while True: pass" 2>$null | Out-Null
            if ($LASTEXITCODE -ne 1) { throw "Expected exit 1 on --max-steps limit, got $LASTEXITCODE" }
            & $exe -c 2>$null | Out-Null
            if ($LASTEXITCODE -ne 64) { throw "Expected exit 64 on missing -c arg, got $LASTEXITCODE" }
            & $exe (Join-Path $work "missing.py") 2>$null | Out-Null
            if ($LASTEXITCODE -ne 2) { throw "Expected exit 2 on missing file, got $LASTEXITCODE" }
            & $exe -c "def (" 2>$null | Out-Null
            if ($LASTEXITCODE -ne 1) { throw "Expected exit 1 on syntax error, got $LASTEXITCODE" }
        } finally {
            if ($null -eq $prevStdlib) {
                Remove-Item Env:PYTHONPLON_STDLIB -ErrorAction SilentlyContinue
            } else {
                $env:PYTHONPLON_STDLIB = $prevStdlib
            }
        }

        Write-Host "==> Running Tier-1 conformance suite on Windows"
        & python tests/tools/oracle.py --bin $exe --tier t1
        if ($LASTEXITCODE -ne 0) {
            throw "Tier-1 conformance suite failed on Windows (exit $LASTEXITCODE)"
        }

        Write-Host "==> Packaging deterministic Windows ZIP archive"
        $pkgName = "pythonplon-$Version-windows-x86_64"
        $archive = Join-Path $ResolvedOutDir "$pkgName.zip"
        $pkgArgs = @(
            "scripts/package-archive.py",
            "--format", "zip",
            "--root-name", $pkgName,
            "--mtime", "$SourceDateEpoch",
            "--out", $archive,
            "--exec", "${exe}:pythonplon.exe",
            "--file", "README.md:README.md"
        )
        if (Test-Path -LiteralPath "LICENSE") {
            $pkgArgs += @("--file", "LICENSE:LICENSE")
        }
        & python @pkgArgs
        if ($LASTEXITCODE -ne 0) {
            throw "package-archive.py failed (exit $LASTEXITCODE)"
        }
        Write-Host "==> Done: $archive"
    } finally {
        if (Test-Path -LiteralPath $work) {
            Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
} finally {
    Pop-Location
}
