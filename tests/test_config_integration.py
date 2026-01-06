#!/usr/bin/env python3
"""
测试配置集成功能

测试配置导出、导入、验证等集成功能
"""

import os
import sys
import json
import tempfile
import shutil
from pathlib import Path
import pytest

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.integrated_config_schema import (
    IntegratedConfigSchema,
    load_integrated_config,
    save_integrated_config
)
from src.utils.config_exporter import ConfigExporter
from src.utils.config_importer import ConfigImporter
from src.utils.config_validator import IntegratedConfigValidator


class TestIntegratedConfigSchema:
    """测试集成配置文件格式"""
    
    def test_schema_creation(self):
        """测试模式创建"""
        schema = IntegratedConfigSchema()
        assert schema is not None
        assert hasattr(schema, 'FORMAT_VERSION')
        assert schema.FORMAT_VERSION == "1.0"
    
    def test_minimal_config(self):
        """测试最小化配置"""
        config = {
            "metadata": {
                "version": "1.0",
                "format_version": "1.0",
                "created_at": "2025-01-01T00:00:00Z",
                "description": "测试配置",
                "source_config_dir": "./config",
                "export_tool_version": "1.0",
                "included_configs": ["测试配置"],
                "excluded_configs": []
            },
            "config_files": {
                "root": {
                    "service_config.json": "service_config.json",
                    "triggers.json": "triggers.json",
                    "deepseek_config.json": "deepseek_config.json",
                    "persona_selection.json": "persona_selection.json"
                },
                "users": {
                    "users.json": "users.json",
                    "mailboxes.json": "mailboxes.json"
                }
            },
            "file_contents": {
                "text_files": {},
                "markdown_files": {}
            },
            "directory_structure": {
                "config": {
                    "users": {}
                }
            }
        }
        
        # 验证配置
        errors = IntegratedConfigSchema.validate_schema(config)
        valid = len(errors) == 0
        assert valid, f"配置验证失败: {errors}"
    
    def test_load_and_validate(self, tmp_path):
        """测试加载和验证配置文件"""
        # 创建测试配置文件
        config = {
            "metadata": {
                "version": "1.0",
                "format_version": "1.0",
                "created_at": "2025-01-01T00:00:00Z",
                "description": "测试配置",
                "source_config_dir": "./config",
                "export_tool_version": "1.0",
                "included_configs": ["测试配置"],
                "excluded_configs": []
            },
            "config_files": {
                "root": {
                    "service_config.json": "service_config.json",
                    "triggers.json": "triggers.json",
                    "deepseek_config.json": "deepseek_config.json",
                    "persona_selection.json": "persona_selection.json"
                },
                "users": {
                    "users.json": "users.json",
                    "mailboxes.json": "mailboxes.json"
                }
            },
            "file_contents": {
                "text_files": {
                    "service_config.json": '{"api_key": "test"}',
                    "triggers.json": '{"triggers": []}',
                    "deepseek_config.json": '{"api_key": "test_key"}',
                    "persona_selection.json": '{"personas": []}',
                    "users.json": '{"users": []}',
                    "mailboxes.json": '{"mailboxes": []}'
                },
                "markdown_files": {}
            },
            "directory_structure": {
                "config": {
                    "users": {}
                }
            }
        }
        
        config_file = tmp_path / "test_config.json"
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        # 测试加载
        loaded_config = load_integrated_config(str(config_file))
        assert loaded_config is not None
        assert loaded_config["metadata"]["version"] == "1.0"
        
        # 测试验证
        errors = IntegratedConfigSchema.validate_schema(loaded_config)
        valid = len(errors) == 0
        assert valid, f"配置验证失败: {errors}"


