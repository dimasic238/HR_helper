param([switch]$Visible,[switch]$Hiring,[switch]$Admin,[switch]$MobileCandidate)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$kit=Join-Path (Split-Path $PSScriptRoot) 'JavaTools'
if(Test-Path "$kit\jdk21.0.13_1"){
    $env:JAVA_HOME="$kit\jdk21.0.13_1"
}
$mvn="$kit\apache-maven-3.9.9\bin\mvn.cmd"
$opts=@('-B','-ntp','test')
if(Test-Path $mvn){$opts+="-Dmaven.repo.local=$kit\m2"}else{$mvn='mvn.cmd'}
$env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1'
try {
    if((Invoke-RestMethod 'http://127.0.0.1:5781/api/v1/health' -TimeoutSec 5).status -ne 'ok'){throw 'Not ready'}
} catch {throw 'Start D:\VKR\START.cmd and try again.'}
if($Visible){$opts+='-Dheaded=true';$opts+='-Ddelay=240'}
if($Hiring){$opts+='-Dhire=true'}else{$opts+='-Dtest=PortalTest,MobileTest'}
if($MobileCandidate){$opts+='-DmobileCandidate=true'}
if($Admin -and !$env:HR_ADMIN_PASSWORD){
    $secure=Read-Host 'Local HR Helper admin password (Enter to skip)' -AsSecureString
    if($secure.Length){$env:HR_ADMIN_PASSWORD=[Net.NetworkCredential]::new('', $secure).Password}
}
$demoPath=Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'HR_helper-main\instance\qa-accounts.json'
if(Test-Path $demoPath){
    $accounts=Get-Content $demoPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $env:HR_DEMO_PASSWORD=$accounts.'hr.demo@example.com'
    $env:EMPLOYEE_DEMO_PASSWORD=$accounts.'qa.one@example.com'
}
$started=Get-Date
& $mvn @opts
$result=$LASTEXITCODE
$rows=foreach($file in Get-ChildItem 'target/surefire-reports/TEST-*.xml' -ErrorAction SilentlyContinue){
    if($file.LastWriteTime -lt $started){continue}
    [xml]$xml=Get-Content $file.FullName -Raw -Encoding UTF8
    foreach($test in $xml.testsuite.testcase){
        $status=if($test.SelectSingleNode('failure|error')){'FAIL'}elseif($test.SelectSingleNode('skipped')){'SKIP'}else{'PASS'}
        $name=[Net.WebUtility]::HtmlEncode($test.name)
        "<tr><td class='$status'>$status</td><td>$name</td><td>$($test.time) s</td></tr>"
    }
}
$title=if($result -eq 0){'Passed'}else{'Failed'}
$html="<meta charset='utf-8'><title>HR Helper UI</title><style>body{font:16px Segoe UI;background:#f2f6fa;color:#142c42;margin:6vw}table{background:white;border-collapse:collapse;width:100%}td{padding:16px;border-bottom:1px solid #dfe6ea}.PASS{color:#106957}.FAIL{color:#a12739}.SKIP{color:#946009}</style><h1>HR Helper / $title</h1><p>127.0.0.1:5781 &middot; $started</p><table>$($rows -join '')</table>"
Set-Content -LiteralPath 'report.html' -Value $html -Encoding UTF8
Write-Host "Report: $PSScriptRoot\report.html"
exit $result
