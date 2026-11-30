# 文档索引

英文主文档：[README.md](README.md)

本索引是仓库文档的权威入口，用于区分当前/规范文档、运维手册、设计参考与
历史公开参考。如两份文档冲突，以当前/规范文档为准并报告冲突。

## 客户使用文档

日常操作从[客户使用指南](guides/README-CN.md)进入，其中包含首次登录、岗位任务、数据口径、技术支持和上线交接。
[英文配套](guides/README.md)使用相同的操作事实基线。

以下为实施、技术和文档维护团队使用的专项索引。

## 按角色

| 角色 | 入门 | 办事 | 查阅 |
|---|---|---|---|
| 交易员 | [首次登录](user/QUICK_START.md) | [交易员指南](guides/TRADER.md) | [术语](architecture/TERMINOLOGY.md) |
| 分析师、量化 | [Python SDK 快速开始（英文）](sdk/QUICKSTART.md) | [SDK 示例（英文）](sdk/EXAMPLES.md) | [SDK 参考（英文，由代码生成）](sdk/REFERENCE.md)、[Excel Power Query 刷新（英文）](sdk/POWER_QUERY.md) |
| 风险、财务 | [首次登录](user/QUICK_START.md) | [风险与财务指南](guides/RISK_AND_FINANCE.md) | [数据状态与来源](user/DATA_STATUS_AND_PROVENANCE.md) |
| IT 管理员、数据运维 | [客户上线](guides/CLIENT_ONBOARDING.md) | [管理与运维指南](guides/ADMIN_AND_OPERATIONS.md) | [API 密钥](operations/API_KEYS.md) |
| 对接其他系统的开发者 | [Python SDK 快速开始（英文）](sdk/QUICKSTART.md) | [SDK 认证](sdk/AUTHENTICATION.md)、[SDK 故障排查](sdk/TROUBLESHOOTING.md)（英文） | [API 约定](api/API_CONVENTIONS.md)、[API 合同](api/API_CONTRACT.md) |

Python SDK 文档目前只有英文版；其中每个示例都在测试中对真实服务器运行验证。

## 先读

1. [更新日志](../CHANGELOG.md)
2. [发布就绪](release/RELEASE_READINESS.md) — 当前发布状态、已验证门槛与已知生产差距。
3. [项目目录与归属](../PROJECT_DIRECTORY.md)
4. [架构决策记录](architecture/ARCHITECTURE_DECISION_RECORD.md)
## 规范与当前文档

### 治理与流程

- [架构决策与 ADR 流程](architecture/ARCHITECTURE_DECISION_RECORD.md)
- [代码规范 EN](engineering/CODING_STANDARDS.md) / [CN](engineering/CODING_STANDARDS-CN.md)
- [API 合同演进政策 EN](architecture/API_CONTRACT_EVOLUTION_POLICY.md) /
  [CN](architecture/API_CONTRACT_EVOLUTION_POLICY-CN.md)
- [API 路径政策](api/API_PATH_POLICY.md)
- [术语标准](architecture/TERMINOLOGY.md)

### 工程治理

- [工程治理索引](engineering/README.md)
- [RFC 流程](engineering/RFC_PROCESS.md)
- [RFC 索引](engineering/RFC_INDEX.md) / [模板](engineering/RFC_TEMPLATE.md)
- [ExecPlan 索引](engineering/EXECPLAN_INDEX.md) /
  [模板](engineering/EXECPLAN_TEMPLATE.md)

### 专项目录入口（英文）

- [API 文档](api/README.md) · [架构文档](architecture/README.md) ·
  [客户端文档](clients/README.md) · [部署文档](deployment/README.md) ·
  [运维手册](operations/README.md) · [Python SDK](sdk/README.md) ·
  [安全文档](security/README.md) · [用户文档](user/README.md)

### 架构与合同

- [API 合同](api/API_CONTRACT.md)
- [数据科学函数目录](api/DATA_SCIENCE_FUNCTIONS.md)
- [公共 API 约定](api/API_CONVENTIONS.md)
- [数据库合同](architecture/DB_CONTRACT.md)
- [运行存储合同](architecture/RUNTIME_STORE_CONTRACT.md)
- [SDK/CLI 合同](clients/SDK_CLI_CONTRACT.md)
- [资源池合同 EN](architecture/RESOURCE_POOL_CONTRACT-EN.md) /
  [CN](architecture/RESOURCE_POOL_CONTRACT-CN.md)
