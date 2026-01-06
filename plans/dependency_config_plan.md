# 依赖和配置文件完善计划

## 1. 依赖项分析

### 当前依赖项 (`requirements.txt`)
现有依赖项已覆盖基本功能，但存在以下可改进点：

#### 缺失的依赖项
1. **Flask** - 用于OAuth回调服务器（可选）
   - 建议版本：`flask>=2.0.0`
   - 备注：如果使用设备代码流程，则不需要

2. **Werkzeug** - Flask的WSGI工具包
   - 建议版本：`werkzeug>=2.0.0`

3. **python-multipart** - 表单处理（如果OAuth需要）
   - 可选

4. **cryptography** - 安全令牌处理（可选）
   - 建议版本：`cryptography>=3.4`

5. **pydantic** - 配置验证（可选但推荐）
   - 建议版本：`pydantic>=2.0`

#### 版本更新建议
- `requests>=2.31.0` (最新稳定版)
- `msal>=1.24.0` (支持最新Graph API)
- `schedule>=1.2.1` (修复已知问题)

#### 平台特定依赖
- `pywin32>=305` (Windows服务支持) - 已正确使用环境标记

#### 农历计算库选择
当前使用 `lunardate>=0.3.0`，但该库更新不频繁。替代方案：
- `zhdate` - 更准确的中国农历库
- `lunar_python` - 功能更全面

建议：暂时保留 `lunardate`，但添加 `zhdate` 作为备选。

### 开发依赖
现有开发依赖足够，可添加：
- `pytest-cov>=4.0` - 测试覆盖率
- `mypy>=1.0` - 类型检查
- `pre-commit>=3.0` - 代码质量钩子

## 2. 配置文件完善

### `.env.example` 补充
当前文件已包含基本配置，建议添加：

```env
# Outlook OAuth流程类型
OUTLOOK_OAUTH_TYPE=device_code  # device_code 或 authorization_code

# MCP服务器认证（如需）
MCP_SERVER_API_KEY=your_mcp_api_key

# 代理设置（如需要）
HTTP_PROXY=http://proxy.example.com:8080
HTTPS_PROXY=http://proxy.example.com:8080

# 高级性能配置
MAX_WORKER_THREADS=3
TASK_QUEUE_SIZE=100
API_RETRY_ATTEMPTS=3
```

### 配置文件验证
需要为每个JSON配置文件添加JSON Schema验证，或使用pydantic模型。

建议创建 `src/utils/config_validator.py` 提供配置验证功能。

## 3. 具体修改任务

### 任务1: 更新requirements.txt
```diff
# Web请求
-requests>=2.28.0
+requests>=2.31.0

# 添加Flask（可选）
+flask>=2.0.0; python_version >= "3.8"

# 添加配置验证
+pydantic>=2.0
```

### 任务2: 完善.env.example
添加上述缺失的环境变量。

### 任务3: 创建配置验证工具
实现配置文件的加载和验证，确保服务启动前配置正确。

### 任务4: 创建依赖安装脚本
`scripts/install_dependencies.bat` - 自动安装所有依赖，包括可选依赖。

## 4. 实施优先级

1. 高优先级：更新requests和msal版本，确保安全
2. 中优先级：添加pydantic用于配置验证
3. 低优先级：添加Flask和OAuth回调服务器支持

## 5. 测试计划

依赖更新后需要测试：
- [ ] 所有现有功能正常
- [ ] Outlook API连接正常
- [ ] DeepSeek API调用正常
- [ ] 农历计算准确
- [ ] Windows服务安装正常

## 6. 风险评估

1. **版本冲突**：更新依赖可能导致不兼容
   - 缓解：在虚拟环境中测试后再部署

2. **新增依赖增加复杂性**
   - 缓解：将可选依赖标记为optional

3. **配置验证可能过于严格**
   - 缓解：提供宽松模式和严格模式

## 7. 下一步行动

1. 切换到代码模式实施上述修改
2. 创建配置验证工具
3. 更新安装脚本
4. 测试所有功能

---
*最后更新: 2025-12-20*
