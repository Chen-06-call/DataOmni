param(
    [Parameter(Mandatory=$true)][string]$InputFile,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
# 使用独立 Word 自动化实例验证实际分页；不会打开或保存用户的其他文档。
$reportInput = (Resolve-Path -LiteralPath $InputFile).Path
$reportOutput = [IO.Path]::GetFullPath($OutputDirectory)
[IO.Directory]::CreateDirectory($reportOutput) | Out-Null
$reportPdf = Join-Path $reportOutput ([IO.Path]::GetFileNameWithoutExtension($reportInput) + '.pdf')
$reportWord = $null
$reportDocument = $null
try {
    $reportWord = New-Object -ComObject Word.Application
    $reportWord.Visible = $false
    $reportWord.DisplayAlerts = 0
    $reportDocument = $reportWord.Documents.Open($reportInput, $false, $true)
    $reportDocument.Repaginate()
    $reportPages = $reportDocument.ComputeStatistics(2)
    $reportDocument.ExportAsFixedFormat($reportPdf, 17)
    @{ renderer='Microsoft Word'; pages=$reportPages; pdf=$reportPdf; input=$reportInput } |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $reportOutput 'word-render.json') -Encoding utf8
    Write-Output $reportPdf
}
finally {
    if ($null -ne $reportDocument) {
        $reportDocument.Close(0)
        [Runtime.InteropServices.Marshal]::FinalReleaseComObject($reportDocument) | Out-Null
    }
    if ($null -ne $reportWord) {
        $reportWord.Quit()
        [Runtime.InteropServices.Marshal]::FinalReleaseComObject($reportWord) | Out-Null
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
