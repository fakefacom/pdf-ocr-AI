import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

print("=== 测试OCR文件处理功能 ===")

# 导入OCR处理器
from src.ocr.ocr_processor import OCRProcessor

# 获取命令行参数中的文件路径
if len(sys.argv) > 1:
    test_file = sys.argv[1]
else:
    # 如果没有提供文件，提示用户选择一个PDF文件
    print("请提供一个PDF文件进行测试，例如:")
    print("  python test_ocr_with_file.py 你的文件.pdf")
    sys.exit(1)

# 检查文件是否存在
if not os.path.exists(test_file):
    print(f"错误: 文件 '{test_file}' 不存在")
    sys.exit(1)

# 检查文件是否为PDF
if not test_file.lower().endswith('.pdf'):
    print(f"警告: 文件 '{test_file}' 可能不是PDF文件，OCR可能会失败")

print(f"\n将处理文件: {test_file}")
print(f"文件大小: {os.path.getsize(test_file)} 字节")

try:
    # 初始化OCR处理器
    ocr_processor = OCRProcessor()
    
    # 测试连接
    print("\n1. 检查连接状态...")
    if not ocr_processor.check_connection():
        print("✗ Umi-OCR服务连接失败，无法继续测试")
        sys.exit(1)
    else:
        print("✓ Umi-OCR服务连接成功")
    
    # 执行OCR处理
    print("\n2. 开始OCR处理...")
    print(f"使用端点: {ocr_processor.ocr_endpoint}")
    print("请稍候，OCR处理可能需要一些时间...")
    
    import time
    start_time = time.time()
    
    # 尝试执行OCR
    result = ocr_processor.ocr_file(test_file)
    
    end_time = time.time()
    print(f"处理耗时: {end_time - start_time:.2f} 秒")
    
    # 分析结果
    if result:
        print("\n3. OCR处理成功!")
        print(f"返回结果类型: {type(result)}")
        print(f"返回结果包含的键: {list(result.keys())}")
        
        # 尝试提取文本
        text = ocr_processor.extract_text_from_result(result)
        print(f"\n4. 提取的文本:")
        if text:
            print(f"文本长度: {len(text)} 字符")
            print(f"文本内容预览 (前200字符):")
            print("="*50)
            print(text[:200] + ("..." if len(text) > 200 else ""))
            print("="*50)
        else:
            print("警告: 无法从结果中提取文本")
            print("完整结果:")
            import json
            print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("✗ OCR处理失败")
        print("可能的原因:")
        print("  1. Umi-OCR服务配置不正确")
        print("  2. 文件格式不被支持")
        print("  3. API端点参数不匹配")
        print("  4. 服务需要额外的认证或配置")
    
except Exception as e:
    print(f"测试过程中发生错误: {e}")
    import traceback
    traceback.print_exc()

print("\n测试完成！")
