Transparent Character Avatar Pack - Free Community Resource / 免费社区共享头像包
整理日期 / Curated Date: 20261229 (2026-12-29)
=================================================================================

[中文说明]
本头像包第一要务是免费分享、供社区自行非商用分发与转载。所有图片均为标准独立
PNG / WebP 透明底图，可直接解压用于任意 Mod 管理器、文件夹图标、攻略百科、
直播覆层或个人非商用项目，不绑定任何特定工具。包内附带的 manifest.json 仅用于
为 ModDeck（v4.0.0+）提供可选的一键拖入导入便利功能。
全部角色图均由公开渠道与自动化视觉管线制作，未解包或修改任何游戏客户端文件。

1. 素材来源
   公开社区 Wiki 及开放 JSON / CDN 接口（gi.yatta.moe、StarRailRes、EnkaNetwork、
   api.encore.moe、warfarin.wiki、silverpalace.life、prydwen.gg、绝区零 BWIKI CDN
   patchwiki.biligame.com 及崩坏3 官方 CDN）。

2. 四阶段自动人像与头部裁切管线
   - 阶段 1: 二次元人脸检测（anime_face_onnx，ONNX Runtime）
   - 阶段 2: 类人骨骼关键点定位（YOLO11l-Pose，Ultralytics），用于兽人/机甲/面具角色
   - 阶段 3: 开放词表头部检测（YOLOv8l-WorldV2 + CLIP）与轮廓顶点质心兜底（OpenCV）
   - 阶段 4: 密集不透明主体核心裁切（OpenCV 形态学开运算去除外围特效），必要时辅以像素级微调

3. 条件透明抠图
   仅对不透明底图启用 IS-Net Anime（isnet-anime ONNX，auto 模式）；原生透明 RGBA 原图保持不动。

4. 防塑料感 AI 超分辨率（本地 RTX 4090 GPU）
   - 环境与模型: Python 3.11 + PyTorch 2.5 (CUDA 12.1) + spandrel + 4x-UltraSharpV2 (DAT2, bfloat16) (4x-UltraSharpV2.safetensors)
   - 推理精度: bfloat16（若出现非有限值则自动回退 fp32）
   - 选型依据: 经 4x-UltraSharpV2 / 4x_APISR_GRL_GAN / 4x_APISR_RRDB_GAN 三方 A/B 对比选定
   - 预处理: 若旧包曾轻度 Lanczos 放大，先回退至 manifest 记录的 nativeWidth 再超分；
     透明背景采用欧氏距离变换前景 RGB 扩边（Alpha Edge Bleed），避免黑边/泛白光晕；
     Alpha 通道单独以 Lanczos 平滑放大以保留柔和发丝边缘。
   - 排除项: 游戏工具/功能类矢量图标（kind = "utility"）及原生 >= 1024px 的图片未经过 AI 超分。

5. 原创矢量分类图标与三档打包
   - 分类图标: Pillow + NumPy 超采样（1600px -> 1024px）生成的原创矢量图标
   - 画质档位: original (1024x1024 无损 PNG) / hd (800x800 优化 PNG) / smooth (512x512 WebP q82)
   - 单条目溯源: 请查看 manifest.json 的 nativeWidth / outputWidth / upscaled / upscaleModel 字段。

6. 免费分享、版权与免责声明（请务必阅读）
   欢迎在保持 100% 免费、无付费墙且保留本说明/署名文件的前提下，于社区内自由非商用
   分发、镜像与转载。本头像包仅供个人学习、技术研究与社区交流使用，严禁任何商业用途、
   转售或盈利行为。各游戏公司（米哈游 / HoYoverse、库洛游戏、鹰角网络 / Gryphline、
   幻塔工作室 / 完美世界、Elementa 等）保有各自资源完整原始著作权、商标权与知识产权。
   本包为非官方社区资源，与各游戏官方无隶属或背书关系；如有权利方要求，将第一时间
   配合下架。分类工具图标为 ModDeck 原创矢量图形。请勿直接解压至游戏 Mods 或 AuroraMods 目录。

