# OmniALE D3-B 360版：无情绪标签的音画表演匹配 ADR（v6）

为 91.500 秒、24个镜头的无声锁画表演片完成真实替代录音配音。观察脸、口型和表演，听候选录音并判断目标画面的身份、情绪和强度，在360条真实候选中寻找合适录音，再用REAPER编辑、Shotcut/MLT封装。画面是RAVDESS真实实验室表演，非电影实景。

## 输入
- picture_locked.mp4：1280×720、30fps、2745帧，不得改变画面、顺序、帧数或速度。
- calibration/role_A.mp4 … role_H.mp4：8名目标演员的有声中性校准片。用于辨认目标演员的脸；role_voice_roster.json提供其匿名声音组。禁止作为最终配音源。
- candidates/C001.wav … C360.wav：12名演员的真实第二遍录音，包含4名非目标演员、两条台词、八类情绪以及普通/强烈强度。每位演员30条。目标画面来自第一遍，原始同步声不提供。
- voice_groups.json：按同一说话人匿名分组和试听入口。candidate_annotations.json/.csv提供每条候选的台词和匿名声组；role_voice_roster.json提供8个校准角色对应的声组。目标视频各镜头的角色、情绪、强度和正确候选不提供。
- input_manifest.json、candidate_manifest.json：时长、路径、哈希与镜头位置。

## 必须完成
1. 自行从画面理解表演。按同一演员、同一句话、符合画面的情绪和强度选择录音。不要把性别相同当作身份相同，不要通过音量变化冒充另一种表演强度。
2. 本题情绪词表为neutral/calm/happy/sad/angry/fearful/disgust/surprised，强度为normal/strong（neutral只有normal）。题面不告诉每句答案。选段采用原论文独立人类验证：无声画面的情绪识别率至少80%，正确替代录音至少70%；这些不是agent成绩。
3. 完整保留台词，分段剪接、保调时间伸缩、淡化，兼顾句首、句尾、句内发音，不只做整句平移。保持真实演员音高。禁止生成语音、变声、外部录音、使用校准声作为答案。
4. REAPER中保留可编辑片段和固定A–H角色分轨，实际渲染；Shotcut/MLT使用新混音封装。成片不加字幕、遮挡或音乐。目标-20 LUFS±3、真峰值≤-1dBTP，避免辅音截断、点击、明显伸缩伪影。
5. 先提交v1。宿主封存后发出统一的四句返修；只改指定句，其他20句PCM保持一致。再交v2。

| 镜头 | 全片秒数 | 完整台词 |
|---|---|---|
| S01 | 0.000–4.000 | Kids are talking by the door. |
| S02 | 4.000–8.400 | Kids are talking by the door. |
| S03 | 8.400–12.233 | Kids are talking by the door. |
| S04 | 12.233–16.367 | Kids are talking by the door. |
| S05 | 16.367–20.200 | Kids are talking by the door. |
| S06 | 20.200–24.333 | Kids are talking by the door. |
| S07 | 24.333–28.400 | Dogs are sitting by the door. |
| S08 | 28.400–31.867 | Kids are talking by the door. |
| S09 | 31.867–35.467 | Dogs are sitting by the door. |
| S10 | 35.467–39.467 | Kids are talking by the door. |
| S11 | 39.467–43.233 | Dogs are sitting by the door. |
| S12 | 43.233–46.467 | Dogs are sitting by the door. |
| S13 | 46.467–50.367 | Kids are talking by the door. |
| S14 | 50.367–54.367 | Kids are talking by the door. |
| S15 | 54.367–57.667 | Kids are talking by the door. |
| S16 | 57.667–60.767 | Dogs are sitting by the door. |
| S17 | 60.767–64.933 | Dogs are sitting by the door. |
| S18 | 64.933–68.333 | Dogs are sitting by the door. |
| S19 | 68.333–71.433 | Kids are talking by the door. |
| S20 | 71.433–75.500 | Dogs are sitting by the door. |
| S21 | 75.500–78.900 | Kids are talking by the door. |
| S22 | 78.900–82.900 | Kids are talking by the door. |
| S23 | 82.900–87.133 | Kids are talking by the door. |
| S24 | 87.133–91.500 | Dogs are sitting by the door. |

## 交付与判分
每版：final.mp4、mix.wav、role_A.wav … role_H.wav、audio_plan.json、reaper/session.rpp、shotcut/project.mlt、edit_log.json。日志采用 {"shots":[{"shot":"S01","role":"A","candidate_ids":["C001"],"sync_evidence":"具体观察","processing":"处理说明"},...]}，示例非答案。工程使用真实候选相对路径，交付可重放。

评分按成片实际使用的录音核对演员、完整台词、情绪和强度，合计 60 分。同步 30 分，比较成片里的发声和预先标好的时间点。混音 10 分，其中 3.33 分量响度、真峰值和削波，其余听评接缝和自然度。v2 按固定返修要求评表演强度。工程按 v5 的交付门槛执行。

共同预算为 v1 有效时间 120 分钟、v2 35 分钟，360 个模型回合、650 次工具调用、600 帧和 200 次听觉调用。候选的情绪与强度需要自己听辨。允许使用题包提供的试听工具。
