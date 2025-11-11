# 法律文件PDF-OCR-AI入库本地应用

本应用是一个用于批量处理法律PDF文件的工具，通过OCR技术提取文本内容，结合AI分析生成结构化案件信息，并将其存储到本地数据库中。同时，应用还支持生成JSON和Word格式的案件报告文件。

## 功能特点

1. **批量PDF文件处理**：支持选择文件夹，批量处理其中的所有PDF文件
2. **OCR文本识别**：通过连接本地Umi-OCR服务，对PDF文件进行文本识别
3. **AI智能分析**：使用DeepSeek API对OCR识别的文本进行分析，提取结构化案件信息
4. **数据库存储**：将结构化案件信息存储到SQLite数据库中，支持案件的增删改查
5. **多种格式导出**：自动生成JSON和Word格式的案件报告
6. **系统设置**：支持配置API密钥、OCR服务地址等参数

## 技术栈

- **图形界面**：PyQt5
- **OCR服务**：Umi-OCR（本地HTTP服务）
- **AI分析**：DeepSeek API
- **数据库**：SQLite
- **文件处理**：python-docx（Word文件生成）

## 安装说明

### 1. 安装Python

本应用需要Python 3.7或更高版本。请先安装Python，并确保已将Python添加到系统环境变量中。

### 2. 安装Umi-OCR

1. 下载并安装Umi-OCR（https://github.com/hiroi-sora/Umi-OCR）
2. 启动Umi-OCR，并确保HTTP服务已启用，默认端口为1224

### 3. 安装Python依赖

在项目目录下，执行以下命令安装所需的Python库：

```bash
pip install -r requirements.txt
```

## 配置说明

### 首次运行

1. 启动应用后，点击菜单栏的「设置」->「系统设置」
2. 在「AI设置」标签页中，输入DeepSeek API密钥
3. 在「OCR设置」标签页中，确认Umi-OCR服务地址（默认为http://127.0.0.1:1224）
4. 点击「测试连接」按钮，确保与AI服务和OCR服务的连接正常
5. 点击「保存」按钮保存设置

## 使用说明

### 批量入库

1. 在「批量入库」标签页中，点击「浏览...」按钮选择包含PDF文件的文件夹
2. 选择文件夹后，应用将自动列出文件夹中的所有PDF文件
3. 点击「批量OCR处理」按钮，应用将调用Umi-OCR服务对所有PDF文件进行文本识别
4. OCR处理完成后，点击「AI分析」按钮，应用将调用DeepSeek API对识别的文本进行分析
5. AI分析完成后，点击「一键入库」按钮，应用将：
   - 将结构化的案件信息存储到数据库中
   - 在原文件夹中生成JSON格式的案件信息文件
   - 在原文件夹中生成Word格式的案件报告

### 案件管理

1. 在「案件管理」标签页中，可以查看已入库的所有案件
2. 使用搜索框可以搜索特定案件
3. 可以选择案件进行编辑、删除或查看详情操作

## 数据库结构

应用使用SQLite数据库，主要包含以下表：

### 案件表 (cases)
- id: 案件ID
- case_name: 案件名称
- case_type: 案由
- litigation_request: 诉讼请求
- evidence_facts: 证据事实
- facts_reasons: 事实理由
- jurisdiction_court: 管辖法院
- dispute_focus: 争议焦点
- created_at: 创建时间
- updated_at: 更新时间

### 当事人表 (parties)
- id: 当事人ID
- case_id: 关联的案件ID
- party_type: 当事人类型（原告、被告、第三人）
- name: 姓名
- gender: 性别
- age: 年龄
- id_card: 身份证号
- address: 地址
- contact_info: 联系方式

### 证据表 (evidences)
- id: 证据ID
- case_id: 关联的案件ID
- evidence_name: 证据名称
- evidence_path: 证据文件路径
- prove_object: 证明对象
- created_at: 创建时间

### 诉讼文件表 (litigation_documents)
- id: 文件ID
- case_id: 关联的案件ID
- document_type: 文件类型
- document_path: 文件路径
- created_at: 创建时间

## 注意事项

1. 确保Umi-OCR服务已启动并运行在正确的地址和端口
2. 确保已正确配置DeepSeek API密钥
3. OCR和AI处理可能需要较长时间，取决于文件数量和大小
4. 处理过程中请勿关闭应用程序
5. 如有问题，请查看应用程序中的错误提示信息

## 常见问题

### Q: 无法连接到Umi-OCR服务？
A: 请确保Umi-OCR已启动，并检查HTTP服务是否已启用，默认端口为1224。

### Q: DeepSeek API连接失败？
A: 请检查API密钥是否正确，并确保网络连接正常。

### Q: 生成的案件信息不准确？
A: OCR和AI分析的准确性受原始PDF文件质量的影响。请确保PDF文件清晰可读，必要时可以手动编辑生成的案件信息。

## 许可证

[MIT License](LICENSE)
