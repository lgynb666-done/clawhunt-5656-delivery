# 03_cache｜v2真实刚体烘焙结果与复开验证

- 最终工程：`../01_project/5656_final.blend`（仅此一份规范工程；SHA-256 `db65ee1d9f5e46dd81acd7dbeeadd57cdd17afe8fac12664890f77df1df15e45`，493271 bytes）。本目录不重复放同一 .blend 二进制，避免把副本当不同缓存。
- 实际求解器：Blender 5.3.0 内置 Bullet RigidBodyWorld；隐藏集合 `09_RIGID_TWIN__technical_reference__HIDDEN_FROM_RENDER`，被动地面1 + 4个主动称重/装配盒代理（四角非对称初始倾角、独立接触）。刚体世界 `frame_start=252`、`frame_end=288`、substeps=60、iterations=60、时间缩放0.15、恢复系数0.62；质量0.12kg/个，初始代理离地50mm。
- **烘焙缓存不是外置 `blendcache_*` 文件，而是持久保存于最终 .blend 的 in-file point cache。** 新进程复开读得 `rigid_point_cache_is_baked=true`、`frame_range=[252,288]`；`use_disk_cache=false`。Blender 5.3.0后台切换外置磁盘缓存实测触发原生崩溃，因此按实际可行方式保留内嵌缓存，不伪称存在外置缓存文件。
- 证据 JSON：`5656_bake_audit.json`（真实烘焙结果与最后8帧均值）、`5656_rigid_samples.json`（252–288逐帧4代理评估矩阵汇总/根节点驱动记录）、`final_blend_audit.json`（新进程复开实测）、`5656_inventory.json`（资源清点）。
- 驱动口径：252帧起可见根节点按烘焙出的平均质心高度与衰减平均微倾角逐帧采样驱动；原始代理几何与最终可见零件是分开的。烘焙得到的归一化高度被确定性地映射到可见影棚地面（不是声称Bullet的z=0地面变成了-.00005m）。其余子层轴向回落是作者关键帧，不冒称整机每个零件都由物理求解。
- **v2接地返修**：`ROOT_RELEASE=-0.00005m`（实测影棚地面高度）；根节点第278帧起锁定为z=-0.00005m、旋转为零，278–288连续11帧四只裸脚最低顶点均与地面间隙0.00000000m。270–277帧衰减倾角可能使单个脚垫顶点低于地面，脚本逐帧实测并只加非负接触保护抬升，最大0.2202mm，间隙从不为负；该保护不改变烘焙倾角/采样曲线，只作不穿地的几何投影。详见 `final_blend_audit.json` 的 `root_z_at`、`camera_z_at`、`foot_contact_summary`。
- **v2观感返修**：首尾LCD白带根因是背光 `LIGHT_Back_Halo` 的镜面/能量贡献。闭灯与0.10/0.20/0.30/0.50/0.75倍能量对照后，正式值改为原4.2W的0.10倍即0.42W，并将 `specular_factor` 设为0；玻璃粗糙度/镜面与LCD盖板反射参数同步细调。最终预览确认首尾读数可读、玻璃保留反光层次。亮度感知以成片为准，不改写原有几何读数68.4 KG。
- **v2相机返修**：145–217帧（6–9s）每帧严格下降，z从0.458m到0.408m，下降0.050m；之后继续向下收镜至288帧0.191m，始终单镜无切。
- **v2电极片统一**：四个 `Electrode_*` 网格均只分配 `M_ELECTRODE_BRUSHED`。该材质从高金属/各向异性微纹改为低金属缎面香槟：Base Color [0.72, 0.61, 0.47, 1.0]、Metallic 0.18、Roughness 0.48、Anisotropic 0.0、Specular IOR Level 0.22；旧 Roughness/Normal 微纹连线均已断开（link数均为0）。爆炸展开帧中四片浮起电极读作同一暖香槟材质；整机透过烟色玻璃时仍保留视角相关高光，不宣称各角度像素恒等。见 `final_blend_audit.json` 的 `electrode_uniform_finish` 与 `5656_v2_rework_audit.json` 的 `edited_electrode_finish`。
- **v2装配层接地修复**：v1把已在底座脚位上的橡胶脚垫/钢制紧固件再向下爆炸，导致脱离底座、紧固件与胶垫分离。v2在 `scale_anim.py` 将 `FEET`/`FASTENERS` 有效爆炸位移从负值改为 `0.0`；8个零件保持装配位置随根运动。最终工程对一个完整288帧循环用 `root^-1 * part_world` 复测，8件在根局部坐标的最大原始跨度 2.235e-08 m（float32运算噪声），在1µm物理容差内全部固定，见 `attached_layer_rigidity`。内部层（玻璃、电极、LCD、PCB、传感器）的逐层分解保留。
- 本模型是风格化技术广告参考，不用于工程安全、称重计量、FEM或产品结构验证。
