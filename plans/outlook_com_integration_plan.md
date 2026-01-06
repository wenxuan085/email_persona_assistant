# Outlook COM 集成计划

## 概述

将现有的基于 Client ID 的 Outlook Graph API 邮件收发层替换为使用 Outlook COM 接口（通过 `pywin32`）。保持现有的人设引擎、排队系统、记忆系统等高级功能不变，仅替换底层的邮件获取和发送实现。

## 目标

- 移除对 Azure Client ID/Secret 的依赖
- 通过 Outlook 桌面客户端直接读取和发送邮件
- 保持与现有 `OutlookService` 接口的兼容性，最小化上层代码修改
- 支持多账户（通过 COM 访问多个 Outlook 邮箱账户）
- 提供配置选项，允许在 Graph API 和 COM 模式之间切换

## 技术方案

### 1. 配置扩展

在 `outlook_config.json` 中添加 `mode` 字段，可选值：
- `"graph"`（默认）：使用现有的 Graph API
- `"com"`：使用 Outlook COM 接口

COM 模式下的配置文件示例：
```json
{
  "mode": "com",
  "profile": "默认",  // Outlook 配置文件名称（可选）
  "mailbox": "user@example.com",  // 邮箱地址（可选，用于多账户）
  "polling_enabled": true,
  "max_retries": 3
}
```

对于 COM 模式，`client_id`、`tenant_id`、`client_secret`、`scopes` 等字段不再必需，但为了向后兼容可以保留（可置空）。

### 2. 服务类设计

#### 基类（可选）
定义抽象基类 `BaseOutlookService`，包含以下抽象方法：
- `get_recent_emails(top: int = 10, skip: int = 0) -> List[Dict]`
- `send_email(recipient_email: str, subject: str, body: str, is_html: bool = False) -> bool`
- `reply_to_email(original_email_id: str, reply_content: str, is_html: bool = False) -> bool`
- `get_email_details(email_id: str) -> Dict`
- `mark_as_read(email_id: str) -> bool`
- `create_subscription` 和 `renew_subscription` 在 COM 模式下可返回 `None`/空实现。

#### 具体实现类

**OutlookGraphService**（现有 `OutlookService` 重命名）
- 保持现有 Graph API 实现不变

**OutlookCOMService**（新建）
- 使用 `win32com.client.Dispatch("Outlook.Application")` 获取 Outlook 实例
- 通过 `Namespace` 对象访问邮箱文件夹
- 实现邮件读取、发送、回复等功能

### 3. OutlookCOMService 核心方法实现

#### `__init__(self, config_path: str)`
- 加载配置文件
- 初始化 COM 连接：`self.outlook = win32com.client.Dispatch("Outlook.Application")`
- 根据配置的 `profile` 或 `mailbox` 获取对应的 `Namespace` 和 `Inbox` 文件夹
- 设置日志

#### `get_recent_emails(top: int = 10, skip: int = 0) -> List[Dict]`
- 访问 `Inbox` 文件夹的 `Items` 集合
- 按 `ReceivedTime` 降序排序
- 返回包含 `id`、`subject`、`body`、`sender`、`receivedDateTime` 等字段的字典列表
- 注意：COM 对象的 `EntryID` 可作为邮件唯一标识

#### `send_email(recipient_email: str, subject: str, body: str, is_html: bool = False) -> bool`
- 创建新的 `MailItem`：`self.outlook.CreateItem(0)`
- 设置收件人、主题、正文
- 调用 `.Send()` 方法发送
- 异常处理并返回成功/失败状态

#### `reply_to_email(original_email_id: str, reply_content: str, is_html: bool = False) -> bool`
- 根据 `original_email_id`（即 `EntryID`）查找原始邮件
- 调用 `original.Reply()` 创建回复邮件
- 设置回复内容，调用 `.Send()`

#### `get_email_details(email_id: str) -> Dict`
- 根据 `EntryID` 获取邮件对象
- 提取详细信息并返回字典

#### `mark_as_read(email_id: str) -> bool`
- 将邮件的 `UnRead` 属性设置为 `False`

#### `create_subscription` 和 `renew_subscription`
- COM 模式不支持 Graph 订阅，返回 `None` 或抛出 `NotImplementedError`

### 4. 多账户支持

