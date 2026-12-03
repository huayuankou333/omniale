# 复杂电影场景的跨镜头对白重建

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/adr-scene/)

## 复算

评分端需提供冻结的同源映射、角色、发声/口型区间及跨镜连续性项。

```sh
python tools/measure_adr_render.py /path/to/staged-case /path/to/submission /path/to/oracle.json measured.json
python tools/score_adr.py 05 /path/to/oracle.json /path/to/measured.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。

在实际媒体包根目录的 `infrastructure/` 放入本目录的原生重放工具。可通过 `FFMPEG_PATH`、`FFPROBE_PATH`、`REAPER_PATH` 和 `REAPER_CFG` 指定工具和配置。`measure_adr_render.py --help` 显示参数。
