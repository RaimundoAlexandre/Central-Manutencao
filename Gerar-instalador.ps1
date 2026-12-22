# Ferramenta de desenvolvimento; o usuário final recebe apenas o Setup.exe.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$root = $PSScriptRoot
$log = Join-Path $root 'geracao.log'
$paths = @()
$cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($cmd) { $paths += $cmd.Source }
foreach ($base in @(${env:ProgramFiles(x86)}, $env:ProgramFiles, "$env:LOCALAPPDATA\Programs")) {
  if ($base) { foreach ($v in @('7','6')) { $paths += Join-Path $base "Inno Setup $v\ISCC.exe" } }
}
foreach ($key in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1')) {
  $loc=(Get-ItemProperty $key -ErrorAction SilentlyContinue).InstallLocation
  if ($loc) { $paths += Join-Path $loc 'ISCC.exe' }
}
$env:ISCC = $paths | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
if (-not $env:ISCC) {
  $r = [System.Windows.Forms.MessageBox]::Show('Instale o Inno Setup 6.3 ou superior uma unica vez para gerar o instalador. Abrir a pagina oficial?','WinOptimus - Preparacao','YesNo','Information')
  if ($r -eq 'Yes') { Start-Process 'https://jrsoftware.org/isdl.php' }
  exit 1
}
$form = New-Object Windows.Forms.Form
$form.Text = 'WinOptimus - Gerar instalador'
$form.ClientSize = New-Object Drawing.Size(460,155)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$label = New-Object Windows.Forms.Label
$label.SetBounds(18,18,424,55)
$label.Text = 'Preparando o instalador...'
$form.Controls.Add($label)
$bar = New-Object Windows.Forms.ProgressBar
$bar.SetBounds(18,76,424,24)
$bar.Style = 'Marquee'
$form.Controls.Add($bar)
$note = New-Object Windows.Forms.Label
$note.SetBounds(18,115,424,24)
$note.Text = 'A janela de comandos permanece oculta.'
$form.Controls.Add($note)
$bat = Join-Path $root 'Instalar.bat'
$arg = '/d /s /c ""' + $bat + '" > "' + $log + '" 2>&1"'
$proc = Start-Process -FilePath "$env:SystemRoot\System32\cmd.exe" -ArgumentList $arg -WorkingDirectory $root -WindowStyle Hidden -PassThru
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 600
$timer.Add_Tick({
  try {
    $stage = Get-Content -LiteralPath $log -Tail 100 -ErrorAction SilentlyContinue | Where-Object { $_ -match '^\[[1-5]/5\]' } | Select-Object -Last 1
    if ($stage) { $label.Text = $stage }
    if ($proc.HasExited) {
      $timer.Stop()
      $form.Close()
    }
  } catch {}
})
$form.Add_FormClosing({ param($sender,$e) if (-not $proc.HasExited) { $e.Cancel = $true } })
$timer.Start()
[void]$form.ShowDialog()
$proc.WaitForExit()
$setup = Join-Path $root 'release\WinOptimus-Setup.exe'
if ($proc.ExitCode -eq 0 -and (Test-Path -LiteralPath $setup -PathType Leaf)) {
  $answer = [System.Windows.Forms.MessageBox]::Show('Instalador gerado na pasta release. Deseja instalar agora?','WinOptimus','YesNo','Information')
  if ($answer -eq 'Yes') { Start-Process -FilePath $setup }
  else { Start-Process explorer.exe -ArgumentList ('"' + (Split-Path -Parent $setup) + '"') }
} else {
  $answer = [System.Windows.Forms.MessageBox]::Show('A geracao falhou. Deseja consultar o log de erro?','WinOptimus','YesNo','Error')
  if ($answer -eq 'Yes') { Start-Process notepad.exe -ArgumentList ('"' + $log + '"') }
  exit 1
}
