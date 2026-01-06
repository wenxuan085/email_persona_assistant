# 人设提供方式迁移计划

## 目标
将当前基于 JSON 的人设配置系统迁移到基于 Markdown 文件的系统，每个 .md 文件包含完整的提示词和配置。

## 设计决策

### 文件格式
- 使用 YAML front matter 存储配置（与现有 persona.json 结构相同）
- 使用三个连字符 `---` 作为分隔符
- 配置部分后是纯文本提示词（基础人设描述）
- 示例文件：`config/personas/default.md`

### 配置字段
保留现有 persona.json 中的所有字段：
- `name`
- `personality`
- `knowledge`
- `memory`
- `special_dates`
- `greeting_templates`
- `response_constraints`
- `reply_time_rules`
- `interruption_handling`

### 提示词处理
- 系统加载 .md 文件后，解析 YAML 配置并将纯文本提示词作为基础模板
- 当需要生成回复、主动邮件、节日问候等时，系统在基础提示词后追加相应的上下文指令（与现有逻辑一致）
- 不引入模板逻辑，用户只需编写基础人设描述

### 文件存储位置
- 继续使用 `config/personas/` 目录
- 文件扩展名为 `.md`
- `persona_selection.json` 中的 `selected_persona` 字段指向 `.md` 文件（例如 `"default.md"`）

### 向后兼容性
- 修改 `PersonaEngine` 以支持同时加载 `.json` 和 `.md` 文件（基于文件扩展名）
- 优先使用 `.md` 文件，如果存在同名的 `.md` 文件则使用它，否则回退到 `.json`
- 提供迁移脚本（可选）将现有 JSON 文件转换为 Markdown 格式

## 实施步骤

1. **添加依赖**：在 `requirements.txt` 中添加 `pyyaml`
2. **修改 PersonaEngine**：
   - 修改 `_load_persona` 方法以支持 Markdown 文件解析
   - 添加 `_parse_markdown_persona` 方法，用于提取 front matter 和提示词内容
   - 更新 `get_prompt_template` 以使用从 Markdown 加载的基础提示词
3. **更新 persona_selection.json**：
   - 将 `selected_persona` 和 `available_personas` 中的文件扩展名改为 `.md`
   - 确保 `personas_dir` 仍指向 `personas` 目录
4. **更新账户管理器**：
   - 修改 `Account` 类，使其能够处理 `.md` 文件路径
   - 更新 `validate_paths` 以检查 `.md` 文件（如果配置指向 `.md`）
5. **更新配置验证器**：
   - 扩展 `ConfigValidator` 以验证 Markdown 人设文件的结构
   - 确保必需的配置字段存在
6. **更新 Web 界面**：
   - 修改 `persona.html` 和 `persona_selection.html` 模板，以支持上传/编辑 `.md` 文件
   - 添加前端代码以便于编辑 YAML 和提示词
7. **测试**：
   - 创建测试用例，验证 Markdown 文件的加载和解析
   - 确保所有现有功能（回复、主动发送、节日问候等）正常工作
   - 进行集成测试

## 风险与缓解
- **依赖增加**：添加 `pyyaml` 会增加项目依赖，但该库稳定且轻量
- **性能影响**：解析 YAML 可能比 JSON 稍慢，但人设加载频率低，影响可忽略
- **迁移复杂性**：现有用户需要将其人设 JSON 转换为 Markdown 格式。可提供转换脚本。

## 时间线
待实施阶段完成后，可立即部署。

## 审批
请确认此计划是否符合预期。确认后，将切换到代码模式开始实施。