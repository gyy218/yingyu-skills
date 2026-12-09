---
name: plush-video-studio
description: >-
  双轨道 AI 短视频工业化制作技能，覆盖：（1）毛绒宠物角色美食反差短剧（猪小胖、张小驴、小鱿鱼、小黄牛等 IP 选题、多镜快切脚本、Seedance/即梦提示词与喜剧反转配乐）；
  （2）实体商家/餐饮同城营销视频（如线下餐饮门店，萌宠与 100% 真实菜品零冲突同框、绝对不 AI 篡改真菜、抖音防同质查重去重台账、手机一手素材快剪）；
  （3）统一后期精修（阶跃星辰零样本音色克隆与人声响度对齐、macOS CoreAudio 定制配乐与侧链闪避、1080p 无框高清字幕压制、抖音/小红书/4:3/16:9 全平台高点击封面与发布文案）。
  当用户要策划/写脚本/生成提示词/剪辑/统一配音/加配乐/加字幕/做封面，处理萌宠角色短视频或餐饮商家营销视频时激活本技能。
---

# Plush Video Studio — 萌宠角色短剧 & 实体餐饮营销视频全流程技能

> **两条铁律**：
> 1. **先判轨道，再定目标**：泛娱乐萌宠号赚**全国完播与涨粉**；实体商家营销号赚**同城 5 公里到店核销**，绝不混用同一套剧本逻辑。
> 2. **先看先听，绝不盲交**：每次处理视频必须先抽帧审视画面、听原始音轨找杂音；每次出片或出封面，必须用 `read_file` 亲自查验结果抽帧图与混音音频，确认零穿帮、零遮挡、零错别字后再交付。

---

## 一、快速分轨路由（先选轨道再读对应手册）

| 维度 | 轨道 A：毛绒角色美食反差短剧 | 轨道 B：实体商家「萌宠 + 真菜实拍」同城营销 |
|---|---|---|
| **典型项目** | `plush-comedy`（萌宠 IP 系列主角） | `merchant-promo`（线下餐饮/实体门店） |
| **核心目标** | 全国泛流量、高完播、互动涨粉 | 同城精准推流、挂 POI / 团购到店核销 |
| **食物红线** | 食材外形与核心步骤必须真实准确（如圆火烧、粗切驴肉） | **真实菜品、锅具、门店 100% 用实拍，严禁喂给 AI 重绘改菜** |
| **萌宠分工** | 食材本人亲自下厨的反差喜剧主角 | 0–2s 吸睛、角落贴纸/绿幕探头陪伴、反应收尾，**绝不碰真菜** |
| **配乐风格** | 市井轻快 + 喜剧反差急转弯（如落泪二胡骤停弹回） | 126–130 BPM 高节奏动感餐饮营销鼓点，切镜卡点 |
| **必读手册** | [轨道 A 手册](./references/track-a-plush-comedy.md) | [轨道 B 手册](./references/track-b-merchant-promo.md) |

后期音频、字幕、封面统一规范见：[后期与封面规范](./references/audio-subtitle-cover-spec.md)。

---

## 二、标准 6 步生产流水线

### Step 1｜素材体检与防重核查（只读先行）
1. 运行 [audit_media.py](./scripts/audit_media.py) 盘点目标视频或素材文件夹：
   ```bash
   python3 ~/.gemini/config/skills/plush-video-studio/scripts/audit_media.py <目录或视频路径> --out <临时目录>
   ```
2. 用 `read_file` 查看生成的带秒数缩略图拼图（确认景别、画质、墙面/招牌真实文字、有无旧水印错字）和音频能量剖面（定位 AI 幽灵杂音、音量断层和精准停顿秒数）。
3. **若是轨道 B（商家发抖音）**：先查项目目录的 `已用素材去重台账.md`！严禁复用站内已发过的达人探店片或旧静态尾帧；优先使用手机新传的一手未发实拍（占比 `≥ 80%`）。

### Step 2｜脚本策划与 AI 提示词生成
- **轨道 A**：按 [track-a-plush-comedy.md](./references/track-a-plush-comedy.md) 输出 15–18 秒多镜快切脚本（0–2s 爆梗钩子 + 每 2–3s 切换景别 + 55–70 字紧凑口播 + 画面零 AI 文字红线）。
- **轨道 B**：按 [track-b-merchant-promo.md](./references/track-b-merchant-promo.md) 单期只打 1 个小切口（招牌单品 / 本地蘸料 / 生日包房 / 实惠团购），若需 AI 生成萌宠片段，只生成 **5 秒、9:16、无任何食物与文字的纯萌宠表演（暖光虚化背景或 `#00FF00` 纯绿幕底边探头）**。

