# 人设管理技术实现方案

## 1. 技术架构概览

### 1.1 系统架构图
```mermaid
graph TB
    subgraph "前端 (Browser)"
        A[用户界面] --> B[React组件]
        B --> C[状态管理]
        B --> D[API客户端]
    end
    
    subgraph "后端 (Flask)"
        E[Flask应用] --> F[API路由]
        F --> G[业务逻辑层]
        G --> H[数据访问层]
        H --> I[文件系统]
    end
    
    subgraph "数据层"
        I --> J[配置文件]
        I --> K[缓存系统]
        I --> L[备份存储]
    end
    
    D --> F
    G --> M[人设引擎]
    M --> N[格式转换器]
    M --> O[验证器]
```

### 1.2 技术栈选择
| 组件 | 技术选择 | 理由 |
|------|----------|------|
| **前端框架** | React + TypeScript | 组件化、类型安全、生态丰富 |
| **UI库** | Ant Design + Bootstrap | 美观、组件丰富、响应式 |
| **状态管理** | Redux Toolkit | 可预测状态管理、开发工具支持 |
| **编辑器** | CodeMirror 6 + Monaco Editor | 代码高亮、自动补全、多语言支持 |
| **HTTP客户端** | Axios | 拦截器、错误处理、取消请求 |
| **后端框架** | Flask + Flask-RESTful | 轻量级、灵活、Python生态 |
| **数据序列化** | Marshmallow + Pydantic | 数据验证、序列化、类型提示 |
| **文件处理** | Python标准库 + PyYAML | 成熟稳定、功能完善 |
| **缓存** | Redis | 高性能、持久化、数据结构丰富 |
| **监控** | Prometheus + Grafana | 指标收集、可视化、告警 |

## 2. 前端实现方案

### 2.1 项目结构
```
src/
├── components/           # 可复用组件
│   ├── PersonaFileManager/  # 文件管理器
│   ├── PersonaEditor/       # 编辑器组件
│   ├── PersonaPreview/      # 预览组件
│   ├── FormatConverter/     # 格式转换器
│   └── common/              # 通用组件
├── pages/                # 页面组件
│   └── PersonaManagement/   # 人设管理页面
├── store/                # 状态管理
│   ├── slices/           # Redux切片
│   │   ├── filesSlice.ts
│   │   ├── editorSlice.ts
│   │   └── systemSlice.ts
│   └── index.ts
├── services/             # API服务
│   ├── personaApi.ts
│   ├── fileService.ts
│   └── conversionService.ts
├── utils/                # 工具函数
│   ├── validation.ts
│   ├── formatUtils.ts
│   └── fileUtils.ts
├── types/                # TypeScript类型定义
│   ├── persona.ts
│   ├── api.ts
│   └── editor.ts
└── styles/               # 样式文件
    ├── variables.scss
    ├── components.scss
    └── layout.scss
```

### 2.2 核心组件实现

#### 2.2.1 PersonaFileManager组件
```typescript
// components/PersonaFileManager/PersonaFileManager.tsx
interface PersonaFileManagerProps {
  onFileSelect: (file: PersonaFile) => void;
  currentFile?: PersonaFile;
}

const PersonaFileManager: React.FC<PersonaFileManagerProps> = ({
  onFileSelect,
  currentFile
}) => {
  const [files, setFiles] = useState<PersonaFile[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  
  // 加载文件列表
  const loadFiles = async () => {
    setLoading(true);
    try {
      const response = await personaApi.listFiles();
      setFiles(response.data.files);
    } catch (error) {
      console.error('加载文件列表失败:', error);
    } finally {
      setLoading(false);
    }
  };
  
  // 过滤文件
  const filteredFiles = useMemo(() => {
    return files.filter(file => 
      file.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      file.metadata?.name?.toLowerCase().includes(searchQuery.toLowerCase())
    );
  }, [files, searchQuery]);
  
  return (
    <div className="persona-file-manager">
      <div className="file-manager-header">
        <Input.Search
          placeholder="搜索文件..."
          value={searchQuery}
          onChange={e => setSearchQuery(e.target.value)}
          allowClear
        />
        <Button onClick={loadFiles} loading={loading}>
          刷新
        </Button>
      </div>
      
      <div className="file-list">
        {filteredFiles.map(file => (
          <FileItem
            key={file.path}
            file={file}
            isSelected={currentFile?.path === file.path}
            onSelect={() => onFileSelect(file)}
            onDelete={handleDeleteFile}
            onRename={handleRenameFile}
          />
        ))}
      </div>
      
      <div className="file-actions">
        <Button onClick={handleCreateFile}>新建文件</Button>
        <Button onClick={handleUploadFile}>上传文件</Button>
      </div>
    </div>
  );
};
```

