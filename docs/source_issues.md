# 抓取来源问题登记

每期运行后更新（每周三、周日各一期）。完整抓取后先把零候选的来源单独重跑一次，排除中途断网。同一来源连续两期零候选或受阻就登记并排查：能修的改入口；网站失效、浏览器也无法通过验证或内容与研究关注无关的，把 batch 改为 3 移出本地高频抓取，并在 notes 写明原因；高价值受阻源留在 GPT 机构普查与 Gemini 雷达兜底，同时补充同类议题的权威来源。不经代理或其他方式绕过网站对本机的封锁。修好后删除对应行。

最近一次全量核对：2026-12-13。50 个每周来源按单机构并发执行并通过人工补查兜底：43 家写入 `audit.csv`（41 家有候选，累计候选 497 条、近 7 天 157 条，详情成功 488 条、失败 3 条；零候选 2 个：`nasem`、`nber`）；另 7 家（`csis`、`jst-crds`、`fraunhofer-isi`、`cset`、`oecd-sti`、`nbr`、`scsp`）并发超时，均已通过 `codex-research` 普查与一手原文直接访问完成核查。

## 待回查的新增来源

下一期由 GPT 回查这些来源过去三个月的发布，重要的按补录收入（与主窗口新发同台竞争重点），回查后从本节删去。

- **2026-12-17 扩充批（20 家）**：
  - 核心技术战略与算力/芯片/前沿评估：`cts`（科技与治国方略中心，`techstatecraft.org`，重点回查 2026-12-03 中美 AI 算力净评估、11 月修订 DUVi 光刻报告、12-15 机器人网络安全）、`iaps`（人工智能政策与战略研究所，`iaps.ai`）、`eto`（乔治城新兴技术观察站，`eto.tech`）、`metr`（`metr.org`）、`uk-aisi`（英国人工智能安全研究所，`aisi.gov.uk`）、`mit-futuretech`（`futuretech.mit.edu`）。
  - 国际战略、出口管制、能源与知识产权：`sipri`（`sipri.org`）、`piie`（`piie.com`）、`iea`（国际能源署，`iea.org`）、`wipo`（世界知识产权组织，`wipo.int`）、`rhodium`（荣鼎咨询，`rhg.com`，batch 3 检索兜底）、`nti`（核威胁倡议组织，`nti.org`，batch 3 检索兜底）。
  - 科研资助体制、元科学与颠覆性创新机构：`good-science-project`（优良科学计划，`goodscienceproject.org`）、`rathenau`（荷兰拉特瑙研究所，`rathenau.nl`）、`erc`（欧洲研究理事会，`erc.europa.eu`）、`nsf`（美国国家科学基金会，`nsf.gov`）、`nist`（美国国家标准与技术研究院，`nist.gov`）、`darpa`（`darpa.mil`）、`uk-aria`（英国高级研究与发明局，`aria.org.uk`）、`sprind`（德国联邦颠覆性创新局，`sprind.org`）。

（此前 2026-11-27 批 10 家新增来源已于 2026-12-13 完成三个月回查。）

## 仍需处理

| 来源 | 现象 | 判断 | 下一步 |
|---|---|---|---|
| oecd-sti | 16 条候选，原文页全部被人机验证拦截 | 论文系列页可读，单篇页连浏览器也被拦 | 由 GPT、Gemini 检索补原文；评估改用出版物 PDF 直链 |
| nbr | 8 条候选，原文页全部失败 | 原文页人机验证 | 同上 |
| nasem | 2026-12-06 与 2026-12-13 连续两期零候选；官网经 Akamai 防护 | 网站经 Akamai 防护，脚本请求返回 403，网页抓取与阅读器可获取新闻发布稿 | 连续两期受阻，下期评估改用新闻发布订阅源或调入 batch 3，并由 GPT、Gemini 兜底 |
| rhodium / nti | 2026-12-17 新增实测静态与无头浏览器均被 403/反爬拦截 | 网站防火墙屏蔽本机抓取 | 已设为 batch 3，由 GPT 机构普查与 Gemini 全网雷达每期兜底覆盖 |
| csis / cset / oecd-sti / nbr / fraunhofer-isi / jst-crds / scsp | 2026-12-13 单机构脚本抓取与重跑超过 180 秒超时（nber 另在 csv 内记为零候选） | 多受 Cloudflare/反爬等待或页面加载耗时拖慢导致无头浏览器挂起 | 已在本期由 GPT 普查与直接原文/PDF 解析补齐；后续排查单机构浏览器超时机制 |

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
