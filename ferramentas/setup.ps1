# Baixa as ferramentas de mod de Mega Drive para ferramentas\bin\ (fora do git).
# Fontes: releases oficiais no GitHub. Rode de novo para atualizar.
#   powershell -ExecutionPolicy Bypass -File ferramentas\setup.ps1            (tudo)
#   powershell -ExecutionPolicy Bypass -File ferramentas\setup.ps1 flips asl  (só alguns)
param([string[]]$Somente)

$ErrorActionPreference = 'Stop'
$bin = Join-Path $PSScriptRoot 'bin'
New-Item -ItemType Directory -Force $bin | Out-Null

# nome, repositório, regex do asset Windows, tipo (zip|exe)
$ferramentas = @(
    @{ n='flips';          repo='Sir-Walrus/Flips';              re='windows\.zip$';                 t='zip' }
    @{ n='asl';            repo='flamewing/asl-releases';        re='windows-x86_64.*\.zip$';        t='zip' }
    @{ n='clownassembler'; repo='Clownacy/clownassembler';       re='\.exe$';                        t='exe' }
    @{ n='clownmdemu';     repo='Clownacy/clownmdemu-frontend';  re='\.exe$';                        t='exe' }
    @{ n='clownmaped';     repo='Clownacy/ClownMapEd';           re='(?i)win.*\.(zip|exe)$|\.exe$';  t='auto' }
    @{ n='flex2';          repo='kirjavascript/Flex2';           re='(?i)win32-x64\.zip$';           t='zip' }
    @{ n='bizhawk';        repo='TASEmulators/BizHawk';          re='(?i)win-x64\.zip$';             t='zip' }
    @{ n='ghidra';         repo='NationalSecurityAgency/ghidra'; re='ghidra_.*_PUBLIC_.*\.zip$';     t='zip' }
    @{ n='ghidra_sega_ldr';repo='lab313ru/ghidra_sega_ldr';      re='\.zip$';                        t='keep' }
    @{ n='sgdk';           repo='Stephane-D/SGDK';               re='(?i)\.(zip|7z)$';               t='auto' }
    @{ n='md-modules';     repo='vladikcomper/md-modules';       re='\.zip$';                        t='zip' }
    @{ n='mame';           repo='mamedev/mame';                  re='^mame\d+b_x64\.exe$';           t='sfx' }
)

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest fica muito mais rápido

# Usa a API do GitHub; se bater no limite (60/h sem token), cai para as páginas
# HTML de release, que não têm esse limite.
function Get-Release($repo) {
    try {
        return Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest" -Headers @{ 'User-Agent' = 'md-mods-setup' }
    } catch {
        $r = Invoke-WebRequest "https://github.com/$repo/releases/latest" -UseBasicParsing -MaximumRedirection 5
        $tag = ($r.BaseResponse.ResponseUri.AbsolutePath -split '/tag/')[1]
        if (-not $tag) { throw "sem release em $repo" }
        $html = (Invoke-WebRequest "https://github.com/$repo/releases/expanded_assets/$tag" -UseBasicParsing).Content
        $assets = [regex]::Matches($html, 'href="(/[^"]+/releases/download/[^"]+)"') |
            ForEach-Object { $u = 'https://github.com' + $_.Groups[1].Value
                [pscustomobject]@{ name = [uri]::UnescapeDataString(($u -split '/')[-1]); browser_download_url = $u; size = 0 } } |
            Sort-Object name -Unique
        return [pscustomobject]@{ tag_name = [uri]::UnescapeDataString($tag); assets = @($assets) }
    }
}