- [目标产品架构](architecture/TARGET_PRODUCT_ARCHITECTURE.md)
- [测试合同](architecture/TESTING_CONTRACT.md)
- [欧洲网络几何政策](architecture/EUROPEAN_NETWORK_GEOMETRY_POLICY.md)
- [主体身份模型](architecture/ACTOR_IDENTITY_MODEL-CN.md)
- [本体权威说明（英文）](ontology/ONTOLOGY_AUTHORITY.md)：三套本体各自的权威范围，含可执行的完整示例
- [OWL 天然气角色模型 EN](ontology/OWL_GAS_ROLE_MODEL.md) /
  [CN](ontology/OWL_GAS_ROLE_MODEL-CN.md)
- [天然气主体架构 EN](ontology/europe-natural-gas.md) /
  [CN](ontology/europe-natural-gas-CN.md)

### 研究数据基础

- [能源本体](research/ENERGY_ONTOLOGY.md)
- [时序数据模型](research/TEMPORAL_DATA_MODEL.md)
- [特征登记](research/FEATURE_REGISTRY.md)
- [目标登记](research/TARGET_REGISTRY.md)
- [数据集架构](research/DATASET_ARCHITECTURE.md)
- [时点数据集](research/POINT_IN_TIME_DATASETS.md)
- [机器学习就绪度](research/ML_READINESS.md)
- [智能体能力契约](agents/CAPABILITY_CONTRACT.md)
- [智能体原生架构](agents/AGENT_NATIVE_ARCHITECTURE.md)
- [能力登记](agents/CAPABILITY_REGISTRY.md)
- [MCP 服务](agents/MCP_SERVER.md)
- [研究计划](agents/RESEARCH_PLAN.md)
- [风险挑战](agents/RISK_CHALLENGER.md)
- [智能体回放](agents/AGENT_REPLAY.md)
- [智能体评估](agents/AGENT_EVALUATION.md)
- [安全与授权](agents/SECURITY_AND_ENTITLEMENT.md)

### 客户端规范

- [客户端文档索引](clients/README.md)
- [UI 与内容标准](clients/UI_CONTENT_STANDARDS.md) — 唯一的 UI/内容权威标准。
- [UI/UX 风格指南 EN](clients/UI_UX_STYLE_GUIDE-EN.md) /
  [CN](clients/UI_UX_STYLE_GUIDE-CN.md) — `UI_CONTENT_STANDARDS.md`
  的双语配套文档。
- [客户端技术栈](clients/CLIENT_TECH_STACK.md)
- [客户端 i18n 与主题](clients/CLIENT_I18N_THEME_SPEC.md)
- [客户端 API 合同](clients/CLIENT_API_CONTRACT.md)
- [工作区导航](clients/WORKSPACE_NAVIGATION_SPEC.md)
- [Web 应用架构 EN](clients/WEB_APPLICATION_ARCHITECTURE-EN.md) /
  [CN](clients/WEB_APPLICATION_ARCHITECTURE-CN.md)
- [地图优先决策驾驶舱 EN](clients/MAP_FIRST_TRADER_COCKPIT_SPEC-EN.md) /
  [CN](clients/MAP_FIRST_TRADER_COCKPIT_SPEC-CN.md)
- [市场定位驾驶舱 EN](clients/MARKET_POSITIONING_COCKPIT_SPEC-EN.md) /
  [CN](clients/MARKET_POSITIONING_COCKPIT_SPEC-CN.md)
- [运营术语上下文 EN](clients/OPERATIONAL_GLOSSARY_CONTEXT_SPEC-EN.md) /
  [CN](clients/OPERATIONAL_GLOSSARY_CONTEXT_SPEC-CN.md)

### 政策

- [产品边界政策](policies/PRODUCT_BOUNDARY_POLICY.md)
- [数据政策](policies/DATA_POLICY.md)
- [依赖政策](policies/DEPENDENCY_POLICY.md)

### Architecture V2 计划

Architecture V2 是绑定的目标架构与产品体验交互权威（ADR-0016）。请从入口文档开始，计划状态记录在检查点中。

- [Codex 入口](engineering/Architecture-V2/CODEX_ENTRYPOINT.md) — 自主计划唯一入口。
- [自主执行政策](engineering/Architecture-V2/AUTONOMOUS_EXECUTION_POLICY.md) — 计划的最高运行权威。
- [目标平台架构](engineering/Architecture-V2/03_TARGET_PLATFORM_ARCHITECTURE.md)、
  [产品体验架构](engineering/Architecture-V2/04_PRODUCT_EXPERIENCE_ARCHITECTURE.md)、
  [现状到目标差距矩阵](engineering/Architecture-V2/11_CURRENT_TO_TARGET_GAP_MATRIX.md)、
  [迁移路线图](engineering/Architecture-V2/12_MIGRATION_ROADMAP.md)。
