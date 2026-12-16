# SkyGuard 竞赛提交目录说明

> 本目录存放华为 ICT 创新赛交付材料。完整第一版总归档索引（含论文初版与实验证据）见 [`docs/ARCHIVE_V1_20261215.md`](../docs/ARCHIVE_V1_20261215.md)。

---

## 一、2026-12-15 初赛第一版归档（当前主交付）

| 交付项 | 文件 | 大小 | 说明 |
| --- | --- | ---: | --- |
| 技术设计说明书（定稿） | `SkyGuard_项目技术设计说明书.docx` / `.pdf` | 10.54 MB / 2.36 MB | 20 页学术工程版（Preset A，Word COM 刷新目录导出）；`.gitignore` 本地留存，哈希见下方清单 |
| 答辩汇报 PPT（定稿） | `SkyGuard_项目答辩汇报PPT.pptx` / `.pdf` | 25.90 MB / 5.87 MB | `.gitignore` 本地留存，哈希见下方清单 |
| 演示视频（1080p） | `video/SkyGuard_Demo_1080p.mp4`、`video/SkyGuard_Demo_NoVoice_1080p.mp4` | 49.21 MB / 42.68 MB | `.gitignore` 本地留存；字幕 `SkyGuard_Demo_Subtitles.srt` 与分镜稿 `STORYBOARD_AND_SCRIPT.md` 纳入 Git |
| 事实核验清单 | [`设计文档事实核验清单.md`](设计文档事实核验清单.md) | 15.1 KB | 逐项核对证据路径、边界限定词与排版门禁 |
| 最终插图与截图 | `figures/`（13 文件）、`screenshots/`（8 文件）、`screenshots_annotated/`（6 文件） | 10.03 MB / 2.95 MB / 2.86 MB | 中间候选稿、早期图生图切片与旧截图备份已彻底清理 |
| 官方报名模板 | `official_template/` | 25.1 KB | 仅本地留存（`.gitignore` 排除，避免填写队伍联系方式后误提交） |
| 完整性校验清单 | [`SHA256SUMS_V1_20261215.txt`](SHA256SUMS_V1_20261215.txt) | 39 项 | 覆盖全部第一版定稿文件（含本地大文件与入库素材） |

### 复现与校验命令

```powershell
# 核验第一版 39 项文件 SHA-256
Get-Content -Encoding UTF8 submission\SHA256SUMS_V1_20261215.txt | ForEach-Object {
  if ($_ -match '^([0-9a-f]{64})\s+(.+)$') {
    $actual = (Get-FileHash "submission\$($matches[2])" -Algorithm SHA256).Hash.ToLower()
    if ($actual -ne $matches[1]) { throw "MISMATCH: $($matches[2])" }
  }
}; Write-Output "ALL OK"

# 从冻结 JSON 重新绘制定量实验图 / 重新构建说明书与审计
python scripts/generate_doc_figures.py
python scripts/build_design_doc.py
python scripts/audit_submission_doc.py
```

---

## 二、历史快照：2026-11-14 源码提交包记录

| 项 | 值 |
| --- | --- |
| 目录 / 压缩包 | `submission/SkyGuard-submission-20261114/` / `SkyGuard-submission-20261114.zip`（`.gitignore` 忽略，可用 `node scripts/build-submission.mjs` 重新生成） |
| 文件数与体积 | 462（另含 `MANIFEST.json` / `SHA256SUMS.txt`，共 464）；解压约 31 MB，zip 约 8.7 MB |
| zip SHA-256 | `01152f6a823c3ef245037dd587c432e985e078e4374f04e3e1271c1c81b647c4` |
| 源码基线 / 版本 | Git `96b9abd`；项目版本 `v7.5.0-research.1`；场景配置 `7.6.0` |
| 快照验证 | 见 [`VERIFICATION.md`](VERIFICATION.md)（当时后端 334/334、前端 17/17、`npm run build`、462/462 哈希通过；已脱敏开发口令与密钥） |

---

## 三、边界声明（不得删除或弱化）

这是研究原型，不是应急指挥系统，不能用于真实疏散指挥。场景与观测为合成/估算数据；
AgentArts 真实租户、昇腾 NPU/CANN/OM、无人机、真实场馆/摄像机/授权人流均未实机验证；
Docker/CI 未实机，第三方安全评审与消防/公共安全认证均无。

## 四、提交前人工核对要点

- 确认 `SkyGuard_项目技术设计说明书.docx/.pdf` 封面院校、队名、队员、指导教师与联系方式已替换为真实信息；
- 确认官方《作品信息收集表》已填写并与最终材料一并打包；
- 如需在全新机器交付源码包，请执行 `npm run setup && npm test && npm run build` 复测；
- 如后续取得 AgentArts 租户或昇腾实机证据，须先补充可复现记录再更新对应状态表述。
