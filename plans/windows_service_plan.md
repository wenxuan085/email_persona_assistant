# Windows服务脚本完善计划

## 1. 现有脚本评估

### install_service.bat
**优点：**
- 支持两种服务安装方式：nssm 和 pywin32
- 包含依赖安装和配置检查
- 提供用户友好的提示和后续指引

**待改进点：**

#### 1.1 nssm 自动下载
- 当前：仅检查当前目录是否存在 nssm.exe
- 问题：用户需要手动下载 nssm
- 建议：添加自动下载功能（从 GitHub releases 下载）

#### 1.2 服务恢复策略
- 当前：未配置服务失败恢复
- 建议：添加服务恢复配置（失败后重启，最多3次）

#### 1.3 环境变量设置
- 当前：仅提示用户手动设置
- 建议：提供可选自动设置（使用 setx），但需管理员权限

#### 1.4 虚拟环境支持
- 当前：直接使用系统 Python
- 建议：支持虚拟环境（检测 venv 或 conda）

#### 1.5 日志记录
- 当前：安装过程日志仅输出到控制台
- 建议：同时记录到文件 `logs/install.log`

#### 1.6 服务账户配置
- 当前：使用默认 LocalSystem 账户
- 建议：允许指定服务账户（用于网络访问等）

### uninstall_service.bat
**优点：**
- 尝试多种删除服务的方法
- 清理临时文件

**待改进点：**
- 删除日志文件可能不必要（建议保留或备份）
- 缺少服务状态检查

## 2. 改进方案

### 方案A：增强现有脚本（推荐）
保持现有架构，但增强功能：

#### 2.1 nssm 自动下载
```batch
REM 下载 nssm（如果不存在）
if not exist "nssm.exe" (
    echo 下载 nssm...
    powershell -Command "Invoke-WebRequest -Uri 'https://nssm.cc/release/nssm-2.24.zip' -OutFile 'nssm.zip'"
    powershell -Command "Expand-Archive -Path 'nssm.zip' -DestinationPath '.' -Force"
    copy "nssm-2.24\win64\nssm.exe" "nssm.exe" /Y
    rmdir /s /q "nssm-2.24"
    del "nssm.zip"
)
```

#### 2.2 服务恢复配置
```batch
REM 配置服务恢复（仅nssm方式）
if exist "nssm.exe" (
    nssm set %SERVICE_NAME% AppRestartDelay 10000
    nssm set %SERVICE_NAME% AppRestartDelay 10000
    nssm set %SERVICE_NAME% AppThrottle 30000
    nssm set %SERVICE_NAME% AppExit 1 Restart
    nssm set %SERVICE_NAME% AppExit 2 Restart
)
```

#### 2.3 可选环境变量设置
```batch
choice /c YN /M "是否自动设置环境变量？(需要管理员权限)"
if errorlevel 2 (
    echo 跳过环境变量自动设置
) else (
    setx DEEPSEEK_API_KEY "your_key_here" /M
    echo 环境变量已设置（需要重启生效）
)
```

#### 2.4 虚拟环境检测
```batch
REM 检查是否在虚拟环境中
if exist "venv\Scripts\python.exe" (
    set PYTHON_EXE=venv\Scripts\python.exe
    echo 检测到虚拟环境，使用: %PYTHON_EXE%
)
```

### 方案B：创建 PowerShell 脚本
创建 `install_service.ps1` 以提供更强大的功能：
- 更好的错误处理
- 条件安装
- 配置验证
- 回滚支持

## 3. 具体修改任务

### 任务1：增强 install_service.bat
- [ ] 添加 nssm 自动下载（带错误处理）
- [ ] 添加服务恢复配置
- [ ] 改进环境变量设置选项
- [ ] 添加虚拟环境支持
- [ ] 添加安装日志记录
- [ ] 验证服务安装是否成功

### 任务2：增强 uninstall_service.bat
- [ ] 添加日志备份功能（移动而非删除）
- [ ] 添加服务存在性检查
- [ ] 添加卸载确认提示

### 任务3：创建服务测试脚本
- `test_service.bat` - 测试服务功能是否正常

### 任务4：创建服务管理脚本
- `manage_service.bat` - 启动、停止、重启、查看状态

## 4. 实施优先级

1. **高优先级**：nssm 自动下载（提升用户体验）
2. **中优先级**：服务恢复配置（提高可靠性）
3. **中优先级**：安装日志记录（便于调试）
4. **低优先级**：虚拟环境支持（高级用户）

## 5. 测试计划

- [ ] 在干净 Windows Server 环境中测试安装
- [ ] 测试 nssm 和 pywin32 两种安装方式
- [ ] 测试服务启动、停止、重启
- [ ] 测试服务恢复功能（模拟崩溃）
- [ ] 测试卸载脚本

## 6. 风险评估

1. **自动下载风险**：网络问题或 nssm 版本变更
   - 缓解：提供备用下载源，校验文件哈希

2. **权限问题**：需要管理员权限的操作可能失败
   - 缓解：清晰提示用户以管理员身份运行

3. **环境变量污染**：设置系统环境变量可能影响其他应用
   - 缓解：仅设置必要的变量，提供撤销脚本

## 7. 后续步骤

1. 切换到代码模式实施上述改进
2. 创建测试环境验证脚本
3. 更新 README.md 中的安装说明
4. 考虑创建 Chocolatey 包或 MSI 安装包（长期）

---
*最后更新: 2025-12-20*
