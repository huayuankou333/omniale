# Spring 自然场景拟音

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/spring-foley/)

## 复算

评分端需提供Spring 自己的 50 个事件参考、可加和的贡献轨和听评记录。

```sh
python tools/measure_foley.py /path/to/oracle.json /path/to/verified-replay --engineering /path/to/replay-gate.json > measured.json
python tools/score_foley.py /path/to/oracle.json measured.json --review /path/to/listening.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
