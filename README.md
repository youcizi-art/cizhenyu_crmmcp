# Cizhenyu CRM MCP

运营插件：通过本机已登录的 CRM 坐席会话调用 CRM API（权限跟随账号）。

工具实现与传输协议均在本仓库；Deploy 只负责 CRM 登录、会话落盘、工具箱安装与 Agent 注入。

## 鉴权

Deploy Ops 打开 CRM `/admin` 登录后，Bearer token 写入 `auth/crm/`。
本工具读 `CIZHENYU_CRM_SESSION_DIR` / 本机 app data，以活跃会话发 `Authorization: Bearer …`。

## 传输

stdio **按行 JSON**（newline-delimited JSON-RPC）。

## 工具一览

| 工具 | 作用 |
|------|------|
| `crm_whoami` | 登录探测（`/api/auth/me`） |
| `crm_stats` | CRM 统计 |
| `crm_customers_list` | 客户列表 |
| `crm_customer_get` | 按 id 取客户（列表过滤） |
| `crm_customer_create` | 创建客户（需 `confirm=true`） |
| `crm_customer_update` | 更新客户（需 `confirm=true`） |
| `crm_customer_delete` | 删除客户（需管理员 + `confirm=true`） |
| `crm_followups_list` | 跟进列表 |
| `crm_followup_create` | 写跟进（需 `confirm=true`） |
| `crm_customer_new_cycle` | 开启新跟进周期（需 `confirm=true`） |
| `crm_kb_categories_list` | 知识库分类（需 `site_id`） |
| `crm_kb_documents_list` / `get` | 知识文档列表/详情 |
| `crm_kb_documents_save` | 新建/更新知识文档并索引（需 `confirm=true`） |
| `crm_kb_documents_delete` | 删除知识文档（需 `confirm=true`） |
| `crm_kb_reindex` | 重索引单篇文档（需 `confirm=true`） |
| `crm_kb_search` | 知识切片语义检索 |
| `crm_kb_ask` | 知识库 RAG 问答 |
| `crm_kb_sync_from_cms` | 从 CMS 导入产品/文章到知识库（需 `confirm=true`） |

知识库权限**完全跟随**当前 CRM 登录坐席；MCP / SEO·GEO 工作台不做额外拦权。写知识需 CRM 会话有效且账号具备对应接口权限。
| `crm_settings_get` | 读系统设置中的全局 GA 键 |
| `crm_ga_status` | GA 状态（默认全账号；可选 `site_id`） |
| `crm_ga_settings_update` | 写全局 GA（admin + `confirm=true`；白名单 `ga_*`） |
| `crm_ga_properties` | 经 CRM Worker 列 GA4 属性（需 SA/OAuth） |
| `crm_ga_bind_property` | 绑定全账号 `ga_property_id`（admin + `confirm=true`） |

### Google Analytics（Agent 配，不必开 CRM 设置页）

- **全账号一套** `ga_measurement_id` / `ga_property_id`；挂件事件靠 `ga_enabled` + `G-…`。
- 写操作需 Deploy 登录的 **管理员** 会话。
- 失败时看返回的 `next_step`：`deploy_crm_login` / `deploy_crm_login_as_admin` / `paste_measurement_id` / `crm_worker_ga_secrets`。
- 本机 GA MCP / ADC 不足 → 提示用户去 **Deploy → Google Analytics 设置**（与 CRM 写入分轨）。
- 询盘分析拉报表依赖 Worker Secrets（`GA_CLIENT_EMAIL` + `GA_PRIVATE_KEY`）或已有 OAuth，不是本机 ADC。

## 运行

Deploy 工具箱安装后，由 `mcp_launcher.py` → `mcp_server.py`：

- `CRM_ORIGIN` / `CIZHENYU_CRM_ORIGIN`：提示用；真实鉴权读 Deploy 活跃登录
