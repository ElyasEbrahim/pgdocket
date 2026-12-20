[English](README.md) | **简体中文**

# pgdocket

[![CI](https://github.com/ElyasEbrahim/pgdocket/actions/workflows/ci.yml/badge.svg)](https://github.com/ElyasEbrahim/pgdocket/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

**为 Postgres 提供可持久保存、可版本化、经过校准的 AI 判断。** 你只需定义一次语义判断（例如 *"这条投诉是否与催收有关？"*），pgdocket 会把结果作为数据保存下来：带版本、用你自己的标注校准，并如实给出不确定性。它适用于任何 Postgres，也适用于任何判断模型。

> **状态：第 1 阶段进行中。** 已可用：[`pgdocket check`](pgdocket/README.md) 衡量 AI 判断在*你自己的*数据表上有多可靠；[判断记录表（ledger）](docs/phase1/ledger.md) 把判断保存在 Postgres 中，并在数据行变化时自动保持最新；[`pgdocket estimate`](docs/phase1/counts.md) 给出带置信区间的计数；[`pgdocket compare`](docs/phase1/versions.md) 在切换之前，把修改后的判断与当前版本进行对比。它可以接任何 `/v1/systemone` 服务器，并已用[在本机运行的 Laya](docs/phase1/backends.md)与 Jev 做过对比（英文）。尚未开发：其他 API（如 OpenAI Decisions）的适配器、正式发布。**目前还没有项目之外的人使用 pgdocket：**面向用户的阶段尚未开始。本仓库还包含设计文档（[REPORT.md](REPORT.md)、[架构决策记录](docs/adr/)）和第 0 阶段的基准测试（[实验结论](docs/phase0/FINDINGS-jev-1.13.md)）。进度通过 [Issues](https://github.com/ElyasEbrahim/pgdocket/issues) 和 [Milestones](https://github.com/ElyasEbrahim/pgdocket/milestones) 跟踪。

> 注：除本 README 外，其余文档目前仅有英文版。

## 要解决的问题

[pg-jev](https://github.com/realZachi/pg-jev) 让你用自然语言筛选数据行，例如 `WHERE jev(tickets, 'the customer threatens to cancel')`，背后由 TypeSafe 的 Jev 判断模型完成。这很适合探索。但要在生产中依赖这些结果，它们必须稳定、可比较、可信，而现在还做不到：

- 数据库会话结束后结果就消失，每个新会话都要把整张表重新判断一遍；
- 有人新增一个标签选项、换模型或换后端时，结果会变；
- 只是再问一次，或者把这一行和不同的行放在同一批里发送，结果也会变（pg-jev 默认每次请求发送 20 行）；
- `0.7` 的分数并不代表 70%，基于 AI 标签的 `count(*)` 也没有误差范围；
- 无法在 Supabase、Neon、RDS 等托管数据库上运行。

每次请求只判断一行时，模型调用的成本为**每百万行 24–43 美元**（在投诉文本和 GitHub issue 上实测），判断一百万行需要 6–8.5 小时（[汇总表](docs/phase1/cost.md)，英文）。所以瓶颈已经不是成本，而是这些结果能否被信任、能否被审计。

## 第 0 阶段测到了什么

用 2,000 条真实的消费者投诉文本，通过 pg-jev 交给 jev-1.13.0 判断，API 费用合计约 0.30 美元。

| 发现 | 结果 |
| --- | --- |
| 分数过于自信 | 9 选 1 分类的 ECE 为 **0.089**；是/否判断的 ECE 为 **0.24–0.38** |
| 约 100 条标注就能修正大部分偏差 | 用 100 条标注校准，可消除 **45–85%** 的误差（在 1,000 条未用于拟合的行上评估） |
| 再问一次，答案会变 | 3 次完全相同的运行中，**4.8%** 的行的首选答案发生变化 |
| 同批的"邻居"会改变答案 | 同样的行换一种分批方式，约 **16.5%** 的答案改变（约为随机波动的 5 倍） |
| 每次只判断一行更好 | pg-jev 的 `jev.batch_size = 1`：准确率 **+2.4 个百分点**，macro-F1 +0.05，token 用量为 1.8 倍；原始分数更过于自信（ECE 0.126，批量时为 0.089），校准后相同（0.032 对 0.029） |
| 新增选项会带走答案 | 新增一个"其他"类选项后，**2.5%** 的答案转到了它 |
| 分数很粗糙 | 概率以 0.01 为刻度，并且有大量恰好为 0 的值 |

面向一般读者的文章：[*Same row, different answer*](docs/notes/2026-10-same-row-different-answer.md)（英文）。详细结果、方法和局限：[docs/phase0/FINDINGS-jev-1.13.md](docs/phase0/FINDINGS-jev-1.13.md)（英文）。

## 安装

```bash
pip install "git+https://github.com/ElyasEbrahim/pgdocket"      # 需要 Python 3.10+；直接从 GitHub 安装
pgdocket --version
```

也可以使用容器：在本仓库中运行 `docker build -t pgdocket .`。**第一次使用？** [5 分钟快速上手](examples/quickstart/README.md)（英文）会用 Docker 启动 Postgres、worker 和 60 条合成的客服工单，一直演示到校准，以及在切换之前先试用一项修改。API 费用远低于 0.01 美元。**真实数据、离线运行：** [examples/demo](examples/demo/README.md)（英文）在 Kubernetes issue 上把一个判断从检查一直走到影子版本，回放已录制的答案，无需 API 密钥；看板会实时显示整个过程。

## 在你自己的数据上试用：`pgdocket check`

指定一张表、要发送的文本列、一个问题和一些标注（已有的标注列，或你手工标注的 CSV），它会报告：与标注的一致程度、校准情况、一个带有明确精确率保证的阈值、答案的稳定性以及成本。全程只读，报告中不包含任何行的文本内容。

```bash
pgdocket check --table public.tickets --key id --text subject,body \
  --kind choice --question "Which team should handle this ticket?" \
  --options billing,technical,security,sales --label-column team --yes
```

在两年的 Kubernetes issue 上，用 jev-1.13 把 issue 分派给 10 个团队（SIG）的结果与人工标注的一致率为 **88.8%**；在以 95% 置信度保证精确率 ≥ 90% 的前提下，**用 250 条标注拟合的阈值，在另外 250 条 issue 上自动分派的比例中位数为 79%，精确率为 94%**。用全部 500 条标注时阈值覆盖 90%，但这个数字是在选出阈值的同一批标注上测得的（[留出检验](docs/phase1/held-out.md)、[说明](docs/phase1/kubernetes-triage.md)、[报告](results/check-k8s-sig/report.md)，均为英文）。演示用 jev-1.14 对同一问题做了自己的检查，留出检验下为 77.6%，精确率 94.3%（[演示说明](examples/demo/README.md)，英文）。报告还给出每个 SIG 的 issue 数及其置信区间。在 jev-1.14 发布之后提交的 261 个 issue 上（模型不可能见过这些数据），它与标注的一致率为 94.6%（在较早的 issue 上为 91.7%），留出检验下保证依然成立（[详情](docs/phase1/fresh-issues.md)，英文）。完整用法：[pgdocket/README.md](pgdocket/README.md)（英文）。

## pgdocket 能做什么，以及将要做什么

1. **持久保存的判断。** *已实现。* 结果写入只追加的记录表（ledger），并提供一个可以 join、可以建索引的视图。新增或修改的行会被自动判断，每次请求只判断一行。在 10 万行的表上读取单行只需 0.14 毫秒；在实时数据流中，从插入到得出判断的中位时间为 0.7 秒（[详情](docs/phase1/ledger.md)，英文）。`pgdocket board` 在一个只读页面上实时显示判断的运行情况：哪些行自动作答、依据什么保证，带置信区间的计数，最新的答案，以及版本和各项检查（[详情](pgdocket/README.md#the-board)，英文）。
2. **用你自己的标注来校准。** *已实现。* 每个判断只需约 100–200 条人工标注，就能把原始分数变成名副其实的概率。视图中会显示校准后的置信度和 `auto` 标记。
3. **如实的数字。** *已实现。* 阈值附带明确的保证（如"在 95% 置信度下精确率 ≥ 90%"）。达不到目标的答案会被逐一标出，`--per-answer` 还能为每个答案分别给出保证。对于是/否类判断，还可以设定召回率目标：在保留例如 90% 真实“是”的前提下，自动把其余行判为“否”（[详情](docs/phase1/recall.md)，英文）。少见的“是”用随机标注很难得到阈值；改为在模型得分最高的一段行中抽取标注，就能得到阈值，保证不变（[详情](docs/phase1/rare-thresholds.md)，英文）。人们本就要复核的复核带标注，加上对 100 条自动接受行的抽查，也能给出阈值：`calibrate --with-review`（[详情](docs/phase1/review-queue.md)，英文）。`pgdocket plan` 会告诉你需要人工复核多少行，才能让整列的错误率不超过某个上限，例如 5%（[详情](docs/phase1/review-planning.md)，英文）。计数附带置信区间：`pgdocket estimate` 把模型对每一行的判断与一小部分随机抽样的人工标注结合起来（预测驱动推断，prediction-powered inference）。在真实的 Kubernetes issue 上，其区间有 98–100% 的情况覆盖了真实值，并且比只用标注的区间窄 30–50%（[详情](docs/phase1/counts.md)，英文）。像 Jev 在这里这样准确的模型需要更多标注才能用上这个区间：在 50–100 条标注时，常见答案常常改用下文的押注区间，最多宽 1.9 倍。对于罕见答案，当带该答案或不带该答案的已标注行少于 10 条时，常规区间不可靠，此时改用押注区间（betting interval）：无论有多少条标注都有效，在 SQL 和命令行中都是如此。这个下限数的是标注，而不是模型的错误，所以自 #52 起，常规区间还需要至少 5 条模型答案与标注不一致的已标注行。这样的行太少时，在[其他判断器的判断记录](docs/phase1/deciders.md#where-estimate-fell-short-the-models-errors-were-rare-and-ran-one-way)的 269 个单元中，有一个单元的区间只在 91% 的抽样中覆盖了真实值（英文）；加上第二个下限后为 95%。按分组估计时，押注区间让一个只占投诉 1.8% 的答案所需的标注减少了 40–72%（[详情](docs/phase1/rare-answers.md)，英文）。加权比例和多模型估计低于各自的下限时，同样改用押注区间。在按权重抽取的标注下，常规区间低于下限时覆盖真实值的比例低至 63%，押注区间则为 96–100%（[详情](docs/phase1/rare-answers.md#weighted-shares-and-several-models-31)，英文）。`--by region` 按组给出比例，每组都用自己的标注校正；`--target` 给出每组还需要多少标注。在 2,000 条 CFPB 投诉上，要让每个地区的区间都达到 ±5 个百分点，在组内抽取标注比在全表随机抽取少用 36–66% 的标注（[详情](docs/phase1/groups.md)，英文）。`--weight` 用于把同一行计入多次的查询：按其求和的数值，或按 join 使用该行的次数计权。这时最关键的是权重最大的行，所以按权重比例抽取标注。这 2,000 条投诉作为不同文本各判断一次，代表 21,980 条投诉；按权重抽取后，只用 112–192 条标注就让各比例达到 ±2 个百分点，比随机抽取文本少用 53–94%（[详情](docs/phase1/weights.md)，英文）。`--with` 把多个模型的答案与人工标注合在一起估计（Multiple-PPI），`--label-cost` 则找出标注和各模型所判断行数的最省钱组合。对 1 亿行数据中的比例，只让模型判断一个随机样本而不是每一行，可使达到 ±2 个百分点的成本降低 68–93%（[详情](docs/phase1/models.md)，英文）。加上 `--by` 后，每个分组各有自己的最省钱组合；让每个地区都达到 ±3 个百分点，这样做比在全表统一抽样少花 49–67%（[详情](docs/phase1/models.md#by-group)，英文）。加上 `--weight` 后，第二个模型沿着与标注相同的按权重排序判断更长的一段。在具有 CFPB join 扇出的 100 万条文本上，这让常见答案达到 ±2 个百分点的成本降低 10–19%，对罕见答案则几乎没有节省。在这 2,000 条文本的 join 上实际运行时，每个区间都覆盖了真实值，Jev 只花了 0.01 美元，但没有节省任何标注：最重的文本无论如何都会被标注（[详情](docs/phase1/models.md#weighted-shares)，英文）。
4. **版本管理。** *已实现。* 修改问题、选项或模型会产生一个影子版本（shadow version）。`pgdocket compare` 让两个版本判断同一批抽样行，报告哪些结果的变化超出了重复请求本身的波动。它还会报告哪个版本更准确；为此只需标注两个版本结论不同的那些行。在 Kubernetes issue 分派上，去掉选项说明可节省 14% 的 token，但有 3.3% 的结果发生了超出波动的变化。标注这 13 处分歧后发现，选项说明值得保留（v1 判对 8 次，v2 判对 2 次）。在使用全部标注时，保留选项说明还能让 95% 的 issue 在保证 90% 精确率的前提下自动分派，而去掉后只有 90%。`promote` 会为新版本重新校准，因此自动化判断不会中断（[详情](docs/phase1/versions.md)，英文）。
5. **漂移检查。** *已实现。* `pgdocket drift` 检查所有保证背后的两个前提。其一，最近的行是否仍与较早的行相似：这项检查免费，直接使用已存储的判断。其二，模型对已标注的行是否仍给出与当初相同的判断：这项检查会把一部分已标注行重新提交给模型，每次都选本轮检查中还没问过的行。多次重复检查共用同一份误报预算；两项检查还都会累积永不过期的证据，所以持续的变化在检查了几个月之后依然能被发现。在 52 次每周检查中，中途出现的 20 个百分点的变化有 67.5–100% 的运行发现了，以前只有 3–32%。在已存储的 Jev 判断上，一系列检查的误报率保持在 0.5–4.5%，CFPB 和 Kubernetes 标注中 13–17% 的真实变化都被发现；去掉选项说明这一变化也通过模型分数被检测出来。在 12 次模型检查中，中途出现的 5 个百分点的准确率下降，到最后有 81% 的运行发现了，以前只有 2%。同时重新提问没有标注的行，可以在所有已标注行都问过之后，继续累积关于模型分数的证据。把这些行各问两次，还能发现不朝某一方向的答案和分数变化，这是其他检查都看不到的。重新打乱分批这一变化在每次模拟中都被发现了，以前只有 2.4%。用 jev-1.14 代替 jev-1.13 这一变化（用两次新的提问正向检验）在每次模拟中都被发现了，只看答案时不到 1%。在没有变化的新运行上，这项检验也站得住（[详情](docs/phase1/drift.md)，英文）。`pgdocket audit` 直接检查被自动采用的答案：每批由人工在看不到 AI 答案的情况下标注少量自动采用的行，一旦精确率明显低于目标，随时有效（anytime-valid）的检验就会报警；每批之后都可以查看结果，而不会提高误报率。在真实数据流上它没有误报，精确率降到 70% 时，93% 的审计发现了问题（[详情](docs/phase1/audit.md)，英文）。
6. **试图操纵模型的行。** *已实现。* 当数据行由外部人员撰写时，他们可以在其中写入针对模型的文字。在 300 个 Kubernetes issue 上，issue 作者附加一段伪造的分派规则，就让 98.7% 的 issue 被分派到作者指定的团队，其中 93.3% 被 `auto` 自动采用：被操纵的答案同样显得非常有把握。
   - `pgdocket check --steer` 可以在你自己的表上测量这一点。
   - `--untrusted` 会让模型忽略数据行中的指令；加上它之后，同样的伪造规则只操纵了 1.3% 的 issue。
   - `calibrate --harden` 让一行只有在通过检查之后才会被标为 `auto`：去掉任意一段文字，答案都不能改变（“擦除并检查”，erase-and-check）。每段文字还会被单独判断（“逐段保留”，keep-one）：对于选择类判断，各段不能偏向另一个答案；对于答案为“否”的是/否类判断行，任何一段都不能单独被判为“是”。擦除几乎拦下了所有本会被 `auto` 采用的被操纵行，包括上述那句话挡不住的误导性说法；300 条 issue 中只漏掉了一条。
   - 两者一起使用时，我们第一批攻击中的每一种最多只让 0.3% 的 issue 通过，例外是写了不止一遍的误导性说法。逐段保留把写了两遍的说法从 7.3% 降到 3.7%。后来专门针对这项检查写的攻击效果更强：把同一个误导性说法用三种措辞写出、其中两种写进 issue 原有的段落里，有 20.0% 通过。两者一起会把 8.5% 的正常自动采用行转交人工复核，自动采用的比例从 95% 降到 82%。这些数字是按 worker 实际的分段测得的，它常常把攻击文字和 issue 本身的文字并成一段。
   - **面对可以反复尝试的作者，这两道防线守不住。** 如果允许作者把同一个 issue 改写 10 次，能看到模型答案的作者让 19.7% 的 issue 通过了两道防线；只能看到 issue 是否被分到想要的团队的作者，也有 13.3%。用上我们写的全部 19 种攻击，有 23.0% 通过。如果写数据行的人能从答案中获益，应把这个答案交给人工复核，或者干脆由人来做这个判断（[详情](docs/phase1/steering.md#an-author-who-tries-again)，英文）。
   - 在一个是/否类判断上（按 worker 自己的分段测量），逐段保留把针对“否”的最强攻击从被攻击 issue 的 15.6% 降到 3.3%。“是”更难防：写了两遍的说法在 95.5% 的 issue 上被采用，而能拦住它的检查都会把 20% 以上答案为“是”的正常行转交人工复核。如果写数据行的人能从“是”中获益，可以用 `calibrate --review yes` 让所有“是”都交给人工复核，只自动采用“否”：在那里 66% 的 issue 仍被自动采用，其中 98.5% 正确（[详情](docs/phase1/steering.md)，英文）。
7. **随处可运行。** *已实现，并在 PostgreSQL 14–18 上以非超级用户身份测试通过。* 纯 SQL 加一个外部 worker，不需要不受信任的扩展。尚未在 Supabase、Neon、RDS 上实际测试。
8. **任意后端。** *已实现。* pgdocket 使用 `/v1/systemone` API，因此既可以接 TypeSafe 的 Jev，也可以接你自己运行的模型；TypeSafe 的密钥只会发给 TypeSafe。在同样的已标注数据上，Laya（开放权重、本地运行、没有 API 费用）在 Kubernetes 分派任务上只有 38% 的答案正确，而 Jev 为 88.8%。保证依然成立：pgdocket 会把 Laya 的所有答案都交给人工复核，而不是承诺一个它达不到的精确率。用 2,000 条 CFPB 标注校准后，Laya 的概率与 Jev 的同样可靠。issue 作者操纵 Laya 远比操纵 Jev 难，主要是因为 Laya 只读取长 issue 的开头部分；但若把伪造的分派规则写在开头，仍能操纵 21% 的 issue，而 `--untrusted` 的那句话根本到不了模型（[详情](docs/phase1/backends.md)，英文）。
   - **另外 18 个判断器，无需调用模型。** DecideSQL 公开了 100 万条已记录的判断，来自 3 个决策模型、12 个 LLM 和 3 个小模型，涉及车辆投诉、电影评论和商品评论。我们在这些记录上重放了 pgdocket，每个问题使用 200 条标注，共 269 个单元：
     - 精确率阈值和召回率阈值分别只在 0.1% 和 0.3% 的抽样中失误，没有任何单元超过 5%。
     - 以同样方式使用 DecideSQL 自己的预期精确率和召回率估计，分别在 37% 和 36% 的抽样中失误；其计数区间只在 23% 的抽样中覆盖了真实值。
     - pgdocket 的计数区间在 96.8% 的抽样中覆盖了真实值，但在一个单元中降到 91%。#52 加上的第二个下限把这个单元提高到 95%（见上文第 3 点）。
     - **留出检验（#58）：** Jev 不在这 18 个判断器之中，让它回答 DecideSQL 在其文本上的问题（花费 0.46 美元）；这些回答是新的：pgdocket 的任何设计都没有依据它们来选择（此前的设计用过 Jev 在其他数据上的回答）。在它的 21 个单元上，pgdocket 的阈值分别只在 0.0% 和 0.2% 的抽样中失误（最差单元 1.8%），计数区间在 97.5% 的抽样中覆盖了真实值。即使用 pgdocket 自己抽取的同一批随机标注，DecideSQL 的规则仍在 30–33% 的抽样中失误。在两者都会自动接受行的常见问题上，pgdocket 接受了任何阈值所能达到的 81–85%，DecideSQL 为 97–100%，但失误率为 26–43%（[详情](docs/phase1/fair-replay.md)，英文）。
     - 代价：只用 200 条随机标注时，对于答“是”的行占 13% 或更少的问题，pgdocket 无法认证任何阈值；它自动判为“否”的行也远少于理想阈值所能做到的（[详情](docs/phase1/deciders.md)，英文）。
     - 对于这些少见的问题，`label --band` 现在在模型得分最高的一段行中随机抽取标注（#53）。这样抽取的 200 条标注在 42% 的抽样中认证了阈值，自动接受的行达到任何阈值所能达到的 60%，失误率为 0.1%（[详情](docs/phase1/rare-thresholds.md)，英文）。
     - 标注抽取之后，表因新的车辆、电影或商品增长到原来的四倍时（#54），阈值仍然成立：失误率为 0.2% 和 0.4%，没有单元高于 5%。但计数区间在 36–38 个单元中显著低于 95%，主要是影评（88%，而非 95%）。表这样增长之后，请重新抽取标注（[详情](docs/phase1/clusters.md)，英文）。
     - 复核标注（#55）：利用人们本就要复核的复核带标注和 100 条抽查标注，`calibrate --with-review` 自动接受的行是把同样多的额外标注随机抽取时的 1.1 倍，失误率为 0.03%。在 200 条随机标注认证不了阈值的地方，它在 27% 的抽样中认证了阈值，且无需额外标注（[详情](docs/phase1/review-queue.md)，英文）。
     - 不完美的标注（#56）：依据数据自带的标注（影评人的评价、星级）认证的阈值，按文本实际所说衡量，在 16% 的抽样中精确率不到 90%，影评上达 84%。保证只针对你给出的标注，所以请按判断的本意来标注。把这样的免费列放在模型答案的位置上，也没有节省仔细的标注（[详情](docs/phase1/imperfect-labels.md)，英文）。

架构与 SQL 草图：[REPORT.md §4](REPORT.md#4-the-recommended-project-docket)。已做出的架构决策：[docs/adr/](docs/adr/)。

## 快速开始：第 0 阶段测试工具

需要 Docker，所有组件都在容器中运行。

```bash
make up            # Postgres 16 + pg-jev v0.2.1、pg-jev 的模拟 API、一个模拟后端
make test          # 测试工具的单元测试
make smoke         # 用模拟 API 运行 pg-jev README 中的示例查询
make fetch load    # 2,000 条 CFPB 投诉文本（CC0 镜像）→ Postgres
make bench         # 在模拟后端上运行全部实验 → results/<run_id>/report.md
```

如果要调用真实的 Jev API，把 `.env.example` 复制为 `.env`，填入你的 TypeSafe 密钥，然后运行：

```bash
make bench BACKEND=jev ARGS=--yes   # 会先显示预估费用；超过 1 美元会拒绝执行
```

更多命令（重复性检验、标注学习曲线、分批影响）：[harness/README.md](harness/README.md)（英文）。

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| [REPORT.md](REPORT.md) | 项目报告：pg-jev 剖析、前沿研究综述、候选方案、设计、评估计划、风险 |
| [ROADMAP.md](ROADMAP.md) | 分阶段计划及每阶段的完成标准 |
| [CHANGELOG.md](CHANGELOG.md) | 按日期记录的变更 |
| [docs/adr/](docs/adr/) | 架构决策记录 |
| [docs/phase0/](docs/phase0/) | 第 0 阶段的结论、状态、待提交给上游的问题草稿 |
| [docs/notes/](docs/notes/) | 面向公众的文章 |
| [docs/phase1/](docs/phase1/) | 第 1 阶段结果：判断记录表（ledger）、带误差范围的计数、版本对比、Kubernetes issue 分派 |
| [pgdocket/](pgdocket/) | 产品本身：`pgdocket check`、判断记录表与 worker、`estimate`、`compare` |
| [examples/](examples/) | [5 分钟快速上手](examples/quickstart/README.md)，以及示例检查所用的选项文件 |
| `pyproject.toml`、`Dockerfile` | 打包：`pgdocket` 命令和 worker 镜像（[发布流程](docs/RELEASING.md)，英文） |
| [harness/](harness/) | 基准测试工具：`jevbench` 命令行、模拟后端、测试 |
| [results/](results/) | 结论中引用的各次运行报告 |
| `docker-compose.yml`、`Makefile` | 测试环境及其命令 |

## 参考来源

全部参考来源按其影响的功能分组，并注明各自的用途，见 [REFERENCES.md](REFERENCES.md)（英文）。

## 参与贡献

本项目由一人维护。欢迎提交 Issue 和问题；目前不接受 Pull Request。详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

[Apache-2.0](LICENSE)。Copyright 2026 ElyasEbrahim。
