# 北京行政区边界离线资源

在 `frontend/` 目录的 PowerShell 中执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-beijing-map.ps1
```

成功后生成 `beijing-districts.geojson`。Vue 会通过 `/maps/beijing-districts.geojson` 从本地提供地图边界，首页和区域地图共用，不再依赖运行时联网。

如果下载脚本受网络限制，可用浏览器打开：
https://github.com/anzhou99/GeoJsons/blob/main/110000_full.json
点击 Raw 下载，保存为本目录的 `beijing-districts.geojson`。不要只保存网页 HTML。

注意：此 GeoJSON 不是官方测绘数据，适合课程可视化演示。
