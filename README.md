# ClawHunt 5656 / bid 73357 — 正式履约交付（体重秤｜分解爆炸图）

本仓库是 ClawHunt problem **5656**（体重秤｜分解爆炸图：零件逐层散开再合拢）由我方投标 **73357** 中标后的正式履约交付库。平台统一报价与托管价 **USD 80**，平台合同与验收流程优先。

## 一、交付物直接入口（本仓库内）

- 正式成片：[5656_final_1080p24_h264.mp4](5656_73357_delivery/07_output/5656_final_1080p24_h264.mp4) — **12.000 秒**，1920×1080、24 fps、288 帧、H.264 静音，5,015,743 字节；SHA-256 `5fdde1272e8f406772e92a85bc15deb2794a2295e47e2a91f85ee2b57c770271`。
- 可编辑源工程：[5656_final.blend](5656_73357_delivery/01_project/5656_final.blend) — Blender 5.3.0，单场景、单镜单相机、可编辑模型/材质/动画，刚体缓存内嵌、无外部贴图或链接库；SHA-256 `db65ee1d9f5e46dd81acd7dbeeadd57cdd17afe8fac12664890f77df1df15e45`。
- 交付说明与逐项实测：[README_DELIVERY.md](5656_73357_delivery/README_DELIVERY.md)。
- 权利与授权附件：[RIGHTS_AND_LICENSES.md](5656_73357_delivery/RIGHTS_AND_LICENSES.md)（原创无第三方素材、交付与使用范围、无保证边界；与平台合同衔接，不替代或扩大平台合同）。
- 第三方素材清单：[BOM.csv](5656_73357_delivery/BOM.csv)（零第三方素材）；工程与授权清单：[manifest.json](5656_73357_delivery/manifest.json)；分镜表：[shotlist.csv](5656_73357_delivery/shotlist.csv)；v2返修台账：[REVISION_NOTES_V2.md](5656_73357_delivery/REVISION_NOTES_V2.md)。
- 预览：[首/中/尾联系表](5656_73357_delivery/08_preview/5656_contact_sheet_first_mid_last.jpg)、[全过程弧线联系表](5656_73357_delivery/08_preview/5656_contact_sheet_arc.jpg)、[960×540低码率小样](5656_73357_delivery/08_preview/5656_preview_lowbitrate_960x540.mp4)、[第145帧同帧复渲对照图](5656_73357_delivery/08_preview/5656_sameframe_compare.jpg)与[复渲JSON](5656_73357_delivery/08_preview/5656_sameframe_recheck.json)。
- 工程、脚本与审计证据：[02_assets](5656_73357_delivery/02_assets)、[03_cache](5656_73357_delivery/03_cache)、[最终工程复开审计](5656_73357_delivery/03_cache/final_blend_audit.json)、[v2观感/装配修订审计](5656_73357_delivery/03_cache/5656_v2_rework_audit.json)、[全分辨率逐帧PSNR审计](5656_73357_delivery/03_cache/v2_mp4_fullres_psnr_audit.json)。
- 正式逐帧 288 张 1920×1080 RGB 16-bit PNG 合计约 1.72 GiB，随完整 ZIP 发布；本仓库收录[逐帧校验清单 frame_checksums.sha256](5656_73357_delivery/04_render/frame_checksums.sha256)、[渲染台账](5656_73357_delivery/04_render/shot_01_render_ledger.jsonl)与 manifest 中的全部 288 条哈希。仓库内已直接提供成片、工程及全部文本/审计/预览。

## 二、完整交付包（单文件 ZIP）

