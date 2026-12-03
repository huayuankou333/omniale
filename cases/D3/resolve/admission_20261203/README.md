# Resolve 长会议中文简报

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/resolve/)

## 复算

评分端需提供AMI 官方音视频、事实和机位证据、可定位字幕及工程重放。

```sh
python tools/measure_resolve.py /path/to/oracle.json /path/to/claims.json /path/to/final.mp4 /path/to/ami-media --native-replay /path/to/replay.mp4 > measured.json
python tools/score_structured.py /path/to/oracle.json /path/to/claims.json measured.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
