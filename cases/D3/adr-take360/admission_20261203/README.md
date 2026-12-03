# 从 360 条录音中选对对白表演

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/adr-take360/)

## 复算

评分端需提供不含候选情绪和强度字段的 v6 媒体包、官方候选映射及核定口型区间。

```sh
python tools/measure_adr_render.py /path/to/staged-case /path/to/submission /path/to/oracle.json measured.json
python tools/score_adr.py 03 /path/to/oracle.json /path/to/measured.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。

在实际媒体包根目录的 `infrastructure/` 放入本目录的原生重放工具。可通过 `FFMPEG_PATH`、`FFPROBE_PATH`、`REAPER_PATH` 和 `REAPER_CFG` 指定工具和配置。`measure_adr_render.py --help` 显示参数。