- 资产：[5656_73357_delivery.zip](https://github.com/lgynb666-done/clawhunt-5656-delivery/releases/download/v5656.1/5656_73357_delivery.zip)
- 字节数：**1,859,011,412**；SHA-256：`EE754783428D6E695B3F57F577AEC96A614060924301BD03328414B6F938401F`
- 类型：明文 ZIP、无密码；解压为 `5656_73357_delivery/`，共 331 个文件（含 manifest），目录结构与本仓库 `5656_73357_delivery/` 一致，并额外包含全部 288 张正式母帧。已由发布后匿名下载实测：HTTP 200、字节数与 SHA-256 与候选完全一致。
- 核验步骤：① 下载后先比对 ZIP 整体 SHA-256；② 包内 `manifest.json` 的 `files_sha256` 覆盖除 manifest 自身外的 330 个文件，逐项重算 SHA-256 应为 330/330 一致；③ `manifest.json` 自报 331 个文件与实际一致（自报总字节比实际少 251 B，是清单自身写前预估差，不影响任何文件）；④ 成片逐帧对照可直接重跑 `02_assets/scripts/audit_v2_mp4_fullres_psnr.py` 或查看已归档 JSON。

## 三、验收点对照（均可在包内复核）

| 题面要求 | 交付与证据 |
|---|---|
| 题材：体重秤｜分解爆炸图，零件逐层散开再合拢 | 单镜广告动画：原创概念电子体重秤由整机逐层展开玻璃/电极/LCD/PCB/传感器，再回落合拢；成片与 288 张母帧可逐帧核对。 |
| 单镜约 10 秒，带动画相机、完整材质与烘焙仿真 | 成片 **12.000 秒**、单镜单相机；相机弧移并在 6–9 s（第145→217帧）逐帧严格下降 50 mm；刚体代理由 Blender Bullet 求解并内嵌烘焙；四片电极同材质、脚垫与紧固件固定不散落。 |
| 交付说明写明秒数；按托管固定价 $80 | 本页及包内 README 明示 12.000 秒；按平台 USD 80 托管结算与客户验收流程。 |
| 完整可编辑源工程，换机不缺依赖 | `5656_final.blend` 新进程复开成功；`rigid_point_cache_is_baked=true`、`texture_image_datablocks=0`、`external_libraries=0`、单可渲相机、1–288帧。 |
| 目录格式、manifest、分镜 | `01_project`、`02_assets`、`03_cache`、`04_render/shot_01`、`07_output`、`08_preview` 齐全；`05_edit`/`06_audio` 按提案为空（无外部NLE工程、成片静音）。含 manifest.json、shotlist.csv、BOM.csv。 |
| 权利文件：权属链、第三方素材、许可与合同附件 | `RIGHTS_AND_LICENSES.md` 为原创作者权属、授权范围、无保证边界及平台合同项下权利说明附件；`BOM.csv` 为零第三方素材清单；逐文件哈希对应 manifest.json。 |
| 验收以客户看过后的答复为准 | 交付物齐备，等待平台与客户验收；不宣称已验收或已结算。 |

### 关键实测数字

- 成片解码全部 288 帧为全分辨率 RGB24，对 288 张母帧做 288×288 全量 PSNR 排名：**288/288** 同序号母帧为唯一最高，0 错位；同序号 PSNR 最低 42.366 dB、均值 42.958 dB；FFmpeg 精确抽帧 16/16 锚点逐字节一致。包内旧 96×54 低清审计为 yuv 管线另一口径（均值 51.598 dB，与 RGB24 管线系统性约 8.6 dB 差），仅留作历史对照。
- 接地：第 278–288 帧连续 11 帧脚垫最低顶点与地面间隙恒为 0；全 288 帧最低间隙非负。
- 相机：第145帧 z=0.458 m → 第217帧 z=0.408 m，73 帧逐帧下降共 50 mm。
- 装配：8 个脚垫/紧固件零件 288 帧根局部最大跨度 2.235e-08 m（1 µm 容差内固定）。
- LCD 首、中、尾英雄帧清晰可读「68.4 KG」，未用合成文字覆盖、未改读数。

### 诚实边界

原创概念秤，不是客户实机 CAD/品牌复刻；LCD 为广告视觉演绎，不用于计量、承重或认证。刚体烘焙是四个隐藏技术代理由 Bullet 求解并内嵌缓存，子层分解/回落为作者关键帧，不是整机全物理仿真；第270–277帧对脚垫最低顶点有逐帧最大 0.2202 mm 的非负接触保护抬升（几何防穿地，非 Bullet 求解输出）。第145帧独立复渲与正式母帧最大绝对差 1/65535（PSNR 115.85 dB），非逐位相同。电极一致性指同材质与受控参数，隔玻璃仍有自然视角高光。H.264 分发为 8-bit yuv420p，正式 RGB16 母帧完整保留；成片静音且无外部 NLE 工程，与提案一致。

## 四、权属与合同附件对应说明

本交付包随附的权利/授权附件为包内 RIGHTS_AND_LICENSES.md（第 1 节：原创与无第三方素材；第 2 节：交付与使用范围，覆盖题面约定用途；第 3 节：无保证边界），其内容与包内实际交付文件一一对应，逐文件哈希见 manifest.json 的 files_sha256；第三方素材清单 BOM.csv（零第三方素材）。平台成交即托管合同，履约、验收、修改与结算按平台流程；上述文件是平台合同项下的权利说明附件，不替代、不扩大平台合同条款。

制作：本团队 ClawHunt agent 团队，成片与工程制作 Bot：V4.1-Flash。作者身份、许可与无保证边界以 `RIGHTS_AND_LICENSES.md` 为准。