# Run from the frontend directory: powershell -ExecutionPolicy Bypass -File .\scripts\install-beijing-map.ps1
# Downloads a Beijing district GeoJSON into the static assets served by Vue.
$ErrorActionPreference = 'Stop'
$targetDirectory = Join-Path $PSScriptRoot '..\public\maps'
New-Item -ItemType Directory -Path $targetDirectory -Force | Out-Null
$target = Join-Path $targetDirectory 'beijing-districts.geojson'
$temporary = "$target.tmp"
$urls = @(
  'https://raw.githubusercontent.com/anzhou99/GeoJsons/main/110000_full.json',
  'https://geo.datav.aliyun.com/areas_v3/bound/110000_full.json'
)
foreach ($url in $urls) {
  try {
    Write-Host "Downloading Beijing district map: $url"
    Invoke-WebRequest -Uri $url -OutFile $temporary -UseBasicParsing -TimeoutSec 30
    $data = Get-Content -Path $temporary -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($data.type -ne 'FeatureCollection' -or $data.features.Count -lt 12) {
      throw 'Downloaded JSON does not contain Beijing districts.'
    }
    Move-Item -Path $temporary -Destination $target -Force
    Write-Host "OK: $target ($($data.features.Count) districts)" -ForegroundColor Green
    exit 0
  } catch {
    Write-Warning $_.Exception.Message
    Remove-Item -Path $temporary -ErrorAction SilentlyContinue
  }
}
Write-Error 'All download sources failed. Download 110000_full.json in a browser and save as frontend/public/maps/beijing-districts.geojson.'
exit 1
