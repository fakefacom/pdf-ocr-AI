import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

print("===== 开始测试核心模块 =====")

# 测试数据库模块
print("\n1. 测试数据库模块初始化...")
try:
    from src.database.db_manager import DatabaseManager
    # 初始化数据库
    db_manager = DatabaseManager()
    # 创建表
    db_manager.create_tables()
    print("✓ 数据库初始化成功，表结构创建完成")
except Exception as e:
    print(f"✗ 数据库初始化失败: {e}")

# 测试配置管理模块
print("\n2. 测试配置管理模块...")
try:
    from src.config.config_manager import ConfigManager
    config_manager = ConfigManager()
    # 获取默认配置
    config = config_manager.get_config()
    print(f"✓ 配置加载成功，配置项数量: {len(config)}")
    # 打印部分配置信息
    print(f"   OCR服务地址: {config['ocr']['base_url']}")
    print(f"   数据库路径: {config['database']['path']}")
except Exception as e:
    print(f"✗ 配置管理失败: {e}")

# 测试文件工具模块
print("\n3. 测试文件工具模块...")
try:
    from src.utils.file_utils import get_pdf_files, ensure_directory
    # 测试目录创建功能
    test_dir = os.path.join(os.getcwd(), "test_output")
    ensure_directory(test_dir)
    print(f"✓ 文件工具测试成功，测试目录创建完成: {test_dir}")
except Exception as e:
    print(f"✗ 文件工具测试失败: {e}")

print("\n===== 模块测试完成 =====")