#### 2.2.2 PersonaEditor组件
```typescript
// components/PersonaEditor/PersonaEditor.tsx
interface PersonaEditorProps {
  file: PersonaFile;
  content: PersonaContent;
  onChange: (content: PersonaContent) => void;
}

const PersonaEditor: React.FC<PersonaEditorProps> = ({
  file,
  content,
  onChange
}) => {
  const [editorMode, setEditorMode] = useState<'form' | 'code' | 'split'>('form');
  const [validationErrors, setValidationErrors] = useState<ValidationError[]>([]);
  
  // 根据文件格式选择编辑器
  const renderEditor = () => {
    if (file.format === 'json') {
      return editorMode === 'form' ? (
        <JSONFormEditor
          data={content}
          onChange={onChange}
          schema={personaJsonSchema}
        />
      ) : (
        <JSONCodeEditor
          value={JSON.stringify(content, null, 2)}
          onChange={handleCodeChange}
        />
      );
    } else if (file.format === 'markdown') {
      return (
        <MarkdownEditor
          value={content}
          onChange={onChange}
          showPreview={editorMode !== 'code'}
        />
      );
    }
  };
  
  // 验证内容
  const validateContent = async () => {
    try {
      const errors = await validationService.validate(content, file.format);
      setValidationErrors(errors);
      return errors.length === 0;
    } catch (error) {
      console.error('验证失败:', error);
      return false;
    }
  };
  
  return (
    <div className="persona-editor">
      <div className="editor-header">
        <div className="editor-tabs">
          <Button.Group>
            <Button 
              type={editorMode === 'form' ? 'primary' : 'default'}
              onClick={() => setEditorMode('form')}
            >
              表单编辑
            </Button>
            <Button 
              type={editorMode === 'code' ? 'primary' : 'default'}
              onClick={() => setEditorMode('code')}
            >
              代码编辑
            </Button>
            <Button 
              type={editorMode === 'split' ? 'primary' : 'default'}
              onClick={() => setEditorMode('split')}
            >
              拆分视图
            </Button>
          </Button.Group>
        </div>
        
        <div className="editor-actions">
          <Button onClick={validateContent}>验证</Button>
          <Button type="primary" onClick={handleSave}>保存</Button>
        </div>
      </div>
      
      <div className="editor-content">
        {renderEditor()}
      </div>
      
      {validationErrors.length > 0 && (
        <ValidationPanel errors={validationErrors} />
      )}
    </div>
  );
};
```

### 2.3 状态管理设计

#### 2.3.1 Redux Store结构
```typescript
// store/slices/filesSlice.ts
interface FilesState {
  files: PersonaFile[];
  currentFile: PersonaFile | null;
  selectedFiles: string[];
  loading: boolean;
  error: string | null;
  lastUpdated: string | null;
}

const initialState: FilesState = {
  files: [],
  currentFile: null,
  selectedFiles: [],
  loading: false,
  error: null,
  lastUpdated: null
};

const filesSlice = createSlice({
  name: 'files',
  initialState,
  reducers: {
    setFiles: (state, action: PayloadAction<PersonaFile[]>) => {
      state.files = action.payload;
      state.lastUpdated = new Date().toISOString();
    },
    setCurrentFile: (state, action: PayloadAction<PersonaFile>) => {
      state.currentFile = action.payload;
    },
    updateFile: (state, action: PayloadAction<PersonaFile>) => {
      const index = state.files.findIndex(f => f.path === action.payload.path);
      if (index !== -1) {
        state.files[index] = action.payload;
      }
    },
    deleteFile: (state, action: PayloadAction<string>) => {
      state.files = state.files.filter(f => f.path !== action.payload);
      if (state.currentFile?.path === action.payload) {
        state.currentFile = null;
      }
    }
  }
});

// 异步Thunk
export const fetchFiles = createAsyncThunk(
  'files/fetchFiles',
  async (directory?: string) => {
    const response = await personaApi.listFiles(directory);
    return response.data.files;
  }
);
```

#### 2.3.2 编辑器状态管理
```typescript
// store/slices/editorSlice.ts
interface EditorState {
  content: PersonaContent;
  originalContent: PersonaContent;
  modified: boolean;
  format: FileFormat;
  mode: EditorMode;
  validation: ValidationResult[];
  autoSave: boolean;
  lastSave: string | null;
}

const editorSlice = createSlice({
  name: 'editor',
  initialState,
  reducers: {
    setContent: (state, action: PayloadAction<PersonaContent>) => {
      state.content = action.payload;
      state.modified = !deepEqual(state.content, state.originalContent);
    },
    resetContent: (state) => {
      state.content = state.originalContent;
      state.modified = false;
    },
    saveContent: (state) => {
      state.originalContent = state.content;
      state.modified = false;
      state.lastSave = new Date().toISOString();
    }
  }
});
```

### 2.4 编辑器集成

