param([switch]$Startup)
$Name = "Dot"   # change this to rename the shortcut
$dir  = $PSScriptRoot
$exe  = Join-Path $dir "venv\Scripts\pythonw.exe"
if (-not (Test-Path $exe)) { Write-Host "Run 1_Setup.bat first."; exit 1 }

function New-DotShortcut($folder) {
    $ws = New-Object -ComObject WScript.Shell
    $s = $ws.CreateShortcut((Join-Path $folder "$Name.lnk"))
    $s.TargetPath = $exe
    $s.Arguments = '"' + (Join-Path $dir "main.py") + '"'
    $s.WorkingDirectory = $dir
    $s.IconLocation = (Join-Path $dir "dot.ico")
    $s.Description = $Name
    $s.Save()
    Write-Host "Created: $folder\$Name.lnk"
}

New-DotShortcut ([Environment]::GetFolderPath("Desktop"))
New-DotShortcut ([Environment]::GetFolderPath("Programs"))   # Start menu: press Win and type the name
if ($Startup) { New-DotShortcut ([Environment]::GetFolderPath("Startup")) }