foreach ($f in $ferramentas) {
    if ($Somente -and ($Somente -notcontains $f.n)) { continue }
    $dest = Join-Path $bin $f.n
    try {
        $rel = Get-Release $f.repo
        $marca = Join-Path $dest '.versao'
        if ((Test-Path $marca) -and ((Get-Content $marca) -eq $rel.tag_name)) {
            Write-Host "[ok]   $($f.n) $($rel.tag_name) já instalado"; continue
        }
        $assets = @($rel.assets | Where-Object { $_.name -match $f.re })
        if (-not $assets) {
            Write-Warning "$($f.n): nenhum asset casa com '$($f.re)'. Disponíveis: $(($rel.assets.name) -join ', ')"
            continue
        }
        New-Item -ItemType Directory -Force $dest | Out-Null
        foreach ($a in $assets) {
            $arq = Join-Path $dest $a.name
            Write-Host "[baixa] $($f.n) $($rel.tag_name): $($a.name)"
            Invoke-WebRequest $a.browser_download_url -OutFile $arq -UseBasicParsing
            Write-Host "        $([math]::Round((Get-Item $arq).Length/1MB,1)) MB"
            $ext = [IO.Path]::GetExtension($a.name).ToLower()
            if ($f.t -ne 'keep' -and $ext -eq '.zip') {
                Expand-Archive $arq -DestinationPath $dest -Force
                Remove-Item $arq
            } elseif ($f.t -eq 'sfx') {
                # instalador 7-Zip autoextraível do MAME: -o destino, -y sem perguntas
                & $arq "-o$dest" -y | Out-Null
                if ($LASTEXITCODE -eq 0) { Remove-Item $arq }
            } elseif ($f.t -ne 'keep' -and $ext -eq '.7z') {
                $7z = 'C:\Program Files\7-Zip\7z.exe'
                if (Test-Path $7z) { & $7z x $arq "-o$dest" -y | Out-Null } else { tar -xf $arq -C $dest }
                if ($LASTEXITCODE -eq 0) { Remove-Item $arq }
            }
        }
        Set-Content $marca $rel.tag_name -Encoding utf8
    } catch {
        Write-Warning "$($f.n): $($_.Exception.Message)"
    }
}

# Núcleo libretro do Genesis Plus GX (usado pelo mdtest.py para testes headless)
if (-not $Somente -or $Somente -contains 'libretro') {
    $lr = Join-Path $bin 'libretro'
    New-Item -ItemType Directory -Force $lr | Out-Null
    $zip = Join-Path $lr 'gpgx.zip'
    Write-Host '[baixa] libretro: genesis_plus_gx_libretro.dll (nightly do buildbot)'
    Invoke-WebRequest 'https://buildbot.libretro.com/nightly/windows/x86_64/latest/genesis_plus_gx_libretro.dll.zip' -OutFile $zip -UseBasicParsing
    Expand-Archive $zip $lr -Force; Remove-Item $zip
    # Variante widescreen (400 px), usada por projetos/urban-strike/testes/teste_wide.py
    $wide = Join-Path $lr 'wide'
    New-Item -ItemType Directory -Force $wide | Out-Null
    Write-Host '[baixa] libretro: genesis_plus_gx_wide_libretro.dll (nightly do buildbot)'
    Invoke-WebRequest 'https://buildbot.libretro.com/nightly/windows/x86_64/latest/genesis_plus_gx_wide_libretro.dll.zip' -OutFile $zip -UseBasicParsing
    Expand-Archive $zip $wide -Force; Remove-Item $zip
}

# PyGhidra (usado pelo mdghidra.py): vem dentro do Ghidra; instala offline
if (-not $Somente -or $Somente -contains 'ghidra') {
    $pg = Get-ChildItem (Join-Path $bin 'ghidra') -Recurse -Directory -Filter dist -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -like '*PyGhidra*pypkg*' } | Select-Object -First 1
    if ($pg) { Write-Host '[pip]  pyghidra'; python -m pip install -q --no-index --find-links $pg.FullName pyghidra }
}

# Renomeia o clownassembler estilo asm68k para o nome que as disassemblies esperam
$ca = Join-Path $bin 'clownassembler\clownassembler_asm68k.exe'
if (Test-Path $ca) { Copy-Item $ca (Join-Path $bin 'clownassembler\asm68k.exe') -Force }

Write-Host ''
Write-Host 'Instalação manual (sem release no GitHub):'
Write-Host '  BlastEm  -> https://www.retrodev.com/blastem/nightlies/ (blastem-win64-*.zip mais recente) em ferramentas\bin\blastem'
Write-Host '  Exodus   -> https://www.exodusemulator.com/ em ferramentas\bin\exodus'
Write-Host '  ImHex    -> winget install WerWolv.ImHex'
Write-Host '  JDK 25   -> winget install Microsoft.OpenJDK.25   (Ghidra 12 exige)'
Write-Host ''
Write-Host 'Obs.: o ghidra_sega_ldr publicado é para Ghidra 11 e abre diálogos que travam o modo sem janela.'
Write-Host '      Aplique ferramentas\ghidra_sega_ldr-ghidra12.patch na fonte e recompile (docs\ferramentas.md).'
