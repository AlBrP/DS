# 皱眉紧盯屏幕 · 镜头拉近（Stare）

1920×1080 / 24 fps / 108 帧 / 4.5 秒。DS 娘看着屏幕，察觉不对后皱眉、眯眼、抿嘴，身体前倾；
镜头同时从半身中景平稳推近到脸部特写，最后定在紧盯的表情上。背景沿用 GentleWave 的 Sea glass。

## 节拍

| 帧 | 动作 |
|---|---|
| f1–8 | 看屏幕，f4–5 快速眨一次眼 |
| f8–98 | 镜头从 2.30m 平滑推到 1.30m（85mm 透视，smoothstep 缓入缓出） |
| f13–40 | 皱眉（眉毛内端下压、外端上挑），眼睑逐渐收窄，嘴角向下抿紧 |
| f24–80 | 头略低、略歪，身体向屏幕前倾约 1.6cm；发尾、呆毛、耳鳍跟随 |
| f62–108 | 眼睑收窄到 0.64，保持紧盯；f98–108 镜头停稳定格 |

## 表情控制（都在头部空物体 `02 | 歪头 · 皱眉 · 盯` 的自定义属性上）

- `皱眉`：只保留一对眉毛，内端下压外端上挑；这对眉毛直接画在刘海前方（动画常见做法），
  所以隔着刘海也能读出皱眉。
- `眯眼` / `眨眼`：在眼眶、上睫毛、下睫毛、眼线、眼尾等 10 处笔触上建立分段形态键；
  f4–5 眨一次眼，之后 `眯眼` 逐步到 0.64（约半眯，仍能看清瞳孔）。
- `抿嘴`：嘴角下压、嘴线缩短并加粗。
- 肤色：用 `clean_complexion()` 把眼下/脸颊区域重新铺平（同 GentleWave / LaughPoint 的肤色处理），
  去掉底模在眼睑闭合/眯眼时显露的块状眼窝与脸颊色斑。

## 镜头

- 85mm，36mm 传感器，16:9；`START_Y/START_Z = -2.30/1.450`，`END_Y/END_Z = -1.300/1.435`。
- 推进区间 `PUSH_START..PUSH_END = 8..98`，逐帧烘焙 smoothstep 位置，之后保持不动。
- 推进时角色同时向镜头前倾，背景 Sea glass 因视差放大得比人物慢。

## 重新生成 / 渲染

```bash
cd Stare
blender -b ../FaceSizeBridge/DS_Girl_FaceSizeBridge.blend --python src/animate.py
blender -b DS_Girl_Stare.blend -o //frames/Stare_ -a
```

`src/animate.py` 只负责生成并保存 `DS_Girl_Stare.blend`。要改节奏就改脚本里的关键帧表；
要改取景就改 `START_Y/START_Z/END_Y/END_Z` 和 `PUSH_START/PUSH_END`；
要改背景取景就改 `sea_glass()` 里的 `zoom` / 质量参数。渲染请从保存后的 blend 启动，
确保所有形态键驱动在加载后按帧求值。