class TestConfigExporter:
    """测试配置导出功能"""
    
    def test_exporter_initialization(self, tmp_config_dir):
        """测试导出器初始化"""
        exporter = ConfigExporter(str(tmp_config_dir))
        assert exporter.config_dir == str(tmp_config_dir)
        assert exporter.exclude_patterns is not None
        assert 'festivals.json' in exporter.exclude_patterns
    
    def test_export_minimal_config(self, tmp_config_dir, tmp_path):
        """测试导出最小化配置"""
        # 创建最小化配置文件
        (tmp_config_dir / "service_config.json").write_text('{"api_key": "test"}')
        (tmp_config_dir / "users.json").write_text('{"users": []}')
        
        exporter = ConfigExporter(str(tmp_config_dir))
        output_file = tmp_path / "exported_config.json"
        
        success = exporter.export(str(output_file), compress=False)
        assert success, "导出失败"
        assert output_file.exists()
        
        # 验证导出文件
        with open(output_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        assert "metadata" in config
        assert "config_files" in config
        assert "file_contents" in config
        assert config["metadata"]["file_count"] >= 2
    
    def test_exclude_patterns(self, tmp_config_dir, tmp_path):
        """测试排除模式"""
        # 创建应该被排除的文件
        (tmp_config_dir / "festivals.json").write_text('{"festivals": []}')
        (tmp_config_dir / "personas").mkdir()
        (tmp_config_dir / "personas" / "default.md").write_text('# Persona')
        
        # 创建应该被包含的文件
        (tmp_config_dir / "service_config.json").write_text('{"api_key": "test"}')
        
        exporter = ConfigExporter(str(tmp_config_dir))
        output_file = tmp_path / "exported_config.json"
        
        success = exporter.export(str(output_file), compress=False)
        assert success, "导出失败"
        
        with open(output_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # 验证排除的文件不在配置中
        text_files = config["file_contents"]["text_files"]
        assert "festivals.json" not in text_files
        
        # 验证包含的文件在配置中
        assert "service_config.json" in text_files


class TestConfigImporter:
    """测试配置导入功能"""
    
    def test_importer_initialization(self, tmp_path):
        """测试导入器初始化"""
        # 创建测试配置文件
        config = {
            "metadata": {"version": "1.0"},
            "config_files": {"root": {}, "users": {}},
            "file_contents": {"text_files": {}, "markdown_files": {}},
            "directory_structure": {"root": [], "users": {}}
        }
        
        config_file = tmp_path / "test_config.json"
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        importer = ConfigImporter(str(config_file))
        assert importer.config_file == str(config_file)
        assert importer.config_data is not None
    
    def test_import_minimal_config(self, tmp_path):
        """测试导入最小化配置"""
        # 创建目标目录
        target_dir = tmp_path / "target_config"
        target_dir.mkdir()
        
        # 创建测试配置文件
        config = {
            "metadata": {
                "version": "1.0",
                "export_timestamp": "2025-01-01T00:00:00Z",
                "file_count": 2
            },
            "config_files": {
                "root": {
                    "service_config.json": "service_config.json"
                },
                "users": {}
            },
            "file_contents": {
                "text_files": {
                    "service_config.json": '{"api_key": "imported_value"}'
                },
                "markdown_files": {}
            },
            "directory_structure": {
                "root": ["service_config.json"],
                "users": {}
            }
        }
        
        config_file = tmp_path / "test_config.json"
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        importer = ConfigImporter(str(config_file))
        success = importer.import_config(str(target_dir), backup=False, force=True)
        
        assert success, "导入失败"
        
        # 验证文件已创建
        service_config_file = target_dir / "service_config.json"
        assert service_config_file.exists()
        
        with open(service_config_file, 'r', encoding='utf-8') as f:
            content = json.load(f)
        
        assert content["api_key"] == "imported_value"
    
    def test_backup_creation(self, tmp_path):
        """测试备份创建"""
        # 创建目标目录和现有文件
        target_dir = tmp_path / "target_config"
        target_dir.mkdir()
        (target_dir / "existing_config.json").write_text('{"old": "value"}')
        
        # 创建测试配置文件
        config = {
            "metadata": {"version": "1.0"},
            "config_files": {"root": {}, "users": {}},
            "file_contents": {"text_files": {}, "markdown_files": {}},
            "directory_structure": {"root": [], "users": {}}
        }
        
        config_file = tmp_path / "test_config.json"
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        importer = ConfigImporter(str(config_file))
        success = importer.import_config(str(target_dir), backup=True, force=True)
        
        assert success, "导入失败"
        assert importer.backup_dir is not None
        assert importer.backup_dir.exists()
        
        # 验证备份文件存在
        backup_files = list(importer.backup_dir.rglob("*"))
        assert len(backup_files) > 0


class TestIntegratedConfigValidator:
    """测试集成配置验证器"""
    
    def test_validator_initialization(self):
        """测试验证器初始化"""
        validator = IntegratedConfigValidator()
        assert validator is not None
    
    def test_validate_valid_config(self, tmp_path):
        """测试验证有效配置"""
        # 创建有效配置文件
        config = {
            "metadata": {
                "version": "1.0",
                "export_timestamp": "2025-01-01T00:00:00Z",
                "file_count": 1
            },
            "config_files": {
                "root": {
                    "test.json": "test.json"
                },
                "users": {}
            },
            "file_contents": {
                "text_files": {
                    "test.json": '{"test": "value"}'
                },
                "markdown_files": {}
            },
            "directory_structure": {
                "root": ["test.json"],
                "users": {}
            }
        }
        
        config_file = tmp_path / "valid_config.json"
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        validator = IntegratedConfigValidator()
        valid, errors = validator.validate_integrated_config(str(config_file))
        
        assert valid, f"有效配置验证失败: {errors}"
        assert len(errors) == 0
    
    def test_validate_invalid_config(self, tmp_path):
        """测试验证无效配置"""
        # 创建无效配置文件（缺少必需字段）
        config = {
            "metadata": {
                "version": "1.0"
            }
            # 缺少其他必需字段
        }
        
        config_file = tmp_path / "invalid_config.json"
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        
        validator = IntegratedConfigValidator()
        valid, errors = validator.validate_integrated_config(str(config_file))
        
        assert not valid, "无效配置应该验证失败"
        assert len(errors) > 0


class TestEndToEnd:
    """测试端到端功能"""
    
    def test_export_import_cycle(self, tmp_config_dir, tmp_path):
        """测试导出-导入循环"""
        # 创建测试配置文件
        (tmp_config_dir / "service_config.json").write_text('{"api_key": "original_value"}')
        (tmp_config_dir / "users.json").write_text('{"users": ["test_user"]}')
        
        # 导出配置
        exporter = ConfigExporter(str(tmp_config_dir))
        export_file = tmp_path / "export.json"
        
        export_success = exporter.export(str(export_file), compress=False)
        assert export_success, "导出失败"
        
        # 创建新的目标目录
        target_dir = tmp_path / "import_target"
        target_dir.mkdir()
        
        # 导入配置
        importer = ConfigImporter(str(export_file))
        import_success = importer.import_config(str(target_dir), backup=False, force=True)
        
        assert import_success, "导入失败"
        
        # 验证导入的文件
        imported_service_config = target_dir / "service_config.json"
        imported_users_json = target_dir / "users.json"
        
        assert imported_service_config.exists()
        assert imported_users_json.exists()
        
        with open(imported_service_config, 'r', encoding='utf-8') as f:
            service_config = json.load(f)
        
        assert service_config["api_key"] == "original_value"
        
        with open(imported_users_json, 'r', encoding='utf-8') as f:
            users_config = json.load(f)
        
        assert "test_user" in users_config["users"]


# 测试夹具
@pytest.fixture
def tmp_config_dir(tmp_path):
    """创建临时配置目录"""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    
    # 创建子目录结构
    (config_dir / "users").mkdir()
    (config_dir / "users" / "default").mkdir()
    (config_dir / "users" / "default" / "mailboxes").mkdir()
    (config_dir / "users" / "default" / "mailboxes" / "default_mailbox").mkdir()
    
    return config_dir


if __name__ == "__main__":
    pytest.main([__file__, "-v"])