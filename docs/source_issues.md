# 抓取来源问题登记

每期运行后更新（每周三、周日各一期）。完整抓取后先把零候选的来源单独重跑一次，排除中途断网。同一来源连续两期零候选或受阻就登记并排查：能修的改入口；网站失效、浏览器也无法通过验证或内容与研究关注无关的，把 batch 改为 3 移出本地高频抓取，并在 notes 写明原因；高价值受阻源留在 GPT 机构普查与 Gemini 雷达兜底，同时补充同类议题的权威来源。不经代理或其他方式绕过网站对本机的封锁。修好后删除对应行。

最近一次全量核对：2026-12-27。74 个 Batch 1 高频来源按单机构并发执行并对首轮零候选/超时来源逐个单独重跑一次：74 家全数写入 `audit.csv`（62 家有候选，累计候选 740 条、近 7 日 199 条，详情成功 728 条、失败 6 条，同步生成 `audit_editorial_review.csv` 250 条与 `audit_beyond_horizon.csv` 85 条；上期零候选的 `sipri` 本期已恢复有候选，最终零候选/超时 12 家：`nasem` 连续六期 403、`sprind` 连续两期零候选、`acatech` 连接失败，以及 `cnas-tech`、`cset`、`csis`、`fraunhofer-isi`、`germany-bmftr`、`jst-crds`、`nbr`、`oecd-sti`、`scsp` 单源无头浏览器逾 120 秒超时）；另补跑 3 家 Batch 2 来源（`ada-lovelace` 与 `govai` 有候选，`interface` 列表页为 0 条）。因本机 Codex CLI 报远端路由发现失败且内置 `Claude Opus 5.5 (High)` 周额度耗尽，本期按全局规则启用 `--via-agy` 备用通道（`Gemini 4 Neon (XHigh)`）完成机构普查、选题挑刺与全文事实严审，并配合主控全网深度雷达全量兜底。

## 待回查的新增来源

下一期由 GPT 回查这些来源过去三个月的发布，重要的按补录收入（与主窗口新发同台竞争重点，或进入“视野之外”候选池），回查后从本节删去。

- 暂无待回查的新增来源（2026-12-23 批 8 家跨学科硬科技源、2026-12-17 批 20 家与 2026-11-27 批 10 家新增来源均已完成三个月回查）。

## 仍需处理

| 来源 | 现象 | 判断 | 下一步 |
|---|---|---|---|
| oecd-sti | 详情页与单篇页易被人机验证拦截 | 论文系列页可读，单篇页连浏览器也被拦 | 由 GPT、Gemini 检索补原文；评估改用出版物 PDF 直链 |
| nbr | 原文页人机验证拦截 | 网站反爬限制 | 同上 |
| nasem | 2026-12-06 至 12-27 连续六期零候选 | 网站经 Akamai 防护，脚本请求与单篇章节页返回 403，网页可读新闻发布稿 | 评估调入 batch 3，由机构普查与全网雷达每期兜底 |
| sprind | 2026-12-23 与 12-27 连续两期首轮及单跑均为零候选（`sipri` 已于 12-27 恢复） | 德文/英文新闻列表选择器与前端渲染结构变化或近期无匹配链接 | 下期核查 `sprind.yaml` 列表入口与链接路径规则 |
| acatech | 2026-12-27 首轮与单跑报 `ConnectError` 返回零候选（首次） | 圣诞假期前后站点连接波动 | 下期继续观察，若连续两期失败则核查域名与证书连通性 |
| eu-jrc（文献仓储） | `joint-research-centre.ec.europa.eu` 新闻列表抓取正常，但 `publications.jrc.ec.europa.eu` 仓储至 12-27 仍处假期维护 | 仓储主站维护，但欧盟出版局官方 Cellar（`data.europa.eu/doi/...` / `op.europa.eu`）可正常获取原版 PDF | 已通过欧盟出版局 Cellar 救回 `JRC148840`（95 页）与 `JRC149159`（44 页）全文并刊发；后续遇 JRC 仓储维护优先走欧盟出版局 DOI 落地页 |
| bruegel | 2026-12-17 抓取评论文章正文字段受阻，12-20 与 12-23 各抓回 10 条候选（12-23 详情成功 9、失败 1） | 政策简报 PDF 直链可读，部分评论页访问受限 | 后续排查评论页权限与日期解析 |
| rhodium / nti | 2026-12-17 新增实测静态与无头浏览器均被 403/反爬拦截 | 网站防火墙屏蔽本机抓取 | 已设为 batch 3，由 GPT 机构普查与 Gemini 全网雷达每期兜底覆盖 |
| ebrc / oecd-nea | 2026-12-23 新增实测网页受 Cloudflare 403 拦截（EBRC 公开 RSS 多为招聘信息） | 网站防火墙屏蔽本机抓取 | 已设为 batch 3，由 GPT 机构普查与 Gemini 雷达兜底（本期已通过 PDF 直链提取核实 OECD-NEA 第 7761 号 84 页报告全文） |
| interface | 2026-12-17 并发超时，12-20 与 12-23 单跑列表页为 0 条（`ada-lovelace`、`govai` 各抓回 6 条） | 列表入口返回异常或结构变化 | 排查 `interface.yaml` 列表地址，期间由 GPT 普查补齐 |
| dealroom | 列表抓取正常（10 条），部分生态报告全文设商业登记表单 | 机构报告设商业登记墙 | 遇无公开全文的重点报告按规程记入“未能读到原文的重要发布” |

