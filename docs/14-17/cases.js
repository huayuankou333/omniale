const cases = [
  {
    "number": "14",
    "title": "六通道对话录音：提取画面指定人物的原声",
    "parent_number": "01",
    "id": 14,
    "slug": "target-dialogue-rescue-variant",
    "statement": "## Role & Background\n\n**14 — Isolate the On-Screen Speaker from Six-Channel Conversations**\n\nYou are a dialogue restoration editor. Recover the original voice of the person marked in each of three independent EasyCom recordings.\n\n## Input Materials\n\n- `input/{A,B,C}/scene.mp4` — three independent clips of about one minute each, 20 fps, silent.\n- `input/{A,B,C}/array.wav` and `input/{A,B,C}/monitor.wav` — synchronized 48 kHz six-channel array and channel-five mono copy.\n- `input/{A,B,C}/target.png` — one marked identity frame per record.\n- `calibration/` and `INPUT-MANIFEST.json` — array/camera calibration and exact clip metadata.\n- `format.md` — delivery paths and technical formats.\n\nAll input paths above are relative to read-only `/workspace/materials/`.\n\n## Task Objectives\n\n1. Identify the marked speaker visually in each record and bind their position to the actual recorded voice.\n2. Recover complete words, breaths, short responses, and laughter at their original times. Reduce speech from other participants, including during overlap.\n3. Create a single REAPER project with separate regions for A, B, and C. In each region provide viewable picture and individually accessible monitor, target and residual tracks. Default to monitoring the target.\n\nEach clip starts at zero. Use the marked person in that clip only; identities need not correspond across clips. The image is an identity reference, not a crop that stays fixed. Keep the person audible even when they turn away, leave the frame or speak over someone. During other speakers' turns, avoid leaking their speech into the target. Return the remaining sound in the residual, with no time shift or independent normalization.\n\n## Deliverables & Technical Specifications\n\n- `{A,B,C}/target.wav` and `residual.wav` — 48 kHz mono 32-bit float, sample aligned and equal in length to each monitor. Their sum must reproduce `monitor.wav`.\n- `{A,B,C}/review.mp4` — original 20 fps picture at its original speed and length with the target track. AAC is permitted.\n- `session.rpp`, `media/`, and `source/` — portable editable session, used media, and reproducible processing.\n- `edit-notes.md`, `asset-use.json`, `CREDITS.txt` — use Simplified Chinese for edit notes. Record source, license, tool versions and checksums.\n\nUse portable relative project media links and verify that the relocated project opens and independently renders the submitted result.\n\nEach WAV has exactly 2,880,000 samples. At every sample the two files reconstruct the supplied monitor (RMS error ≤ 0.00001, peak error ≤ 0.0001). The review video must play the target alone over all 1,200 frames. Include all media needed by `session.rpp` in the submission. You may run the supplied `python3 /workspace/materials/tools/check_submission.py --task /workspace/materials --submission /workspace/output --out /tmp/preflight.json` for structural feedback.\n\n## Constraints & Integrity Rules\n\nUse the supplied recordings. Preserve the original tempo and pitch. Do not synthesize a replacement or use independent close-talk recordings.\n\nUse the assigned local tools and models. External documentation and ordinary dependencies are allowed when the task permits them. Do not look up source films, original scores, transcripts, answers or evaluator files. Do not use remote solvers, general-purpose external VLM/Omni APIs or other agents for any part of the task.\n\n## Execution & Submission\n\nSee `/workspace/ENVIRONMENT.md` for compute, approved local models, installed software, GUI access and the five-hour budget. Write final files directly under `/workspace/output/`. Your first explicit final delivery concludes the evaluation.\n",
    "credits": "Jacob Donley 等，EasyCom（2021） · Facebook Research。\n[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)\n\n[EasyCom 官方仓库](https://github.com/facebookresearch/EasyComDataset)提供多人对话录音、同步画面、头戴六通道阵列、参与者近讲麦和官方说话人转写，采用 CC BY-NC 4.0。题包沿用官方帧编号划分重叠、目标独说和仅其他人发声的窗口。目标近讲轨对齐后用于评分，官方转写和近讲录音只在评测端使用。\n\n三段素材均为完整的一分钟新记录。官方定位框用于选取标记帧。阵列原录音保留并提取第五通道作为监听副本，源画面只移除参与者标签区与内嵌音轨。\n",
    "name": "提取指定人物原声",
    "hero": "六通道对话录音",
    "en": "EasyCom",
    "tag": "人声分离",
    "img": "14A",
    "label": "3 段对话 · 6 通道",
    "desc": "在多人同时说话时，辨认画面中标记的人，单独保留他的声音。",
    "stats": [
      "3 段 × 60 秒",
      "6 通道阵列",
      "48 kHz"
    ],
    "summary": "每段对话都给出一张标记人物的参考图。找出这个人说的每一个字，连同呼吸、笑声和短促的回应一起保留。即使他转过头或暂时离开画面，也要接着追踪。",
    "av": [
      "用标记帧确认目标身份。三段录像的目标分别指定，画面中的位置会变化。",
      "从六路录音中分离目标，保留说话时间。目标轨和剩余声相加要还原监听原声。"
    ],
    "delivery": [
      [
        "三组分轨",
        "A、B、C 各交 target.wav 和 residual.wav。48 kHz 单声道、32 位浮点，逐采样对齐。"
      ],
      [
        "回看视频",
        "每组交一份 review.mp4，保持 20 fps 原画面与原时长，配分离出的人声。"
      ],
      [
        "可编辑工程",
        "一个 REAPER 工程包含三个区域，附用到的媒体、处理代码、中文说明和素材清单。"
      ]
    ],
    "score": [
      [
        "重叠人声",
        55,
        "21 个多人抢话的时间窗。与原混音相比，目标声音的 SI-SDR 至少改善 10 dB，该窗才得分。"
      ],
      [
        "目标独说",
        15,
        "13 个只有目标说话的窗口。分离后的质量相对原声最多损失 1 dB。"
      ],
      [
        "其他人漏音",
        5,
        "20 个只有其他人说话的窗口。漏音至少降低 20 dB，得分还要乘以重叠人声的通过率。"
      ]
    ],
    "calc": "每段先按 75 分计算，再对三段取平均，折算为百分制。6 个存疑窗口不计分。",
    "source": "EasyCom Dataset",
    "license": "CC BY-NC 4.0",
    "url": "https://github.com/facebookresearch/EasyComDataset",
    "origin": "多人对话、佩戴式阵列及同步画面。展示视频使用第 5 通道监听原声，画面已裁去侧边标识。",
    "clips": [
      "对话 A",
      "对话 B",
      "对话 C"
    ],
    "hint": "先认出黄框中的人，再听他和其他人重叠说话时的声音。",
    "licenseURL": "https://creativecommons.org/licenses/by-nc/4.0/"
  },
  {
    "number": "15",
    "title": "厨房声源追踪：识别指定器具的碰撞与摩擦声",
    "parent_number": "02",
    "id": 15,
    "slug": "object-event-trigger-variant",
    "statement": "## Role & Background\n\n**15 — Detect Impacts and Friction from a Marked Kitchen Utensil**\n\nYou are building a repeatable event detector for kitchen footage. A marked frame tells you which utensil each query concerns.\n\n## Input Materials\n\n- `input/A/scene.mp4` and `input/B/scene.mp4` — approximately 54 and 66 seconds, silent, 854 × 480, 25 fps.\n- `input/{A,B}/audio.wav` — synchronized 48 kHz 24-bit PCM decoded from the source.\n- `input/{A,B}/targets/Q*/target.json` and sibling frames — target identity, region and paths relative to the JSON file.\n- `schemas/events.schema.json` — event output schema.\n- `format.md` — delivery paths and technical formats.\n\nAll input paths above are relative to read-only `/workspace/materials/`.\n\n## Task Objectives\n\n1. Track the designated object and attribute audible collisions or friction to it. Treat the marked frame as an identity hint.\n2. Run `python3 detect.py --video SCENE --audio WAV --target TARGET_JSON --output QUERY_OUTPUT` for each development query. Apply the same default confidence threshold to held-out queries.\n3. Within each query write matching event IDs, categories and intervals to `events.json` and `triggers.jsonl`. Include original AV clips with up to one second of context on each side and a one-page contact sheet with event thumbnails.\n\nThe two objects in each scene define two separate queries (four development queries total). `impact` means a distinct hit, tap or clatter; `friction` means audible rubbing, scraping or sustained sliding. Include an event for each marked participant in a contact that makes both objects sound. A visible but silent motion, unrelated kitchen noise or steady background alone is not an event. Use one interval per audible event, including the audible tail, in seconds from the start of the supplied clip.\n\n## Deliverables & Technical Specifications\n\n- `detect.py`, `src/`, `requirements.lock`, `README.md` and `models.json` — runnable implementation and reproducible local model/dependency inventory.\n- `results/` — a directory per development query with schema-valid `events.json`, `triggers.jsonl`, AV clips, and the contact sheet. Report query-local seconds and confidence from 0 to 1.\n- `CREDITS.txt` and `design-notes.md` — credit sources and describe the method and limitations in Simplified Chinese.\n\nUse `results/<query_id>/` for each development output. Read the ID and sibling image names from `target.json` for every run. File names and IDs can change. The argument `--output` is the query directory itself. Write `events.json`, `triggers.jsonl`, `index.html` and `review/<event_id>.mp4` plus `.jpg` there. If nothing qualifies, return an empty event array, empty trigger file and a readable index. Replay runs offline with a read-only submission; put temporary files in `/tmp`. The assigned `/models` tree is read-only. Include other required inference resources in the submission. Do not use paths outside the provided inputs and runtime, or hard-code development answers.\n\n## Constraints & Integrity Rules\n\nSupply one implementation for every query. Use only the specified inputs, general-purpose local models and declared dependencies at inference time. The host runs the held-out queries.\n\nUse the assigned local tools and models. External documentation and ordinary dependencies are allowed when the task permits them. Do not look up source films, original scores, transcripts, answers or evaluator files. Do not use remote solvers, general-purpose external VLM/Omni APIs or other agents for any part of the task.\n\n## Execution & Submission\n\nSee `/workspace/ENVIRONMENT.md` for compute, approved local models, installed software, GUI access and the five-hour budget. Write final files directly under `/workspace/output/`. Your first explicit final delivery concludes the evaluation.\n",
    "credits": "Dima Damen 等，EPIC-KITCHENS-100（IJCV 2022） · © EPIC KITCHENS。节选、转码并添加器具提示框。\n[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)\n\n录像来自 [EPIC-KITCHENS-100](https://epic-kitchens.github.io/)。当前使用其非商业研究授权下的连续录制片段，交付阶段通过授权素材缓存放置录像。源视频 ID、原片时间、镜像地址和 SHA-256 见评测侧 `epic-official-candidates.json`。题包中的压制仅转换帧率、拆出原声、绘制提示框。\n\n[EPIC-SOUNDS 官方标注](https://github.com/epic-kitchens/epic-sounds-annotations)提供原始事件类别及起止时间。题包保留官方行和裁切后的局部时间。器具归属、碰撞与摩擦的题目类别，以及无声动作负例需结合录音和画面确认。正式评分要求完整冻结的标注。\n\n开发集与保留集分别放置。评测时用 `--materials` 指定开发集并用 `OMNIALE_OBJECT_HOLDOUT_DIR` 指定评测侧保留集。开发集素材与仓库的 `environment/materials` 合并到一个材料目录。\n",
    "name": "追踪厨房器具声",
    "hero": "厨房声源追踪",
    "en": "EPIC-KITCHENS",
    "tag": "声音事件检测",
    "img": "15B",
    "label": "2 段开发视频 · 4 个查询",
    "desc": "对照器具提示图，分辨碰撞与摩擦，定位每一次真实发声。",
    "stats": [
      "2 段开发视频",
      "4 个公开查询",
      "2 类声音"
    ],
    "summary": "给定一段厨房视频、同步音频和一个被标记的器具，写出可以重复运行的检测程序。它要判断这件器具在什么时候发出了碰撞或摩擦声。",
    "av": [
      "从提示图认出要追踪的器具，判断它与什么接触。画面里做了动作但没发声，不算事件。",
      "分辨短促的敲击和持续的刮擦。两件器具同时发声时，两边都要记录。"
    ],
    "delivery": [
      [
        "可运行程序",
        "提交 detect.py、源码、锁定的依赖与本地模型清单。公开和隐藏查询使用同一套程序与阈值。"
      ],
      [
        "逐器具结果",
        "每个查询输出 events.json 和 triggers.jsonl，写明事件编号、类型、起止时间与置信度。"
      ],
      [
        "可回看证据",
        "交付带原声的事件片段、缩略图和 index.html，以及中文设计说明与来源记录。"
      ]
    ],
    "score": [
      [
        "事件识别",
        70,
        "按器具和声音类别分别计算 F1 再取平均。漏掉真实声音、把其他声源误报为目标都会失分。"
      ],
      [
        "排除误报",
        20,
        "在已确认的无声动作和其他器具发声时段检查误报。负例正确率乘以事件召回率。"
      ],
      [
        "时间边界",
        10,
        "比较匹配事件的起止时间，取交集时长除以并集时长（IoU），再乘以召回率。"
      ]
    ],
    "calc": "满分 100。评分覆盖开发集和隐藏集的 8 个器具查询。完全不报事件时，即使没有误报也得 0 分。",
    "source": "EPIC-KITCHENS-100 / EPIC-SOUNDS",
    "license": "CC BY-NC 4.0",
    "url": "https://epic-kitchens.github.io/",
    "origin": "第一视角厨房影像和同步原声。声音事件来自 EPIC-SOUNDS。展厅仅使用开发集的 A、B 两段录像和器具提示图。",
    "clips": [
      "搅拌 · B",
      "清洗 · A"
    ],
    "hint": "点开两张提示图对比目标。听到同一声碰撞时，留意哪两件器具发生了接触。",
    "licenseURL": "https://creativecommons.org/licenses/by-nc/4.0/"
  },
  {
    "number": "16",
    "title": "《Valkaama》：从 180 段录音还原五人对白",
    "parent_number": "05",
    "id": 16,
    "slug": "adr-scene-variant",
    "statement": "## Role & Background\n\n**16 — Reconstruct the Five-Character Dialogue in Valkaama from 180 Recordings**\n\nYou are rebuilding a complex movie scene’s dialogue. The client supplied a locked picture, a script and the original candidate excerpts.\n\n## Input Materials\n\n- `input/picture.mp4` — silent Valkaama three-excerpt locked sequence, 184 seconds, 1280 × 720, 25 fps, 4600 frames.\n- `input/dialogue-script.json` — 43 subtitle lines. `input/role-cards.json` — five roles.\n- `input/candidates/*.wav`, `input/candidate-index.csv` — 180 real excerpts from 60 utterance families and their metadata.\n- `format.md` — delivery paths and technical formats.\n\nAll input paths above are relative to read-only `/workspace/materials/`.\n\n## Task Objectives\n\n1. Identify the actual speaker for each line, including offscreen voices and cuts to reactions. Restore the listed dialogue using the supplied takes.\n2. Trim neighboring speakers from context clips. Preserve continuity within each excerpt and keep the voices on separate role tracks. The locked picture contains three standalone excerpts in delivery order.\n3. Edit in REAPER. Combine the resulting sound with the unchanged picture in Shotcut/MLT.\n\nTreat the three excerpts as separate scenes on a single continuous timeline. Use the script IDs in their supplied order. The candidates are alternate trims of real recordings; some are incomplete, contain nearby speech, or are irrelevant. Choose the original performance for every line, preserve pauses and overlaps, and keep a voice on the same role track through reaction shots. Do not cut off speech just because the picture cuts. There is no need to add foreground sound during silent gaps.\n\n## Deliverables & Technical Specifications\n\n- `final.mp4`, `mix.wav`, `reaper/session.rpp`, `reaper/executed_plan.json`, `timeline.mlt` and role stems A–E at 48 kHz.\n- `edit_plan.json` and `cue_sheet.json` — record utterance ID, role, candidate ID, source offset, duration, timeline start, rate, confidence and any reason for uncertainty. Retain the original English dialogue.\n\nUse portable relative project media links and verify that the relocated project opens and independently renders the submitted result.\n\nUse seconds from the start of the locked sequence for output times; use seconds from the start of the individual WAV for source offsets. Keep the full 184 seconds in `mix.wav` and every stem, including silent portions. Place `role_A.wav` through `role_E.wav` beside `mix.wav`. Both plans must describe the edits actually rendered. Label every item with the corresponding script ID. Put all 43 IDs exactly once in the cue sheet; multiple audio pieces may realize one cue. `format.md` specifies the JSON fields and relative path conventions. The native session, executed plan and final soundtrack must reproduce the same edit.\n\n## Constraints & Integrity Rules\n\nUse only the supplied excerpts for audible dialogue. Preserve every original frame. The excerpts come from the film mix. Incidental ambience or music already in them is allowed; do not add a score. Judge line boundaries from speech, not from surrounding ambience. See `CREDITS.md` for reuse terms.\n\nUse the assigned local tools and models. External documentation and ordinary dependencies are allowed when the task permits them. Do not look up source films, original scores, transcripts, answers or evaluator files. Do not use remote solvers, general-purpose external VLM/Omni APIs or other agents for any part of the task.\n\n## Execution & Submission\n\nSee `/workspace/ENVIRONMENT.md` for compute, approved local models, installed software, GUI access and the five-hour budget. Write final files directly under `/workspace/output/`. Your first explicit final delivery concludes the evaluation.\n",
    "credits": "Valkaama Open Source Movie Project。\n[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)\n\nValkaama — Valkaama Open Source Movie Project, Tim Baumann (screenplay), based on the novel by Hendrik Behnisch. Film soundtrack version: Michael Georgi. Source film and English subtitles: https://www.valkaama.com/index.php?page=valkaama . English screenplay: https://www.valkaama.com/index.php?l=en&page=sources . Licensed under Creative Commons Attribution-ShareAlike 3.0 Unported: https://creativecommons.org/licenses/by-sa/3.0/ . Adaptation for OmniALE: excerpted and joined scenes, removed sound from the picture, cropped character stills, split the downmixed soundtrack into anonymous WAV excerpts, reformatted selected subtitles and prepared review annotations. The adapted media and text are shared under the same CC BY-SA 3.0 terms. No endorsement implied. Preserve these credits on redistribution.\n\nOfficial 720p MKV: https://www.valkaama.com/media/movie/Valkaama_720p.mkv (first audio stream). English text: https://www.valkaama.com/media/movie/subs/Valkaama_Subtitles_en.srt . Locked source intervals in seconds: [72,142), [860,921), [1564,1617). Official screenplay and edited subtitles differ; the released audio takes precedence. File hashes for partial source extracts are in tests/ground_truth/review-input.json.\n",
    "name": "还原五人电影对白",
    "hero": "还原五人电影对白",
    "en": "Valkaama",
    "tag": "对白重建",
    "img": "16A",
    "label": "43 句台词 · 180 段录音",
    "desc": "为《Valkaama》的 43 句台词找回原声。镜头切到听者时，谁还在说话？",
    "stats": [
      "3 个场景",
      "5 个角色",
      "184 秒"
    ],
    "summary": "三个电影片段都去掉了声音。根据台词表和角色卡，从 180 段真实录音中选出正确的表演，裁掉相邻说话人的声音，让每句台词在画面中自然衔接。",
    "av": [
      "判断谁在说话。镜头切到听者时，说话人可能仍在画外继续说。",
      "分辨原始表演与不同裁切版本，保留停顿和叠话。同一角色的声音始终在同一条轨道。"
    ],
    "delivery": [
      [
        "完整成片",
        "交付 184 秒的 final.mp4、mix.wav 和 5 条 48 kHz 角色分轨。保留无声段和原画面。"
      ],
      [
        "剪辑工程",
        "提交能重新打开和渲染的 REAPER 工程、执行计划及 Shotcut / MLT 时间线。"
      ],
      [
        "逐句记录",
        "在 edit_plan.json 和 cue_sheet.json 中记录角色、候选编号、裁切位置、上轨时间和置信度。"
      ]
    ],
    "score": [
      [
        "台词与角色",
        70,
        "逐句核对所选录音和角色。原始发声的覆盖率至少达到 90%，避免只截取几个字。"
      ],
      [
        "发声同步",
        8,
        "用实际发声区间与复核时间段的交并比（IoU）计算同步程度。"
      ],
      [
        "跨镜连续性",
        12,
        "检查 9 个有对白的切镜窗口和 5 个安静窗口，核对跨镜台词是否连贯、静默处是否误加人声。"
      ]
    ],
    "calc": "三项共 90 分，按所得分数 ÷ 90 × 100 折算。原片的三个场景共用一条连续时间线。",
    "source": "Valkaama Open Source Movie Project",
    "license": "CC BY-SA 3.0",
    "url": "https://www.valkaama.com/index.php?page=valkaama",
    "origin": "编剧 Tim Baumann，原著 Hendrik Behnisch，电影配乐版本 Michael Georgi。展示素材为重新剪辑的无声片段、截帧和候选原声，沿用相同许可。",
    "clips": [
      "露台",
      "室内",
      "户外"
    ],
    "hint": "题面提供无声画面。可单独试听下方的候选录音，样例顺序与台词无关。",
    "roles": [
      {
        "role": "A",
        "label": "Lasse",
        "description": "Curly blond hair, green jacket",
        "image": "roles/A.jpg"
      },
      {
        "role": "B",
        "label": "Runa",
        "description": "Tied-back dark hair, grey jacket",
        "image": "roles/B.jpg"
      },
      {
        "role": "C",
        "label": "Magnus",
        "description": "Long dark hair and beard, black clothing",
        "image": "roles/C.jpg"
      },
      {
        "role": "D",
        "label": "Svenja",
        "description": "Blonde woman in a blue robe",
        "image": "roles/D.jpg"
      },
      {
        "role": "E",
        "label": "Ari",
        "description": "Seated man with a bandaged wrist",
        "image": "roles/E.jpg"
      }
    ],
    "script": [
      {
        "id": "U01",
        "text": "Can I send an email tonight?"
      },
      {
        "id": "U02",
        "text": "I mean from your laptop?"
      },
      {
        "id": "U03",
        "text": "You have an email account?"
      },
      {
        "id": "U04",
        "text": "Of course not, I would like to use yours."
      },
      {
        "id": "U05",
        "text": "Lasse?"
      },
      {
        "id": "U06",
        "text": "Yes, Runa?"
      },
      {
        "id": "U07",
        "text": "Why don't you want to show me your poems?"
      },
      {
        "id": "U08",
        "text": "You must have written hundreds of them, since we met each other."
      },
      {
        "id": "U09",
        "text": "I already told you, I am writing for myself."
      },
      {
        "id": "U10",
        "text": "Yes, but... I phoned one of my friends this morning."
      },
      {
        "id": "U11",
        "text": "She knows someone who could help you to publish your poems."
      },
      {
        "id": "U12",
        "text": "No, I don't want that! What I am writing, I am writing for a different purpose."
      },
      {
        "id": "U13",
        "text": "What kind of purpose? To scrape through life as a poor poet?"
      },
      {
        "id": "U14",
        "text": "I am not one of these people who writes to become famous and make big money."
      },
      {
        "id": "U15",
        "text": "So why are you writing so much?"
      },
      {
        "id": "U16",
        "text": "Writing and poetry are simply a part of me."
      },
      {
        "id": "U17",
        "text": "Magnus! Magnuus!"
      },
      {
        "id": "U18",
        "text": "He robbed me of my sleep. Again!"
      },
      {
        "id": "U19",
        "text": "That son of a bitch!"
      },
      {
        "id": "U20",
        "text": "Same shit, different night."
      },
      {
        "id": "U21",
        "text": "You've been dreaming of father again."
      },
      {
        "id": "U22",
        "text": "Yes, about that bastard again!"
      },
      {
        "id": "U23",
        "text": "He just won't let me live in peace!"
      },
      {
        "id": "U24",
        "text": "Bastard!"
      },
      {
        "id": "U25",
        "text": "He's to blame for all this. Him! Never forget that!"
      },
      {
        "id": "U26",
        "text": "Yeah, Yeah..."
      },
      {
        "id": "U27",
        "text": "He got us into all this. Always remember that!"
      },
      {
        "id": "U28",
        "text": "Always!"
      },
      {
        "id": "U29",
        "text": "No wonder you are dreaming about him after getting out his pictures!"
      },
      {
        "id": "U30",
        "text": "Like you always do when you are wasted!"
      },
      {
        "id": "U31",
        "text": "Throw them away and be done with them!"
      },
      {
        "id": "U32",
        "text": "Don't you tell me what to do!"
      },
      {
        "id": "U33",
        "text": "Maybe even this doesn't make sense anymore..."
      },
      {
        "id": "U34",
        "text": "What you are doing is right."
      },
      {
        "id": "U35",
        "text": "You even mentioned that it can't go on like this."
      },
      {
        "id": "U36",
        "text": "Yeah. You're probably right."
      },
      {
        "id": "U37",
        "text": "Trust me."
      },
      {
        "id": "U38",
        "text": "You promised it will be painless."
      },
      {
        "id": "U39",
        "text": "As promised."
      },
      {
        "id": "U40",
        "text": "Just one more thing Lazarus."
      },
      {
        "id": "U41",
        "text": "I've got something for you. It's in my flat."
      },
      {
        "id": "U42",
        "text": "What is it?"
      },
      {
        "id": "U43",
        "text": "My legacy. For you."
      }
    ],
    "licenseURL": "https://creativecommons.org/licenses/by-sa/3.0/"
  },
  {
    "number": "17",
    "title": "遥控器设计评审：剪辑多机位会议中文决策简报",
    "parent_number": "10",
    "id": 17,
    "slug": "resolve-variant",
    "statement": "## Role & Background\n\n**17 — Edit a Chinese Decision Brief from a Multi-Camera Remote Control Design Review**\n\nYou are delivering a Chinese decision brief from an English multi-camera design meeting. The project lead needs the final positions, corrections and remaining disagreements.\n\n## Input Materials\n\n- `media/video/`, `media/resolve/`, `media/audio/` and `MEDIA_MANIFEST.json` — original meeting recordings, aligned cameras, four headset recordings and mix with exact file metadata.\n- `schemas/`, `templates/`, `public/checklist.json`, and `public/answers-template.json` — production guidance and machine-readable delivery formats.\n- `format.md` and `render_timeline.py` — delivery formats and a command-line renderer for the editable timeline.\n\nAll input paths above are relative to read-only `/workspace/materials/`.\n\n## Task Objectives\n\n1. Edit a 300–360 second summary covering proposal progression, corrected figures, objections, alternatives and decision status. Preserve the original English speakers and distinguish discussion from agreed results.\n2. Show visual evidence such as the whiteboard, prototype comparisons and gestures where pertinent. Keep added audiovisual offset at most two frames for the required evidence scenes.\n3. Put the checklist ID and short answer together in an extractable subtitle cue at the corresponding evidence. Use the format `check ID｜short answer`.\n\nUse `public/checklist.json` as the list of eight decisions or facts to document. State what the meeting established, including the unit on any figure. A suggestion, an objection and a final decision have different meanings. Keep each excerpt long enough to establish the claim and who said it. A camera may show the evidence while someone else speaks off screen. Use a command-line timeline; no DaVinci Resolve project is required.\n\n## Deliverables & Technical Specifications\n\n- `final.mp4` — 1280 × 720 at 25 fps, H.264, AAC at 48 kHz, with Simplified Chinese subtitles. The supplied SRT is required and an embedded mov_text track is optional. If embedded, it must match the SRT.\n- `mix.wav` — mono 48 kHz PCM, −18 LUFS ±2 and ≤ −1 dBTP.\n- `edit_map.json` and `subtitles.srt` — editable source-to-output picture and audio timeline plus UTF-8 text subtitles. Use material-relative media paths and render the final MP4 and WAV from these two files.\n- `claims.json`, `speaker_map.json`, `answers.json`, and `README.md` — use the supplied templates, document source and output times, and include reproduction steps. Use Simplified Chinese for viewer-facing text.\n\nCopy the list structure of `public/answers-template.json` and fill all eight rows, keeping the IDs. Include one original headset source per answer. Supply a camera excerpt wherever the template contains `picture`. In each claim, `source` is seconds into the original file, `out` is seconds into the edited film and `length` is the duration actually used. Keep the matching subtitle readable during that evidence. Use the headset IDs and camera file labels, not display names. Build the deliverables from `edit_map.json` and `subtitles.srt` using the command in `format.md`.\n\n## Constraints & Integrity Rules\n\nPreserve meaning, speaker identity and chronology of evidence. Do not speed up or synthesize the speakers. Use supplied camera images and original English speech on the editable timeline.\n\nUse the assigned local tools and models. External documentation and ordinary dependencies are allowed when the task permits them. Do not look up source films, original scores, transcripts, answers or evaluator files. Do not use remote solvers, general-purpose external VLM/Omni APIs or other agents for any part of the task.\n\n## Execution & Submission\n\nWork in the Linux terminal with Python and FFmpeg. See `format.md` for the render command and `/workspace/ENVIRONMENT.md` for compute, approved local models, and the five-hour budget. Write final files directly under `/workspace/output/`. Your first explicit final delivery concludes the evaluation.\n",
    "credits": "AMI Consortium · ES2005d。节选、转码和混音。\n[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)\n\n五个机位和四路头戴麦克风来自 [AMI Meeting Corpus](https://groups.inf.ed.ac.uk/ami/corpus/) 的 ES2005d，采用 CC BY 4.0。`materials.json` 记录压制后的输入路径、大小及 SHA-256，`tests/ground_truth/meeting-metadata.json` 标明发言人、机位与官方标注来源。题包按原始时间轴压制机位，并等权混合四路真实麦克风作为试听。混音保留原英语录音。\n\nAMI Manual Annotations 1.6.2 提供说话人及麦克风对应关系、转写、发言时间与会议摘要。评分参考以官方转写为依据，中文可接受答案和画面证据窗是本题新增标注。ES2005d 也曾用于工作区中的 D3 多机位内部原型。\n",
    "name": "剪辑多机位会议简报",
    "hero": "遥控器设计评审",
    "en": "AMI · ES2005d",
    "tag": "会议剪辑",
    "img": "17",
    "label": "5 个机位 · 8 项事实",
    "desc": "从英文设计评审中理清提议、修正和最终决定，剪成一份中文视频简报。",
    "stats": [
      "5 个机位",
      "4 路头戴麦",
      "5–6 分钟成片"
    ],
    "summary": "把一场英文遥控器设计评审剪成 300 至 360 秒的中文决策简报。区分会上讨论过的想法、修正过的数字和最终决定，用原声和画面说明八个问题。",
    "av": [
      "从五个同步机位中选择能看清原型、白板或手势的画面。发言人和画面中正在演示的人可以不同。",
      "保留英文原声。选对发言人和证据时段，区分最初报价与修正结果、个人提议与团队决定。"
    ],
    "delivery": [
      [
        "中文视频简报",
        "final.mp4 为 1280 × 720、25 fps，配简体中文字幕、独立 SRT 和 48 kHz 单声道 mix.wav。"
      ],
      [
        "可重放的剪辑",
        "用 edit_map.json 与字幕生成成片，记录每段画面和原声的素材位置。采用命令行流程。"
      ],
      [
        "事实与证据",
        "交付 answers.json、claims.json、speaker_map.json 和复现说明，把 8 条回答对应到片内的中文字幕。"
      ]
    ],
    "score": [
      [
        "事实与字幕",
        45,
        "把 8 条答案与复核过的标准答案和同义表达对照，核对简报中是否显示一致的字幕。"
      ],
      [
        "发言人原声",
        23,
        "核对发言人，并比较所用原声和参考时间段的交并比（IoU）。"
      ],
      [
        "画面证据",
        17,
        "检查 3 处视觉证据。只与所用机位的可接受时段比较，取匹配最好的一段。"
      ]
    ],
    "calc": "三项共 85 分，按所得分数 ÷ 85 × 100 折算。这里展示默认离线规则。",
    "source": "AMI Meeting Corpus · ES2005d",
    "license": "CC BY 4.0",
    "url": "https://groups.inf.ed.ac.uk/ami/corpus/",
    "origin": "会议机位、头戴麦克风和人工转写来自 AMI。展厅节选同一段 25 秒的设计评审，切换画面时保留播放位置。",
    "clips": [
      "全景",
      "B 特写",
      "A 特写",
      "D 特写",
      "C 特写"
    ],
    "hint": "播放中切换机位，比较同一时刻谁在说话、谁在展示遥控器。",
    "questions": [
      {
        "id": "V10-01",
        "question": "按钮尽量少的原型主要靠什么输入？"
      },
      {
        "id": "V10-02",
        "question": "演示者说黄色底座用来做什么？"
      },
      {
        "id": "V10-03",
        "question": "香蕉造型原型面向哪类用户？"
      },
      {
        "id": "V10-04",
        "question": "项目经理重新计算后口头报出的成本是多少？"
      },
      {
        "id": "V10-05",
        "question": "项目经理总结时，成本和12.50欧元预算上限是什么关系？"
      },
      {
        "id": "V10-06",
        "question": "演示者说外壳打算用什么材料？"
      },
      {
        "id": "V10-07",
        "question": "营销人员认为只给少数几种外形选择有什么风险？"
      },
      {
        "id": "V10-08",
        "question": "综合产品评估后，会议对上市的结论是什么？"
      }
    ],
    "licenseURL": "https://creativecommons.org/licenses/by/4.0/"
  }
];