- [执行状态与检查点](engineering/ARCHITECTURE_V2_EXECUTION_STATE.md) — 可恢复的计划状态。
- Wave 0 证据：[客户端清单](engineering/Architecture-V2/W0-01_CLIENT_INVENTORY.md)、
  [后端访问清单](engineering/Architecture-V2/W0-02_BACKEND_ACCESS_INVENTORY.md)、
  [冲突协调与门禁](engineering/Architecture-V2/W0-03_ARCHITECTURE_RECONCILIATION.md)、
  [架构适应度缺口](engineering/Architecture-V2/W0-03_FITNESS_GAPS.md)、
  [各波次记录的断言审计](engineering/Architecture-V2/W0-04_CLAIM_AUDIT_OF_THE_WAVE_RECORDS.md)。
- Wave 1 合同：[外壳与活动上下文](engineering/Architecture-V2/W1-01_SHELL_AND_ACTIVE_CONTEXT_CONTRACT.md)、
  [工作区模式与面板](engineering/Architecture-V2/W1-02_WORKSPACE_PATTERN_AND_PANEL_REGISTRY.md)、
  [检查器、AI 动作与命令面板](engineering/Architecture-V2/W1-03_INSPECTOR_AI_AND_COMMAND_CONTRACT.md)、
  [HostCapabilities](engineering/Architecture-V2/W1-04_HOST_CAPABILITIES_CONTRACT.md)、
  [规范化体验规格](engineering/Architecture-V2/W1-05_CANONICAL_EXPERIENCE_SPECS.md)。
- Wave 2 合同：[有效访问与 ExperienceProfile](engineering/Architecture-V2/W2-01_EFFECTIVE_ACCESS_AND_EXPERIENCE_PROFILE.md)。
- Wave 3 合同：[控制平面分离](engineering/Architecture-V2/W3-01_CONTROL_PLANE_SEPARATION.md)。
- Wave 4 合同：[统一数据平台：Data Product 与 Analysis Snapshot](engineering/Architecture-V2/W4-01_UNIFIED_DATA_PLATFORM.md)。
- Wave 5 合同：[应用投影](engineering/Architecture-V2/W5-01_APPLICATION_PROJECTIONS.md)。
- Wave 6 合同：[决策案例与决策记录](engineering/Architecture-V2/W6-01_DECISION_CASE.md)。
- Wave 7 合同：[标准 AI 动作成为产品界面](engineering/Architecture-V2/W7-01_CANONICAL_AI_ACTIONS.md)。
- Wave 8 合同：[产品错误分类法](engineering/Architecture-V2/W8-01_ERROR_TAXONOMY.md) /
  [统一任务模型](engineering/Architecture-V2/W8-02_UNIFIED_JOB_MODEL.md)。
- Wave 9 合同：[外壳界面：检查器与命令面板](engineering/Architecture-V2/W9-01_SHELL_SURFACES_INSPECTOR_AND_PALETTE.md)。

## 当前运维手册

- [本地开发](operations/LOCAL_DEVELOPMENT.md)
- [本地 Docker 运行时](operations/LOCAL_DOCKER_RUNTIME.md)
- [验证指南](operations/VALIDATION.md)
- [PostgreSQL 运行指南](operations/LIVE_POSTGRESQL.md)

- [事故响应](operations/INCIDENT_RESPONSE.md)
- [发布签名](operations/RELEASE_SIGNING.md)
- [供应商实时验证](operations/PROVIDER_VALIDATION.md)
- [成本观测来源](operations/COST_OBSERVATION_SOURCES.md)

- [数据库迁移](operations/DB_MIGRATIONS.md)
- [数据库受控升级](operations/DATABASE_UPGRADE.md)
- [监控：指标、告警、日志、追踪](operations/MONITORING.md)
- [告警处置](operations/ALERT_RESPONSES.md)
- [数据库运行加固](operations/DB_RUNTIME_HARDENING.md)
- [备份与恢复](operations/BACKUP_RESTORE.md)
- [SLO](operations/SLO.md)
- [来源覆盖读取](operations/SOURCE_COVERAGE_READ.md)
- [生产数据源运营 EN](operations/PRODUCTION_SOURCE_OPERATIONS.md) /
  [CN](operations/PRODUCTION_SOURCE_OPERATIONS-CN.md)
- [模拟行情来源](operations/SIMULATED_MARKET_PRICE_SOURCES.md)
- [组合网络优化 EN](operations/PORTFOLIO_NETWORK_OPTIMIZATION.md) /
  [CN](operations/PORTFOLIO_NETWORK_OPTIMIZATION-CN.md)