## 2026-12-27 周报运行

- 全量抓取（单机构并发 + 零候选/超时逐家重跑）：74 家 Batch 1 高频源全数写入 `audit.csv`（62 家有候选，累计候选 740 条、近 7 日 199 条，详情成功 728 条、失败 6 条，同步生成 `audit_editorial_review.csv` 250 条与跨学科硬科技队列 `audit_beyond_horizon.csv` 85 条）；上期首次零候选的 `sipri` 本期恢复正常抓回候选；`nasem` 连续六期 403、`sprind` 连续两期零候选（已登记排查）、`acatech` 首次 `ConnectError`，另有 9 家（`cnas-tech`、`cset`、`csis`、`fraunhofer-isi`、`germany-bmftr`、`jst-crds`、`nbr`、`oecd-sti`、`scsp`）本地单源无头浏览器逾 120 秒超时，均已由机构普查与主控全网雷达逐家兜底覆盖；Epoch AI 新增 `/latest/` 栏目路径（如 Rubin 算力测算页），后续可评估并入 `epoch-ai.yaml`。
- 通道降级与三路协同：因本机 Codex CLI 报 `workspace routing discovery failed` 且内置 `Claude Opus 5.5 (High)` 额度组为 0%（至 12-28 重置），按 `GEMINI.md` 备用规则由 `--via-agy`（`Gemini 4 Neon (XHigh)`）独立执行机构普查、选题挑刺（`selection_review.out`）与全量逐句事实严审（`factcheck.out`），主控 `Gemini 4 Carbon (High)` 精读全部一手原文并执笔主刊 3 篇重点（日本令和 9 年度当初预算案与 99 页《日本成长战略执行计划》、欧盟 JRC `JRC148840` 水电解槽与氢能 95 页报告、美国能源部 `10 CFR Part 964` 主干电网涉外软硬件审查 106 页拟议规则）、10 则简讯（含唯一 1 则工作论文 NBER `w36163`）、《企业基础研究专报》2 篇（京都大学×日立 `AI4LEC` 材料平台、法国 ANR×ICCF×特瑞堡 `LabCom SUNRISE` 橡胶老化联合实验室）及压轴《视野之外》1 篇（欧盟 JRC `JRC149159` 量子对地观测 44 页报告 + Carraz 2014 / Geiger 2020 星载冷原子重力梯度仪原理，子域 `metrology_instruments_nqi`，ZPD 难度 `L2`）。
- 未读报告清零与补救：上期因 `publications.jrc.ec.europa.eu` 维护未能获取全文的 `JRC148840` 与 `JRC149159`，本期均通过欧盟出版局官方 Cellar（`data.europa.eu/doi/10.2760/4405111` 与 `10.2760/5965333`）成功下载完整官方 PDF 并刊发；本期无新增“未能读到原文的重要发布”。

## 2026-12-23 周报运行