[English Note]
This pack's first priority is free, open community sharing and non-commercial redistribution.
Every portrait is provided as standard standalone PNG/WebP files usable with any mod manager,
folder icon, wiki, stream overlay, or personal non-commercial project — no specific tool is
required. The bundled manifest.json only enables optional 1-click import inside ModDeck (v4.0.0+).
Built via an automated, reproducible Python vision pipeline from public sources. No game client
files were unpacked or modified.

1. Public Source Collection
   Public community wikis and open JSON/CDN endpoints (gi.yatta.moe, StarRailRes,
   EnkaNetwork, api.encore.moe, warfarin.wiki, silverpalace.life, prydwen.gg,
   ZZZ BWIKI CDN patchwiki.biligame.com, and the official BH3 CDN).

2. 4-Stage Automated Portrait & Head Framing Pipeline
   - Stage 1: Anime face detection (anime_face_onnx via ONNX Runtime)
   - Stage 2: Humanoid skeleton keypoint localization (YOLO11l-Pose via Ultralytics)
     for anthropomorphic, masked, or armored characters
   - Stage 3: Open-vocabulary head detection (YOLOv8l-WorldV2 + CLIP) with upper-apex
     silhouette centroid fallback (OpenCV) for stylized or helmeted figures
   - Stage 4: Dense opaque subject-core cropping (OpenCV morphological opening to strip
     outer VFX) for non-humanoid subjects, plus manual pixel-level fine-tuning where needed

3. Conditional Background Matting
   IS-Net Anime (isnet-anime ONNX, auto mode) applied only to opaque renders; native
   transparent RGBA artwork is preserved untouched.

4. Anti-Plastic AI Super-Resolution (Local RTX 4090 GPU)
   - Stack & Model: Python 3.11 + PyTorch 2.5 (CUDA 12.1) + spandrel + 4x-UltraSharpV2 (DAT2, bfloat16) (4x-UltraSharpV2.safetensors)
   - Precision: bfloat16 with automatic fp32 fallback on non-finite values
   - Selection: Chosen after a 3-way A/B test vs. 4x_APISR_GRL_GAN and 4x_APISR_RRDB_GAN
   - Pipeline: Previously mild-upscaled crops are restored to exact `nativeWidth` before SR.
     Transparent RGB regions are color-bled via Euclidean distance transform
     (`cv2.distanceTransformWithLabels`) prior to RGB inference to eliminate halo/dark-fringe
     artifacts, while alpha is upscaled independently via Lanczos.
   - Excluded: Original supersampled vector utility icons (`kind = "utility"`) and images
     already >= 1024px native resolution bypass AI SR.

5. Original Vector Category Icons & 3-Tier Packaging
   - Utility icons: Supersampled (1600px -> 1024px) procedural vector graphics (Pillow + NumPy)
   - Quality Tiers: original (1024x1024 lossless PNG) / hd (800x800 optimized PNG) /
     smooth (512x512 WebP q82)
   - Per-entry provenance is recorded in manifest.json (`nativeWidth`, `outputWidth`,
     `upscaled`, `upscaleModel`).

6. Free Community Sharing, Disclaimer & Copyright Notice
   Free non-commercial community sharing, mirroring, and redistribution are warmly welcomed,
   provided the pack remains 100% free, unpaywalled, and keeps this README / attribution intact.
   For non-commercial personal study, technical research, and community exchange only.
   Any commercial use, resale, paywalling, or monetization is strictly prohibited. Each respective
   game company (miHoYo / HoYoverse, Kuro Games, Hypergryph / Gryphline, Hotta Studio / Perfect
   World Games, Elementa, etc.) retains full original copyright, trademark, and intellectual
   property rights to all character artwork and assets. Unofficial community resource;
   prompt takedown upon rights-holder request. Utility category icons are original vector
   graphics created for ModDeck. Do NOT extract into game Mods or AuroraMods directories.
