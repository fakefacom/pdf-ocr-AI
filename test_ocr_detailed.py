#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
详细测试OCR处理功能，重点检查文本提取逻辑
"""

import os
import json
import time
import requests
import sys
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from src.ocr.ocr_processor import OCRProcessor

class OCRDebugger:
    """OCR调试工具类"""
    
    def __init__(self, base_url="http://127.0.0.1:1224", test_file=None):
        self.base_url = base_url
        self.test_file = test_file
        self.ocr_processor = OCRProcessor(base_url)
        
    def check_server_connection(self):
        """检查OCR服务器连接状态"""
        print("\n=== 检查OCR服务器连接 ===")
        try:
            # 检查根路径
            response = requests.get(self.base_url, timeout=5)
            print(f"根路径响应状态码: {response.status_code}")
            print(f"根路径响应内容: {response.text[:100]}..." if len(response.text) > 100 else response.text)
            
            # 检查API端点
            endpoints = ["/api/ocr", "/ocr"]
            for endpoint in endpoints:
                try:
                    head_response = requests.head(f"{self.base_url}{endpoint}", timeout=3)
                    print(f"{endpoint} HEAD请求状态码: {head_response.status_code}")
                    print(f"允许的方法: {head_response.headers.get('Allow', '未指定')}")
                except Exception as e:
                    print(f"{endpoint} HEAD请求失败: {e}")
            
            return True
        except Exception as e:
            print(f"服务器连接失败: {e}")
            return False
    
    def test_ocr_direct(self, file_path):
        """直接测试OCR API调用，不通过OCRProcessor"""
        print(f"\n=== 直接测试OCR API调用 ({file_path}) ===")
        
        if not os.path.exists(file_path):
            print(f"错误: 文件不存在: {file_path}")
            return None
        
        try:
            # 准备文件和参数
            with open(file_path, 'rb') as f:
                files = {'file': (os.path.basename(file_path), f, 'application/pdf')}
                # 尝试不同的选项参数
                options_list = [
                    # 原始选项
                    {'options': {'data.format': 'text'}},
                    # 尝试简化的选项
                    {'options': {'format': 'text'}},
                    # 尝试无选项
                    {}
                ]
                
                for i, options in enumerate(options_list):
                    print(f"\n尝试选项组合 {i+1}: {options}")
                    start_time = time.time()
                    response = requests.post(
                        f"{self.base_url}/api/ocr",
                        files=files,
                        data=options,
                        timeout=30
                    )
                    end_time = time.time()
                    
                    print(f"请求耗时: {end_time - start_time:.2f}秒")
                    print(f"响应状态码: {response.status_code}")
                    print(f"响应内容类型: {type(response.text)}")
                    print(f"响应内容长度: {len(response.text)} 字符")
                    
                    # 保存响应到文件
                    with open(f'ocr_response_direct_{i+1}.json', 'w', encoding='utf-8') as f:
                        f.write(response.text)
                    print(f"响应已保存到: ocr_response_direct_{i+1}.json")
                    
                    # 尝试解析JSON
                    try:
                        data = response.json()
                        print(f"响应JSON结构: {json.dumps(list(data.keys()), indent=2)}")
                        # 递归检查所有可能的文本字段
                        self._check_text_fields(data)
                    except json.JSONDecodeError:
                        print("警告: 响应不是有效的JSON格式")
                        print(f"响应前200字符: {response.text[:200]}...")
                
                return response.text
                
        except Exception as e:
            print(f"直接OCR测试失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _check_text_fields(self, data, prefix=""):
        """递归检查数据中所有可能包含文本的字段"""
        if isinstance(data, dict):
            for key, value in data.items():
                full_key = f"{prefix}.{key}" if prefix else key
                
                # 检查是否可能包含文本的键名
                text_keywords = ['text', 'content', 'data', 'result', 'ocr', 'output']
                if any(keyword in key.lower() for keyword in text_keywords):
                    print(f"发现潜在文本字段: {full_key}")
                    print(f"  类型: {type(value)}")
                    if isinstance(value, str):
                        preview = value[:100] + "..." if len(value) > 100 else value
                        print(f"  预览: {preview}")
                    elif isinstance(value, (dict, list)):
                        print(f"  包含子元素: {len(value) if isinstance(value, list) else len(value.keys())}")
                
                # 递归检查
                self._check_text_fields(value, full_key)
        elif isinstance(data, list):
            for i, item in enumerate(data):
                self._check_text_fields(item, f"{prefix}[{i}]")
    
    def test_ocr_processor(self, file_path):
        """测试OCRProcessor类的功能"""
        print(f"\n=== 测试OCRProcessor类 ({file_path}) ===")
        
        # 修改OCRProcessor的extract_text_from_result方法，添加调试输出
        original_extract = self.ocr_processor.extract_text_from_result
        
        def debug_extract(ocr_result):
            print("\nOCR结果完整结构:")
            print(json.dumps(ocr_result, ensure_ascii=False, indent=2)[:1000] + "..." if len(json.dumps(ocr_result)) > 1000 else json.dumps(ocr_result, ensure_ascii=False, indent=2))
            
            # 尝试多种路径提取文本
            text_candidates = []
            
            # 路径1: 原始路径 data.text
            if isinstance(ocr_result, dict):
                if 'data' in ocr_result and isinstance(ocr_result['data'], dict):
                    if 'text' in ocr_result['data']:
                        text_candidates.append(("data.text", ocr_result['data']['text']))
                
                # 路径2: 直接text字段
                if 'text' in ocr_result:
                    text_candidates.append(("text", ocr_result['text']))
                
                # 路径3: content字段
                if 'content' in ocr_result:
                    text_candidates.append(("content", ocr_result['content']))
                
                # 路径4: result字段
                if 'result' in ocr_result:
                    if isinstance(ocr_result['result'], dict) and 'text' in ocr_result['result']:
                        text_candidates.append(("result.text", ocr_result['result']['text']))
                
                # 路径5: pages数组
                if 'pages' in ocr_result and isinstance(ocr_result['pages'], list):
                    page_texts = []
                    for i, page in enumerate(ocr_result['pages']):
                        if isinstance(page, dict):
                            if 'text' in page:
                                page_texts.append(page['text'])
                            elif 'content' in page:
                                page_texts.append(page['content'])
                            elif 'lines' in page and isinstance(page['lines'], list):
                                for line in page['lines']:
                                    if isinstance(line, dict) and 'text' in line:
                                        page_texts.append(line['text'])
                    if page_texts:
                        combined_text = "\n".join(page_texts)
                        text_candidates.append(("pages (组合)", combined_text))
            
            # 打印所有找到的文本候选
            print("\n找到的文本候选:")
            for path, text in text_candidates:
                text_type = type(text)
                text_preview = str(text)[:100] + "..." if len(str(text)) > 100 else str(text)
                print(f"  {path}: 类型={text_type}, 预览='{text_preview}'")
            
            # 调用原始方法
            try:
                return original_extract(ocr_result)
            except Exception as e:
                print(f"原始提取方法出错: {e}")
                return None
        
        # 替换方法
        self.ocr_processor.extract_text_from_result = debug_extract
        
        # 执行OCR
        try:
            start_time = time.time()
            ocr_result = self.ocr_processor.ocr_file(file_path)
            end_time = time.time()
            
            print(f"\nOCR处理耗时: {end_time - start_time:.2f}秒")
            print(f"OCR结果类型: {type(ocr_result)}")
            
            if ocr_result:
                # 保存完整结果
                with open('ocr_processor_result.json', 'w', encoding='utf-8') as f:
                    json.dump(ocr_result, f, ensure_ascii=False, indent=2)
                print("OCR处理器结果已保存到: ocr_processor_result.json")
                
                # 尝试提取文本
                extracted_text = self.ocr_processor.extract_text_from_result(ocr_result)
                print(f"\n最终提取的文本:")
                if extracted_text:
                    print(f"  长度: {len(extracted_text)} 字符")
                    print(f"  预览: {extracted_text[:200]}..." if len(extracted_text) > 200 else extracted_text)
                else:
                    print("  未提取到文本")
            else:
                print("OCR处理失败，返回None")
                
        except Exception as e:
            print(f"OCRProcessor测试失败: {e}")
            import traceback
            traceback.print_exc()
        finally:
            # 恢复原始方法
            self.ocr_processor.extract_text_from_result = original_extract
    
    def run_full_test(self):
        """运行完整测试"""
        print("===== OCR详细调试测试 =====")
        
        # 检查连接
        if not self.check_server_connection():
            print("\n❌ 服务器连接失败，请确保Umi-OCR服务正在运行")
            return
        
        # 检查测试文件
        if not self.test_file or not os.path.exists(self.test_file):
            print("\n❌ 请提供有效的PDF测试文件")
            # 尝试查找当前目录下的PDF文件
            pdf_files = list(Path('.').glob('*.pdf'))
            if pdf_files:
                self.test_file = str(pdf_files[0])
                print(f"\n发现PDF文件: {self.test_file}")
            else:
                return
        
        # 运行测试
        print(f"\n使用测试文件: {self.test_file}")
        self.test_ocr_direct(self.test_file)
        self.test_ocr_processor(self.test_file)
        
        print("\n===== 测试完成 =====")

if __name__ == "__main__":
    # 获取命令行参数
    test_file = sys.argv[1] if len(sys.argv) > 1 else None
    
    debugger = OCRDebugger(test_file=test_file)
    debugger.run_full_test()
