import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

print("测试修复后的OCR处理器连接...")

# 导入修复后的OCR处理器
from src.ocr.ocr_processor import OCRProcessor

try:
    # 初始化OCR处理器
    ocr_processor = OCRProcessor()
    
    # 测试连接检查
    print("\n检查连接状态...")
    if ocr_processor.check_connection():
        print("✓ Umi-OCR服务连接成功！")
    else:
        print("✗ Umi-OCR服务连接失败！")
    
    print("\n当前OCR配置:")
    print(f"  基础URL: {ocr_processor.base_url}")
    print(f"  OCR端点: {ocr_processor.ocr_endpoint}")
    print(f"  状态端点: {ocr_processor.status_endpoint}")
    
    print("\n测试完成！")
    
except Exception as e:
    print(f"测试过程中发生错误: {e}")
