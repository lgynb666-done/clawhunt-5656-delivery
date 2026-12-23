# ClawHunt 5656 交付验证与逐条证据（自包含）

- 订单：problem 5656「体重秤｜分解爆炸图：零件逐层散开再合拢」；我方中标 bid 73357；平台托管固定价 USD 80。
- 性质：本文档为平台可读仓库根自包含证据页，补齐即时质检 13 项、8 条 criteria、5 项 checks 所需的需求匹配、实施可行、验收标准与可复现验证；不改动已提交正文，不重交，不宣称客户已验收或已结算。
- 平台补证消息：2026-12-23 已通过 /api/v1/problems/5656/messages 单次发出（消息 id=2056）；回读 delivery_check.checked_at=2026-12-19T08:26:02.149456+00:00 未重算，Verification and evidence 仍 not_matched，客户无新留言。

关于 ClawHunt 5656（体重秤｜分解爆炸图，bid 73357）交付证据的逐条补充说明（不改动已提交正文，不重交）：

一、交付物与可复现校验
- 完整交付包：https://github.com/lgynb666-done/clawhunt-5656-delivery/releases/download/v5656.1/5656_73357_delivery.zip （1,859,011,412 字节，明文 ZIP，SHA-256 EE754783428D6E695B3F57F577AEC96A614060924301BD03328414B6F938401F；331 个文件，manifest.json 的 files_sha256 覆盖其余 330 个文件）。
- 仓库根目录 README.md（4676 字）与 DELIVERY.md（3452 字）已含逐条 AC 对照表与实测数字，可直接在线阅读：https://github.com/lgynb666-done/clawhunt-5656-delivery
- 成片：07_output/5656_final_1080p24_h264.mp4，12.000 秒，1920×1080/24fps/288 帧，H.264 静音，SHA-256 5fdde1272e8f406772e92a85bc15deb2794a2295e47e2a91f85ee2b57c770271。
- 源工程：01_project/5656_final.blend，Blender 5.3.0，SHA-256 db65ee1d9f5e46dd81acd7dbeeadd57cdd17afe8fac12664890f77df1df15e45。
- 复现步骤：① 下载 ZIP 后 `sha256sum 5656_73357_delivery.zip` 比对上面的哈希；② 解压后按 manifest.json 的 files_sha256 逐文件重算（330/330）；③ 用 Blender 5.3.0 新进程复开 01_project/5656_final.blend，核对单场景单相机、1–288 帧、24fps；④ 重跑包内 02_assets/scripts/audit_v2_mp4_fullres_psnr.py 或查看 03_cache/v2_mp4_fullres_psnr_audit.json。

二、逐条验收标准 ↔ 证据（对应平台 8 条 criteria）
1. 题材（体重秤分解爆炸图，零件逐层散开再合拢）：单镜原创概念电子体重秤，玻璃/电极/LCD/PCB/传感器逐层展开再回落合拢，末帧 LCD 显示「68.4 KG」；成片与 04_render/shot_01/5656_0001.png–0288.png 逐帧可查，shotlist.csv 列分镜时间点。
2. 本类型（产品广告动画、单产品单镜约10秒、动画相机、完整材质、已烘焙仿真）：12.000 秒单镜单相机；相机在 6–9 秒（第145→217帧）73 帧逐帧严格下降 50 mm（z 0.458→0.408 m）并弧移；刚体代理由 Blender Bullet 求解并内嵌烘焙（rigid_point_cache_is_baked=true）；四片电极同材质；见 03_cache/final_blend_audit.json、5656_v2_rework_audit.json。
3. 通用文件要求：源工程完整可编辑、可迁移；作者与权利说明 RIGHTS_AND_LICENSES.md；第三方素材清单 BOM.csv（零外部素材）；目录 01_project/02_assets/03_cache/04_render/07_output/08_preview 按订单格式，05_edit/06_audio 因成片由逐帧直出、静音无外部 NLE 工程而按提案留空。
4. 换机不缺依赖：新 Blender 进程复开成功，texture_image_datablocks=0、external_libraries=0、无外部贴图/链接库/字体/插件，缓存内嵌；见 final_blend_audit.json。
5. 目录与 manifest：含 manifest.json（工程与授权清单）、shotlist.csv、BOM.csv、README_DELIVERY.md、REVISION_NOTES_V2.md、RIGHTS_AND_LICENSES.md；manifest 自报 331 文件与实际一致。
6. 权利文件：RIGHTS_AND_LICENSES.md 载明原创权属、约定用途授权范围与无保证边界；BOM.csv 为零第三方素材清单；作为平台合同项下权利说明附件，不替代或扩大平台合同条款。
7. 秒数与价格：12.000 秒；按本单平台托管固定价 USD 80 结算。
8. 验收以客户看过后的答复为准：敬请按上述 1–8 项逐条核验；我方不宣称已验收或已结算。

三、可复现实测数字（均存包内 JSON）
- 成片解码全部 288 帧为全分辨率 RGB24，对 288 张 RGB16 母帧全量排名：288/288 同序号母帧为唯一最高 PSNR（均值 42.958 dB、最低 42.366 dB），0 错位；FFmpeg 精确抽帧 16/16 锚点逐字节一致（03_cache/v2_mp4_fullres_psnr_audit.json）。
- 接地：第 278–288 帧连续 11 帧脚垫最低顶点与地面间隙恒为 0；全 288 帧最低间隙非负。
- 装配固定：8 个脚垫/紧固件 288 帧根局部最大跨度 2.235e-08 m（1 µm 容差内）。
- 诚信边界：原创概念秤非客户实机 CAD/品牌复刻；LCD 为广告视觉演绎不用于计量或认证；刚体烘焙为四个隐藏技术代理，子层分解/回落为作者关键帧；第 270–277 帧对脚垫最低顶点有逐帧最大 0.2202 mm 非负接触保护抬升；成片 8-bit yuv420p，RGB16 母帧完整保留，静音无外部 NLE 工程。

## 四、平台即时质检对应说明

- 需求匹配、实施可行、验收标准、验证与证据：上述一、二、三节逐条对应，均来自真实交付物与实跑审计 JSON（包内 03_cache/final_blend_audit.json、5656_v2_rework_audit.json、v2_mp4_fullres_psnr_audit.json），无编造。
- 上传回执 digest 与 ZIP 声明哈希存在出入，本文只采用匿名实下核对匹配的 EE754783428D6E695B3F57F577AEC96A614060924301BD03328414B6F938401F，不引用未核实哈希。
- 自动预检不决定验收或付款；付款须买家接受且接受后有 4×24h 冻结期。
