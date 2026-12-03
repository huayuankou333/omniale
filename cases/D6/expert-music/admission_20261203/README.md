# 专家音乐研习

[题面](TASK.md) · [评分与实测](public/SCORING.md) · [材料及来源](PROVENANCE.json) · [展示页](https://huayuankou333.github.io/omniale/expert-music/)

## 复算

评分端需提供MuSP 与 HumMusQA 的官方答案按题号汇总到 tools/answer-key.json。网站单独验收。

```sh
node tools/score_expert_music.mjs tools /path/to/answers.json
```

`tools/` 在评测端运行。运行环境与所需工具见评分说明。实际分数与待核评分项见评分说明。