Outlook COM 对象可以访问多个邮箱账户（通过 `Namespace.Folders` 遍历）。配置中的 `mailbox` 字段可用于指定目标邮箱地址。实现时需根据 `mailbox` 匹配正确的 `Store` 和 `Inbox`。

### 5. 配置验证器更新

修改 `config_validator.py` 中的 `_validate_outlook_config` 方法：
- 如果 `mode` 为 `"com"`，则跳过 `client_id`、`tenant_id`、`client_secret`、`scopes` 的必需性检查
- 验证 `profile` 和 `mailbox` 字段（如果存在）

### 6. 服务工厂

修改 `OutlookService` 类（位于 `outlook_service.py`），使其成为工厂类或适配器：
- 在 `__init__` 中读取配置的 `mode` 字段
- 根据 `mode` 初始化对应的内部实现（`OutlookGraphService` 或 `OutlookCOMService`）
- 将所有方法调用委托给内部实现

这样，现有的 `OutlookService(account.outlook_config_path)` 实例化代码无需修改。

### 7. 依赖管理

`requirements.txt` 中已包含条件依赖 `pywin32>=305; sys_platform == 'win32'`，确保在 Windows 上安装。对于非 Windows 平台，COM 模式不可用，应禁用或给出明确错误。

### 8. 错误处理与日志

- COM 操作可能抛出 `pywin32` 异常（如 `com_error`），需妥善捕获并记录
- 处理 Outlook 未启动或未登录的情况（可能需要启动 Outlook 或提示用户）
- 在日志中区分 Graph API 和 COM 模式的操作记录

## 实施步骤

1. **创建 OutlookCOMService 类**
   - 新建 `src/services/outlook_com_service.py`
   - 实现上述核心方法
   - 编写单元测试（可选）

2. **修改 OutlookService 类作为工厂**
   - 在 `outlook_service.py` 中添加模式检测和委托逻辑
   - 保持原有 Graph API 代码不变，重命名为内部类或单独模块

3. **更新配置验证**
   - 修改 `config_validator.py` 支持 COM 模式
   - 调整环境变量验证（COM 模式下不需要 `OUTLOOK_CLIENT_ID` 等）

4. **调整账户管理**
   - 确保 `Account` 类能正确传递配置路径
   - 多账户模式下每个账户可独立选择 Graph 或 COM

5. **测试与验证**
   - 编写测试脚本验证 COM 功能
   - 在 Outlook 桌面客户端环境中进行端到端测试
   - 验证邮件读取、发送、回复、标记已读等基本功能

6. **文档更新**
   - 更新 `README.md`，添加 COM 模式配置说明
   - 更新部署脚本（如有需要）

7. **部署**
   - 确保目标 Windows 服务器已安装 Outlook 并配置好邮箱账户
   - 更新服务安装脚本，检查 Outlook 可用性

## 风险与注意事项

1. **平台依赖**：COM 模式仅限 Windows，且要求安装 Outlook 桌面客户端（版本兼容性）。
2. **性能**：COM 调用比 Graph API 慢，可能影响大批量邮件处理。
3. **稳定性**：Outlook 进程崩溃可能导致 COM 连接失败；需实现重连机制。
4. **安全**：COM 接口不需要网络权限，但需要本地 Outlook 已登录相应账户。
5. **多账户**：需确保 COM 能访问到正确的邮箱（特别是多个 Exchange 账户情形）。
6. **与现有功能兼容**：订阅功能在 COM 模式下无法实现，需降级为轮询（`polling_enabled`）。

## 备用方案

如果 COM 实现过于复杂或不可靠，可考虑以下替代方案：

1. **IMAP/POP3**：通过 IMAP 协议直接连接 Outlook 邮箱（需启用相关服务）。
2. **EWS (Exchange Web Services)**：使用 `exchangelib` 库，仍需要账户凭证但不需要 Client ID。
3. **UI 自动化**：使用 `pyautogui` 模拟用户操作（可靠性更低）。

鉴于用户明确要求使用 Outlook COM 接口，本计划以此为核心。

## 时间估算

（不提供具体时间，仅列出任务顺序）

按上述实施步骤顺序执行，每个步骤可作为一个独立的开发迭代。

## 下一步

与用户确认本设计方案，获得批准后进入详细实现阶段（切换到 Code 模式）。