# 器具声事件触发器

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/object-event-trigger/)

## 复算

评分端需提供冻结的器具归属事件与困难负例。官方场景事件可作为标注线索。

```sh
python tools/score_object.py --reference /path/to/events-reference.json --predictions /path/to/events.json --output score.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
