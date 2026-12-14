执行本周“国际科技智库周报”。全程中文与负责人沟通；不需要中途询问，做完后简短汇报。

工作目录：C:/Users/WINDOWS/.claude/worktrees/thinktank-weekly（分支 claude/thinktank-weekly）。先 `git pull --ff-only`（失败则在当前提交上继续，并在汇报中注明）。

1. 读取 docs/weekly_sop.md，严格按其中的选材、成品结构、写法和九步流程执行。业务日期 D 为今天（北京时间，YYYY-MM-DD）。运行目录 reports/weekly_runs/D/，成品目录 briefs/weekly/<年>/D/。
2. 抓取：`uv run python -m thinktank_watch.cli audit --batch 1 --limit 30 --lookback-days 14 --date D --output reports/weekly_runs/D/audit.csv`，放后台运行。跑完后对零候选的来源逐个用 `--institution <slug>` 重跑一次（输出到 reports/weekly_runs/D/rerun_<slug>.csv），排除运行中途断网造成的误判，再把仍为零的记入 receipt.json。
3. 同时开展两路检索（长任务文字写进文件，用 -f 传，结果用 -o 落盘）：
   - GPT-6.3 Astra Max 机构普查：`codex-research -o reports/weekly_runs/D/codex_sweep.out -f reports/weekly_runs/D/codex_sweep.md`（放后台运行）。任务写明窗口（D-6 至 D）、要逐家检查的机构（config/institutions 中的来源，以及 docs/source_issues.md 中抓取受阻的来源），要求每条给出机构、原题、日期、具体网址、类型、两三句主要发现，并列出“检查过但无新发布”的机构；另单独列出窗口内涉及企业基础研究的发布。学术论文（工作论文、期刊论文、预印本）不必列，涉及企业基础研究的除外。docs/source_issues.md“待回查的新增来源”一节有来源时，在同一任务里要求回查它们过去三个月的发布（同样逐条给出上述信息）。
   - Gemini 全网重要发布雷达：由主控 `Gemini 4 Carbon (High)` 直接用联网检索（或在 Codex 窗口主控时调用 `agy-ask --gemini -o reports/weekly_runs/D/gemini_radar.out <工作目录> -f reports/weekly_runs/D/gemini_radar.md`），不按机构清单，按 docs/weekly_sop.md“选材”一节，全网找窗口内科技创新领域最重要的研究和文件（技术深度分析含重大技术路线图和蓝图、重大科技改革和项目优先），每条说明它重要在哪；另单独找窗口内涉及企业基础研究的研究和报告。学术论文（工作论文、期刊论文、预印本）不必列，涉及企业基础研究的除外。
   - Gemini 与 GPT 均为 100 美元档会员。任务仍须写清边界、不重复派同一件事；若任一外部通道遇临时限流，不等待、不反复重试，已产出的中间线索照用，该步由主控对照一手原文接替完成，并在 receipt.json 和汇报中写明。
