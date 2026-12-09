# 后期音频、1080p 无框字幕与全平台封面技术规范

---

## 一、音频统一与配乐混音规范

### 1. 清理 AI 幽灵杂音与音色统一
- 先运行 `scripts/audit_media.py` 查看 `0.15s` 音频能量表，并用 `read_file` 试听原音轨，定位停顿处的幽灵人声或拼接杂音。
- 杂音静音必须在 `acompressor` **之后** 用 `volume=0`（带 `60–80ms` 平滑淡入淡出）执行，防止压缩器把极小底噪重新抬高。
- **跨段音色统一（StepFun 阶跃星辰零样本克隆）**：
  - 从环境变量读取 `STEPFUN_API_KEY`（严禁硬编码或打印）。
  - 提取原视频中干净的主角人声（5–10s，24kHz mono MP3）→ 上传 `POST https://api.stepfun.com/v1/files` (`purpose=storage`) → 调用 `POST https://api.stepfun.com/v1/audio/voices` (`model=step-tts-2`) 获得专属 `voice_id` → 调用 `POST https://api.stepfun.com/v1/audio/speech` 逐句合成。
  - 每句先做前后静音裁剪（`silenceremove`），再匹配原人声平均响度（`volumedetect` 误差 `≤ 0.5 dB`），确保原声与克隆段无缝衔接。

### 2. macOS CoreAudio 定制离线配乐（`scripts/render_bgm.swift`）
使用系统自带 `/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls` 离线渲染 44.1kHz 立体声无版权风险原声乐器配乐。
- **两大必避坑点（脚本已内置解决）**：
  1. 必须先 `engine.start()`，**再**调用 `loadSoundBankInstrument(...)`，否则 CoreAudio 会重置旋律音色导致静音。
  2. 所有 `AVAudioUnitSampler` 必须先接入 `AVAudioMixerNode`，再由混音节点接入 `AVAudioUnitReverb`（Reverb 只有单输入总线，直连会覆盖掉前面的乐器）。
- **内置 3 种风格**：
  - `comedy_erhu`：市井拨弦 + 古筝 + 指定区间骤停切入带滑音颤音的悲情二胡 + 叮音弹回（轨道 A 首选）。
  - `funky_promo`：130 BPM 强节奏底鼓 + 拍手军鼓 + Slap 贝斯 + 切音吉他 + 铜管重音（轨道 B 餐饮强促销首选）。
  - `pop_fresh`：126 BPM 热带卡林巴 + 舞曲流行四拍底鼓（轨道 B 新期换曲调防音频查重首选）。

### 3. 混音母带参数
- 对 BGM 做 `highpass=f=45, lowpass=f=10000, equalizer=f=2600:width_type=o:width=1.6:g=-2.6` 给主唱人声让出中高频空间。
- 用人声轨作为侧链触发器驱动 BGM `sidechaincompress=threshold=0.05:ratio=3.2:attack=8:release=180`。
- 最终母带响度：`loudnorm=I=-14:TP=-1.2:LRA=8`（高节奏营销版可用 `I=-13.5:TP=-1.0`）。

---

## 二、1080×1920 无框高清字幕规范（`scripts/burn_subtitles.py`）

- 无论原视频是 480p 还是 720p，压字幕前先以 `scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920` 升格至 1080p，确保文字边缘锐利无锯齿。
- **字体**：`PingFang SC Semibold`（macOS 系统路径自动查找 `PingFang.ttc` 中 `('PingFang SC', 'Semibold')`）。
- **色彩与描边**（严禁厚重白底矩形框！）：
  - 普通叙述句：暖米白 `#FFFCF4`
  - 重点钩子/高潮反转/优惠坐标：暖明黄 `#FFE25C`
  - 描边：暖深咖 `#2C1205`，线宽 `9px` + 柔暖高斯模糊阴影（`radius=11`, offset `+6px`）。
- **安全高度**：默认居中于 `y = 1455–1475px`（约 `76%` 高度），避开抖音/小红书底部文案栏且不挡人脸与食物；若尾帧底部自带品牌文字则局部抬高至 `y = 1400px`。

---

## 三、全平台高点击封面规范（`scripts/make_covers.py`）

- **主标题字体**：`Yuanti SC Bold`（圆润有亲和力且视觉厚重）+ `PingFang SC Semibold` 徽章副标。
- **4 大标准尺寸**：
  - 小红书 3:4：`1080×1440`（瀑布流占地最大，首选）
  - 抖音 9:16：`1080×1920`（所有标题与贴纸锁定在 `y = 240..1680` 个人主页 3:4 网格安全框内）
  - 横版 4:3：`1600×1200`（左清晰主图余弦羽化衔接右暖光虚化底图 + 右侧大字排版，绝不粗暴横裁竖图！）
  - 宽屏 16:9：`1920×1080`（同上羽化双栏构图，适配视频号/B站/公众号/美团头图）
- **排版避坑铁律**：
  - 不在 Pillow 中文字体里直接写彩色 emoji（会渲染成空白导致不居中），定位图标统一使用代码绘制的**矢量金色定位针**。
  - 萌宠透明底贴纸统一加 `9–10px` 奶油白描边 + 柔暖阴影并微倾 `5°–6°`，放在底角绝不遮挡食物与人脸。
  - 每次生成后必须用 `read_file` 逐张核对，确认不遮挡眼睛、笑容、泪珠或核心食材。
