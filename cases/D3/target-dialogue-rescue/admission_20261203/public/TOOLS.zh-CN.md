# 工具与交接检查

题包根目录在解题容器中只读挂载为 `/workspace/task`，提交写到 `/workspace/submission`。组织者原始近讲轨、标注、控制脚本、评分单元和报告不挂入解题容器。Docker socket、服务器凭据和其他 case 目录不开放给解题进程。

环境镜像为 `omniale-av-rescue:20261123`，CPU 版本 PyTorch 2.5.1，提供 REAPER、FFmpeg、NumPy、SciPy、SoundFile、h5py。没有预装本题答案、分离结果或专用人物模板。是否能直接读取候选模型所需的音视频，需在未来模型测试的接口预检中确认；允许模型使用 FFmpeg/脚本和可用的视听工具。

基础结构检查：

```sh
python3 /workspace/task/tools/check_submission.py \
  --task /workspace/task --submission /workspace/submission \
  --out /workspace/submission/preflight.json
```

脚本只检查文件、采样规格、长度、有限采样值、残余重组、预览流和工程相对媒体路径。它不检查身份、泄漏、漏词、伪影、版权真实性，也不代替 REAPER 原生打开。通过该脚本不表示声音合格。

可以在 REAPER 中静音/独奏切换原混合与目标轨，做相同目标电平的 A/B。目标与残余通常不同时作为成片监听。若做破坏性离线处理，保留处理参数、脚本、版本及最后的 stems，方便接手人复现。

不需要购买或申请任何特定分离模型。受限模型访问失败时应选择可用工具；测试运行者须先保证通用依赖/下载路径和资源配额可用，不将供应商接口故障算作题目内容失败。