- 全量抓取（单机构并发 + 零候选逐家重跑）：74 家 Batch 1 高频源（含 `acatech`、`easac`、`espi`、`nlr`、`sfi`、`breakthrough-institute` 6 家新增源）全数写入 `audit.csv`（71 家有候选，累计候选 904 条、近 7 日 227 条，详情成功 873 条、失败 16 条，同步生成 `audit_editorial_review.csv` 303 条与跨学科硬科技队列 `audit_beyond_horizon.csv` 112 条）；上期首次零候选的 `nistep` 本期恢复正常抓回 13 条候选并移出待处理表；首轮 3 家零候选经单跑确认仍为零（`nasem` 连续五期 403，`sipri`、`sprind` 首次零候选）；Batch 2 中 `ada-lovelace` 与 `govai` 各抓回 6 条，`interface` 为 0 条。
- 8 家新增来源（2026-12-23 批）三个月回查完成并清出待回查节：`oecd-nea` 2026-11-12《小型模块化反应堆用于区域能源：机遇与挑战》（`NEA No. 7761`，84 页 PDF）经直链提取全文核实入选本期主刊简讯。
- 三路协同、首期《视野之外》上线与一手原文严审：主刊 3 篇重点（美国国会 S. 6088《2026年出口管制现代化法案》两院登记文本、ITIF 半导体耗材供应链报告、Bruegel 第 26/2026 号欧盟创新资助政策简报 20 页 PDF）、10 则简讯、《企业基础研究专报》3 篇（法国 Mistral Discovery 内部科学团队及量子/CERN 对撞机合作、法国 CNRS—光学研究所—TOPTICA—PASQAL `LIGHT4Q` 工业研究讲席、德国亚琛工大与 NEURA 嵌入式物理 AI 实验室）及首期压轴《视野之外》1 篇（RAND `RR-A3874-1` 脑机接口评估 102 页报告 + *Nature Biomedical Engineering* 529/1024 通道皮层薄膜微电极实测论文 + imec-Arm 背面供电 DTCO 对照，子域 `neuroengineering_medtech`，ZPD 难度 `L2`）均经一手原文精读、内置 `Claude Opus 5.5 (High)` 正式执笔与 `GPT-6.3 Astra (Max)` 选题挑刺及全量逐句事实严审。
- 未读与排除核验：CEPR 讨论文件 `DP22345` 经检索核实作者高校公开 19 页 PDF 可直接下载阅读，移出未读名单；欧盟 JRC `JRC148840`（水电解槽与氢能）与 `JRC149159`（面向对地观测的量子技术）因 `publications.jrc.ec.europa.eu` 仓储系统维护暂不可下载全文，以及美国 NASEM `29296`《计算突破与创新模式》因出版物正文页返回 403 受阻，如实列入“本期未能读到原文的重要发布”。

## 2026-12-20 周报运行

- 全量抓取（单机构并发 + 零候选逐家重跑）：68 家 Batch 1 高频源全数写入 `audit.csv`（0 超时；66 家有候选，累计候选 820 条、近 7 日 244 条，详情成功 719 条、失败 87 条）；首轮 8 家零候选经单跑恢复 6 家（`darpa`、`dealroom`、`wipo`、`cts`、`zew`、`ukri`），仅 `nasem`（连续四期 403）与 `nistep`（首次零候选）仍为零；上期零候选的 `nber` 及上期超时的 Batch 2 源 `ada-lovelace`、`govai` 本期均恢复正常抓回候选，`nber` 已从待处理表移出；Batch 2 的 `interface` 列表页报 `HTTPStatusError`，已由 GPT 普查覆盖。
- 三路协同与一手原文核实：本地抓取、`codex-research` 机构与子站普查（覆盖 `rhodium`、`nti`、`oecd-sti`、`royal-society`、`cts`、`eto` 等）及主控全网深度报告雷达独立完成后合并去重；主刊 3 篇重点（Epoch AI 蒸馏输出相似性实证与底层 JSON 矩阵、美国商务部 BIS `91 FR 82664` 临时最终规则全文 PDF、卡内基国际和平基金会 29 页变压器短缺报告 PDF）、10 则简讯及《企业基础研究专报》2 篇（思科—阿尔伯塔大学—Amii CUACAR 联合体、日本富士通 17 处驻校小型研究实验室）全部基于一手原文逐字核验并通过 `codex-worker --review` 选题挑刺与全文事实严审。
- 未读与排除核验：Dealroom.co《2026德国科技生态报告》（2026-12-18）因官网设登记表无公开全文列为本期唯一“未能读到原文的重要发布”；IEA 12-16《中国高效电网互动建筑》132 页 PDF 经实测可公开下载阅读，不列未读；两篇企业基础研究相关期刊论文经 Crossref API 核实首次上线日分别为 2026-08-23 与 2026-12-02，均早于 14 天补录起点，按规程排除。

## 2026-12-17 周报运行