#### 2.4.1 JSON编辑器配置
```typescript
// utils/editorConfig.ts
export const jsonEditorConfig = {
  mode: 'application/json',
  theme: 'material-darker',
  lineNumbers: true,
  lineWrapping: false,
  indentUnit: 2,
  tabSize: 2,
  indentWithTabs: false,
  electricChars: true,
  autoCloseBrackets: true,
  matchBrackets: true,
  styleActiveLine: true,
  showTrailingSpace: true,
  foldGutter: true,
  gutters: ['CodeMirror-linenumbers', 'CodeMirror-foldgutter'],
  extraKeys: {
    'Ctrl-Space': 'autocomplete',
    'Ctrl-S': saveFile,
    'Tab': 'indentMore',
    'Shift-Tab': 'indentLess'
  }
};

// JSON Schema验证
export const personaJsonSchema = {
  $schema: 'http://json-schema.org/draft-07/schema#',
  type: 'object',
  properties: {
    name: { type: 'string', minLength: 1 },
    personality: {
      type: 'object',
      properties: {
        tone: { type: 'string' },
        style: { type: 'string' },
        formality: { enum: ['高', '适中', '低'] },
        empathy_level: { enum: ['高', '中', '低'] }
      },
      required: ['tone', 'style']
    }
    // ... 其他字段定义
  },
  required: ['name']
};
```

#### 2.4.2 Markdown编辑器配置
```typescript
export const markdownEditorConfig = {
  mode: 'markdown',
  theme: 'material-darker',
  lineNumbers: true,
  lineWrapping: true,
  extraKeys: {
    'Ctrl-B': 'toggleBold',
    'Ctrl-I': 'toggleItalic',
    'Ctrl-K': 'insertLink',
    'Ctrl-Alt-I': 'insertImage',
    'Ctrl-Alt-C': 'insertCode',
    'Ctrl-Q': 'toggleBlockquote',
    'Ctrl-L': 'toggleOrderedList',
    'Ctrl-Alt-L': 'toggleUnorderedList',
    'Ctrl-Alt-H': 'toggleHeading',
    'Ctrl-S': saveFile
  },
  addons: [
    'autorefresh',
    'continuelist',
    'markselection',
    'foldcode',
    'foldgutter',
    'matchbrackets',
    'closebrackets',
    'searchcursor',
    'match-highlighter',
    'comment',
    'dialog',
    'search',
    'fullscreen'
  ]
};
```

## 3. 后端实现方案

### 3.1 项目结构
```
src/
├── web/
│   ├── __init__.py
│   ├── app.py                  # Flask应用主文件
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── persona_routes.py   # 人设管理路由
│   │   ├── file_routes.py      # 文件操作路由
│   │   └── conversion_routes.py # 格式转换路由
│   ├── services/
│   │   ├── __init__.py
│   │   ├── persona_service.py  # 人设业务逻辑
│   │   ├── file_service.py     # 文件服务
│   │   └── conversion_service.py # 转换服务
│   ├── models/
│   │   ├── __init__.py
│   │   ├── persona.py          # 人设数据模型
│   │   └── file.py             # 文件模型
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── persona_schema.py   # 数据验证模式
│   │   └── api_schema.py       # API响应模式
│   └── utils/
│       ├── __init__.py
│       ├── file_utils.py       # 文件工具
│       ├── validation.py       # 验证工具
│       └── cache.py            # 缓存工具
```

### 3.2 核心服务实现

#### 3.2.1 PersonaService
```python
# services/persona_service.py
import json
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import redis
import pickle

class PersonaService:
    def __init__(self, config_dir: Path):
        self.config_dir = config_dir
        self.personas_dir = config_dir / "personas"
        self.cache = RedisCache()
        
    def list_files(self, directory: str = "", 
                   format_filter: Optional[str] = None,
                   search_query: Optional[str] = None) -> List[Dict]:
        """列出人设文件"""
        cache_key = f"files:{directory}:{format_filter}:{search_query}"
        cached = self.cache.get(cache_key)
        if cached:
            return cached
            
        target_dir = self.personas_dir / directory
        if not target_dir.exists():
            return []
            
        files = []
        for ext in ('*.json', '*.md'):
            if format_filter and ext != f"*.{format_filter}":
                continue
                
            for file_path in target_dir.glob(ext):
                if self._matches_search(file_path, search_query):
                    files.append(self._create_file_info(file_path))
        
        # 按修改时间排序
        files.sort(key=lambda x: x['modified'], reverse=True)
        
        self.cache.set(cache_key, files, ttl=30)
        return files
    
    def read_file(self, filepath: str, parse_metadata: bool = True) -> Dict:
        """读取文件内容"""
        path = self.config_dir / filepath
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")
        
        # 根据格式解析文件
        if path.suffix == '.json':
            return self._read_json_file(path, parse_metadata)
        elif path.suffix == '.md':
            return self._read_markdown_file(path, parse_metadata)
        else:
            raise ValueError(f"不支持的格式: {path.suffix}")
    
    def save_file(self, filepath: str, content: Dict, 
                  format: str, options: Dict = None) -> Dict:
        """保存文件"""
        if options is None:
            options = {}
            
        path = self.config_dir / filepath
        
        # 验证文件路径安全性
        self._validate_filepath(path)
        
        # 创建备份
        if options.get('backup', True) and path.exists():
            self._create_backup(path)
        
        # 根据格式保存
        if format == 'json':
            self._save_json_file(path, content)
        elif format == 'markdown':
            self._save_markdown_file(path, content)
        else:
            raise ValueError(f"不支持的格式: {format}")
        
