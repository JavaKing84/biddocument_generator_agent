# Windows 内置 OCR（zh-Hans-CN）批量识别图片文字
# 用途：企业 docx 多为扫描件，文字层为空；导出 word/media 图片后用它识读证书、截图。
# 用法：powershell -ExecutionPolicy Bypass -File ocr_images.ps1 -Dir .\work\media -OutFile .\work\ocr.txt
param([string]$Dir, [string]$OutFile, [int]$MaxWidth = 2600)

Add-Type -AssemblyName System.Runtime.WindowsRuntime | Out-Null
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]

function Await($op, $type) {
    $t = $asTaskGeneric.MakeGenericMethod($type).Invoke($null, @($op))
    $t.Wait(-1) | Out-Null
    $t.Result
}

[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.StorageFile, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapTransform, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null

# 优先中文简体；装不上时回落到用户配置语言
$engine = $null
try { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('zh-Hans-CN')) } catch {}
if (-not $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $engine) { throw 'OCR engine unavailable: 请在 Windows 设置-语言 中安装中文(简体)OCR 组件' }

$files = Get-ChildItem -Path $Dir -File | Where-Object { $_.Extension -match '\.(png|jpg|jpeg|bmp)$' } | Sort-Object Name
if (-not $files) { throw "目录下没有图片：$Dir" }
$sb = New-Object System.Text.StringBuilder

foreach ($f in $files) {
    try {
        $sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
        $stream = Await ($sf.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        # 放大到不超过 MaxWidth，提高小字号证书的识别率
        $transform = New-Object Windows.Graphics.Imaging.BitmapTransform
        if ($decoder.PixelWidth -gt $MaxWidth) {
            $ratio = $MaxWidth / $decoder.PixelWidth
            $transform.ScaledWidth = [uint32]$MaxWidth
            $transform.ScaledHeight = [uint32]($decoder.PixelHeight * $ratio)
            $transform.InterpolationMode = [Windows.Graphics.Imaging.BitmapInterpolationMode]::Fant
            $bitmap = Await ($decoder.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,
                    [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied, $transform,
                    [Windows.Graphics.Imaging.ExifOrientationMode]::IgnoreExifOrientation,
                    [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
        } else {
            $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        }
        $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        [void]$sb.AppendLine("===== $($f.Name) [$($decoder.PixelWidth)x$($decoder.PixelHeight)] =====")
        foreach ($line in $result.Lines) { [void]$sb.AppendLine($line.Text) }
        $bitmap.Dispose()
        $stream.Dispose()
    } catch {
        [void]$sb.AppendLine("===== $($f.Name) [OCR ERROR] =====")
        [void]$sb.AppendLine("$($_.Exception.Message)")
    }
}

$dirObj = Split-Path $OutFile -Parent
if ($dirObj -and -not (Test-Path $dirObj)) { New-Item -ItemType Directory -Force -Path $dirObj | Out-Null }
[System.IO.File]::WriteAllText($OutFile, $sb.ToString(), (New-Object System.Text.UTF8Encoding $false))
Write-Output "OCR done: $($files.Count) images -> $OutFile"