- [储气与提名评估 EN](operations/STORAGE_NOMINATION_ASSESSMENT.md) /
  [CN](operations/STORAGE_NOMINATION_ASSESSMENT-CN.md)
- [身份、授权与审计 EN](operations/IDENTITY_AUDIT_GOVERNANCE.md) /
  [CN](operations/IDENTITY_AUDIT_GOVERNANCE-CN.md)
- [OIDC access token EN](operations/OIDC_ACCESS_TOKEN.md) /
  [CN](operations/OIDC_ACCESS_TOKEN-CN.md)
- [DeepSeek 实时监控 EN](operations/LLM_MONITORING-EN.md) /
  [CN](operations/LLM_MONITORING-CN.md)
- [市场定位导入 EN](operations/MARKET_POSITIONING_IMPORTS-EN.md) /
  [CN](operations/MARKET_POSITIONING_IMPORTS-CN.md)

## 用户与 UAT 文档

- [快速开始](user/QUICK_START.md)
- [市场工作流](user/MARKET_WORKFLOW.md)
- [组合工作流](user/PORTFOLIO_WORKFLOW.md)
- [决策复核](user/DECISION_REVIEW.md)
- [数据状态与来源](user/DATA_STATUS_AND_PROVENANCE.md)
- [商业 UAT 计划](uat/COMMERCIAL_UAT_PLAN.md)
- [已申报付款可视化验收固定数据](uat/DECLARED_PAYMENT_VISUAL_ACCEPTANCE.md)
- [交易员 UAT 脚本](uat/TRADER_UAT_SCRIPT.md)
- [UAT 反馈模板](uat/UAT_FEEDBACK_TEMPLATE.md)
- [RC 缺陷登记](uat/RC_DEFECT_REGISTER.md)
- [AI 评估报告](uat/AI_EVALUATION_REPORT.md)
- [无障碍报告](uat/ACCESSIBILITY_REPORT.md)
- [I18N 报告](uat/I18N_REPORT.md)
- [RC 验收报告](uat/RC_ACCEPTANCE_REPORT.md)

## 发布、安全与部署

- [发布就绪](release/RELEASE_READINESS.md)
- [发布工程规范](release/RELEASE_ENGINEERING_SPEC.md)
- [发布渠道](release/RELEASE_CHANNELS.md)
- [1.0.0 beta 交付包](release/DELIVERY_PACKAGE_1.0.0-beta.md)（英文）与[发布说明](release/notes/1.0.0-beta-RELEASE_NOTES.md)（英文）
- [单点登录（英文）](operations/ENTERPRISE_SSO.md)
- [ETRM/ERP 集成（英文）](integration/ERP_ETRM_INTEGRATION.md)
- [合规审计（英文）](compliance/COMPLIANCE_AUDIT.md)
- [标准与法规合规矩阵（英文）](compliance/STANDARDS_COMPLIANCE_MATRIX.md)
- [CISO 上线前安全与供应商审计包（英文）](security/CISO_PRE_ONBOARDING_PACK.md)
- [设计系统（英文）](ux/DESIGN_SYSTEM.md)
- [GA 发布门槛](release/GA_RELEASE_GATES.md)
- [软件供应链](release/SUPPLY_CHAIN.md)
- [更新策略](release/UPDATE_POLICY.md)
- [Windows 安装](release/INSTALL_WINDOWS.md)
- [Linux 安装](release/INSTALL_LINUX.md)
- [第三方声明](../THIRD_PARTY_NOTICES.md)
- [安全验收证据 EN](release/SECURITY_ACCEPTANCE_EVIDENCE.md) /
  [CN](release/SECURITY_ACCEPTANCE_EVIDENCE-CN.md)
- [部署角色 EN](deployment/DEPLOYMENT_ROLES-EN.md) /
  [CN](deployment/DEPLOYMENT_ROLES-CN.md)
- [自托管测试/演示服务器（英文）](deployment/SELF_HOSTED_DEMO.md) — `deploy/demo/compose.yaml` 与根目录
  `Dockerfile`：测试人员登录、演示数据均标为模拟；不是客户运行时

## 文档状态规则

- 当前架构政策、API 合同、客户端标准和当前运维手册具有规范性。
- `*-EN.md` 与 `*-CN.md` 是语言配套文件，必须描述同一行为。

## 文档维护

- 内部 Markdown 链接由
  [`scripts/ci/check_markdown_links.py`](../scripts/ci/check_markdown_links.py)
  检查。
- 过时文档在更新引用后移除，不在公开交付仓库中保留内部里程碑证据。