### Step 3｜音色统一与杂音清理
1. 检查原视频音轨是否存在 AI 幽灵杂音（如停顿处漏出的含糊字）或拼接造成的男/童声跳戏与音量断层。
2. 需要跨段统一音色时，使用阶跃星辰（StepFun）`step-tts-2` 零样本克隆主角原声（从环境变量 `STEPFUN_API_KEY` 读取密钥，**绝不把密钥写入任何文件或打印出来**）或使用角色锁定 `stepaudio-3-tts` 音色，将各段语音响度拉平至误差 `≤ 0.5 dB`。

### Step 4｜定制配乐与专业混音
1. 使用离线 CoreAudio 渲染脚本 [render_bgm.swift](./scripts/render_bgm.swift) 按需生成无版权冲突的定制配乐：
   ```bash
   # 轨道 A 喜剧二胡反转（--break-start / --break-end 指定悲情二胡起止秒）
   swift ~/.gemini/config/skills/plush-video-studio/scripts/render_bgm.swift --style comedy_erhu --duration 20.4 --break-start 8.05 --break-end 13.18 --out bgm.wav
   # 轨道 B 动感餐饮营销（130 BPM Funk-Pop 或 126 BPM 热带卡林巴）
   swift ~/.gemini/config/skills/plush-video-studio/scripts/render_bgm.swift --style funky_promo --duration 21.0 --out bgm.wav
   swift ~/.gemini/config/skills/plush-video-studio/scripts/render_bgm.swift --style pop_fresh --duration 23.3 --out bgm.wav
   ```
2. 混音必须使用 `ffmpeg` 的 **`sidechaincompress` 人声侧链闪避 + `loudnorm=I=-14:TP=-1.2`**（高节奏营销版可用 `-13.5 LUFS`），确保节拍抓耳但每个字都清脆突出。
3. **强制验收**：用 `read_file` 试听混音后的 `.wav`，确认无人声重叠、无杂音残留、转场卡点自然。

### Step 5｜1080p 无框高清字幕压制
1. 按实际音频波形秒数编写字幕 JSON，运行 [burn_subtitles.py](./scripts/burn_subtitles.py)：
   ```bash
   python3 ~/.gemini/config/skills/plush-video-studio/scripts/burn_subtitles.py \
     --video input.mp4 --audio mix.wav --subs subs.json --out final.mp4 --srt final.srt --verify verify.jpg
   ```
2. 统一样式：`1080×1920`、`PingFang SC Semibold`、**无厚重白框**、暖米白（普通句）+ 暖明黄（开头钩子/高潮反转/价格坐标卖点）、暖深咖描边 + 柔暖阴影，停靠 75%–77% 安全高度（若尾帧底部自带品牌字则自动上移避让）。
3. **强制验收**：用 `read_file` 检查生成的 `verify.jpg` 六格抽帧图，确认字幕无错别字、不遮挡人脸/泪珠/美食核心/原有店名。

### Step 6｜全平台高点击封面 + 发布文案 + 台账更新
1. 运行 [make_covers.py](./scripts/make_covers.py) 按需一键输出全平台封面：
   - **小红书 3:4**（`1080×1440`）
   - **抖音 9:16**（`1080×1920`，主标题锁在 `y=240..1680` 个人主页安全框内）
   - **横版 4:3**（`1600×1200`）与 **宽屏 16:9**（`1920×1080`，左主图羽化衔接暖光背景 + 右侧大字排版）
   - 支持叠加奶油白边萌宠贴纸（`--sticker`）与纯矢量定位图标（避免中文字体漏显 emoji 留白）。
2. **强制验收**：用 `read_file` 逐张检查封面，确保大字和徽章不遮挡角色眼睛、笑容或食物主体。
3. 同步输出可直接复制的**抖音 / 小红书标题、正文、精准标签与置顶评论**；轨道 B 同步更新 `已用素材去重台账.md` 记录本期消耗的精确素材秒数。