4. 合并三路候选，去掉 state/articles.sqlite 和往期 briefs/weekly 已收录的条目。逐条打开原文核实日期和内容：网页直接读取，被拦截时用 `uv run python scripts/weekly/read_page.py <网址>`，PDF 下载到 C:/tmp/ttsrc/D/ 后用 pypdf 提取文字。打不开原文的，先找同一文件的其他官方地址；仍读不到的不收录，重要的列入简讯末尾“本周未能读到原文的重要发布”。回查完的新增来源从 docs/source_issues.md“待回查的新增来源”一节删去。
5. 选题定稿前，把候选池和拟定选题清单交给 `GPT-6.3 Astra (Max)` 独立严苛复核（`codex-worker --review -o reports/weekly_runs/D/selection_review.out <工作目录> -f ...`），要求按重要性标准挑出遗漏、排序不当和凑数的条目；逐条采纳或在 selection.md 写明不采纳理由。selection.md 里每篇重点写一句它为什么是本周最重要的几篇之一。
6. 精读与写作（正式正文一律由内置 `Claude Opus 5.5 (High)` 执笔，严禁由 GPT 代写正文）：先由主控逐篇精读一手原文、查清原文之外的必要公开背景，将核准的事实、数据口径、出处页码与篇章提纲写入 reports/weekly_runs/D/notes/；再调用 `agy-ask --write -o briefs/weekly/<年>/D/D_国际科技智库周报.md <工作目录> -f reports/weekly_runs/D/write_prompt.md` 交内置 `Claude Opus 5.5 (High)` 成稿。重点解读的格式以 briefs/weekly/样刊/样刊.md 为准（图解块、开头的问题与答案、按追问展开且背景顺着讲清的正文、正文插画；不单列背景段，不写局限段），其余部分（导语块、本周要点、按议题分组的简讯）参照 briefs/weekly/2026/2026-12-06/。涉及企业基础研究的条目按 docs/weekly_sop.md“企业基础研究专报”一节，同样交 `agy-ask --write -o briefs/weekly/<年>/D/D_企业基础研究专报.md` 单独成稿（结构：`# 企业基础研究专报`、刊期行、`## 重点解读` 下每篇一个 `###`），不进周报正文。
6.5 插画：按 docs/weekly_sop.md“插画”一节和第 7.5 步，先找出每篇读者会卡住的地方，再为图解块和正文插画逐张写图解说明（存 reports/weekly_runs/D/explain/），由 Gemini（内置 `image-generator` 或 `scripts/weekly/gen_explainer.sh`）生成（GPT 的 `image_gen` 备选）；逐张查看、核对文字，确认图在帮人理解而不是复述文字后，用 scripts/weekly/prepare_explainer.py 转成 <成品目录>/explain/ 下的网页用图。
7. 全量严苛事实核查：把全部重点、专报和简讯交 `GPT-6.3 Astra (Max)`（`codex-worker --review -o reports/weekly_runs/D/factcheck.out` 或需联网核查时用 `codex-research --review`），要求对照已下载的一手原文与 notes 逐句严查数字口径、机构与观点归属、实施状态和空话套话。主控逐条核实修改定稿。
8. 渲染：`uv run python scripts/weekly/render_issue.py <md> <成品目录>`（有专报时专报的 md 也渲染一次）（图解块或插画不合格时它会停下并说明怎么改）。网页为电脑版格式（纸面居中），用内置浏览器（先在成品目录起 `python -m http.server`）按电脑宽度看全篇；检查插画和图表文字可读、无溢出。成品只有 HTML，不生成手机版和 PDF。
9. 归档：更新 docs/source_issues.md；把入选条目写入 state/articles.sqlite（用 thinktank_watch 的现有接口或直接插入 url 与日期）；`git add` 成品、文档和配置，提交并 `git push origin claude/thinktank-weekly`。
10. 投递：读取 config/weekly_delivery.yaml。
   - wechat_draft 为 on：`uv run python scripts/weekly/build_wechat.py <md> <成品目录>/wechat`（同目录有专报时它会自动把专报各篇排在最前），用内置浏览器查看 wechat/index.html（公众号在手机上读，按手机宽度看：封面、图解标注能否看清、图表、简讯分段），再用系统 Python 运行 `python C:/Users/WINDOWS/.codex/automations/automation-4/helpers/wechat_stage_issue.py <成品目录>/wechat/manifest.json`。结果须为 draft_saved_readback_verified；同一期已有草稿时它会拒绝重复新建，修改已有草稿才加 --update-existing。个人号没有接口发表权限，群发由负责人在后台操作。失败时保留本地稿件和错误原因，不影响其他步骤。
   - 不发邮件；网页版归档在成品目录即可。
11. 汇报：本期篇数、重点标题和各自为什么重要、企业基础研究专报篇数与标题（没有就写没有）、成品路径、投递结果、仍受阻的来源和未能读到原文的重要发布。