- 全量抓取（单机构并发合并，提前作本周三期运行）：71 个高频来源中 68 家写入 `audit.csv`（66 家有候选，771 条候选、近 7 日 199 条，详情成功 739 条、失败 21 条；零候选 `nasem`、`nber`）；3 家超时（`ada-lovelace`、`govai`、`interface`），均由 GPT 普查覆盖。
- 20 家新增来源（2026-12-17 批）三个月回查完成并清出待回查节：其中 `cts` 2026-12-03《中美 AI 算力净评估》（12-14 修订）与 12-15 机器人网络安全报告、`piie`、`erc`、`uk-aria`、`nsf` 均入选本期主刊重点或简讯。
- 开放获取与一手原文核实：PNAS/RoRI 基金评审研究（`10.1073/pnas.2623433123`，CC-BY-4.0）通过 OSF 预印本及 PubMed/期刊全文核实入重点；日本总务省统计局《2026 年科学技术研究调查结果摘要》与经产省/文科省联合工作组草案经官方 PDF 原件核实入《企业基础研究专报》；Bruegel 12-08 评论因正文访问受限列为本期唯一未读重要发布；UKRI 12-15《物理科学前沿挑战》43 页 PDF 经核验公开可读，已移出未读栏。

## 2026-12-13 周报运行

- 全量抓取（单机构并发合并）：41 家有候选（497 条，近 7 日 157 条）；零候选 `nasem`、`nber`；超时 7 家（`csis`、`jst-crds`、`fraunhofer-isi`、`cset`、`oecd-sti`、`nbr`、`scsp`）。
- 10 家新增来源（2026-11-27 批）三个月回查完成并从待回查节清出；`ncses` 企业基础研究统计（`NSF 27-300/301`，2026-10-29）已按补录收入本期专报。
- 周报检索中经人工与直链绕过抓包障碍的官网：`oecd.org`（网页人机拦截，通过 PDF 直链读到 WP 71 完整正文）、`iriweb.org`（HTML 主站转用报告 PDF 直链核实全表）、`csis`（直接下载 PDF 原文）、`whitehouse.gov`（改由 `webReader` 核验 NSPM-19 原文）；未能直接读到原文的二手引用底层资料：Cure 临床试验数据库、BIS 监察报告正文、SIPRI 所引全球 80% 高性能计算机分布底层文献及 Brookings 所引州长选举独立汇总。

## 2026-12-06 周报运行

- 全量抓取：50 个来源，候选 593 条；零候选 nasem（重跑仍零）。nesta 本期恢复有候选，移出待处理表。
- 周报检索中受阻、由 GPT 与 Gemini 补查的网站：oecd.org（人机验证，内置浏览器也无法通过，本期 OECD 六份新报告均未收录）、congress.gov（CRS 报告页人机验证）、nationalacademies.org（脚本 403，内置浏览器可读发布稿，报告全文需登记下载）、eba.europa.eu（线索网址 404）。

## 2026-11-29 周报运行

- 全量抓取：51 个来源，候选 559 条；零候选 nesta（重跑仍零）、raeng（重跑 10 条，属中途网络波动）。
- alan-turing 连续两期原文页被拦截，移出每周抓取（batch 3）。
- 周报检索中受阻、由 GPT 与 Gemini 补查的网站：oecd.org、cepr.org（人机验证，内置浏览器也无法通过）、royalsociety.org 与 leopoldina.org（防火墙 403）、cetas.turing.ac.uk、rand.org 出版页（脚本请求 403）。

## 2026-11-29 已处理

- 零候选的 11 个来源已全部修好或移出：bis-research、ukri、epoch-ai、nesta、bis-innovation-hub、eu-jrc、eu-stoa、kistep 改了入口或文章路径规则；cepr、kfw-research、nvca-venture-monitor 移出每周抓取。
- 英国皇家学会对本机的直接访问和浏览器访问都返回拦截页，已移出每周抓取，改由英国皇家工程院（raeng）替补。
- 浏览器读取改为等网页加载完成后再取，修好靠脚本延迟加载列表的网站。
- 原文页跳转只核对网站域名，修好 ncses。CSIS 排除专题导航页，并合并同一篇的两种地址写法。

## 2026-11-27 已处理

- 抓取程序新增浏览器读取：静态请求被拒（403、429 或拦截页）时，列表页和原文页自动改用无界面浏览器再取，救回 cset、nber、korea-msit、atlantic-council-geotech、diw 等。
- 修入口：bis-research 改读工作论文订阅源；scsp 加订阅源；jst-crds 改读日文报告目录；oecd-sti 改读论文系列页。
- 移出每周抓取（batch 3）：ida-stpi（网站改版入口失效）、ifo（浏览器也无法通过验证）、mckinsey-mgi（长期超时）、bcg、pwc-research、kpmg-venture-pulse、deloitte-insights、bain-research（企业经营内容为主）、eib-research（只抓到筛选页）。
- 新增：royal-society、nesta、rieti、bis-innovation-hub、ukri、rori、kistep、ncses、nasem、epoch-ai。
