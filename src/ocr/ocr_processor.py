import requests
import json
import os
import time
from typing import Dict, List, Optional

class OCRProcessor:
    def __init__(self, base_url: str = "http://127.0.0.1:1224"):
        """
        初始化OCR处理器
        
        Args:
            base_url: Umi-OCR服务的基础URL
        """
        self.base_url = base_url
        # 根据Umi-OCR v2.1.5的实际情况设置端点
        self.ocr_endpoint = f"{base_url}/api/ocr"
        self.status_endpoint = f"{base_url}/"
    
    def check_connection(self) -> bool:
        """
        检查与Umi-OCR服务的连接状态
        
        Returns:
            bool: 连接是否成功
        """
        try:
            response = requests.get(self.status_endpoint, timeout=5)
            # 检查状态码和响应内容是否包含Umi-OCR标识
            is_success = response.status_code == 200 and "Umi-OCR" in response.text
            if not is_success:
                print(f"Umi-OCR连接检查返回非预期结果: 状态码={response.status_code}, 内容={response.text}")
            return is_success
        except Exception as e:
            print(f"Umi-OCR连接检查失败: {e}")
            return False
    
    def ocr_file(self, file_path: str) -> Optional[Dict]:
        """
        对单个文件进行OCR处理
        
        Args:
            file_path: 文件路径
            
        Returns:
            Dict: OCR结果，包含识别文本等信息；如果失败返回None
        """
        if not os.path.exists(file_path):
            print(f"文件不存在: {file_path}")
            return None
        
        # 检查连接
        if not self.check_connection():
            print("Umi-OCR服务未连接或不可用")
            return None
        
        try:
            # 准备请求参数
            files = {"file": open(file_path, "rb")}
            data = {"options": json.dumps({"data.format": "text"})}
            
            # 发送请求
            response = requests.post(
                self.ocr_endpoint,
                files=files,
                data=data,
                timeout=120  # 设置较长的超时时间，因为OCR可能耗时
            )
            
            # 确保文件被关闭
            files["file"].close()
            
            if response.status_code == 200:
                result = response.json()
                return result
            else:
                print(f"OCR请求失败，状态码: {response.status_code}, 响应: {response.text}")
                return None
        except Exception as e:
            print(f"OCR处理过程中出错: {e}")
            return None
    
    def batch_ocr_files(self, file_paths: List[str]) -> Dict[str, Dict]:
        """
        批量处理多个文件
        
        Args:
            file_paths: 文件路径列表
            
        Returns:
            Dict: 文件名到OCR结果的映射
        """
        results = {}
        total_files = len(file_paths)
        
        for index, file_path in enumerate(file_paths):
            print(f"处理文件 {index + 1}/{total_files}: {os.path.basename(file_path)}")
            
            # 检查文件是否为PDF
            if not file_path.lower().endswith('.pdf'):
                print(f"跳过非PDF文件: {file_path}")
                results[os.path.basename(file_path)] = {"error": "非PDF文件"}
                continue
            
            result = self.ocr_file(file_path)
            if result:
                results[os.path.basename(file_path)] = result
            else:
                results[os.path.basename(file_path)] = {"error": "OCR处理失败"}
            
            # 避免请求过于频繁
            if index < total_files - 1:
                time.sleep(1)
        
        return results
    
    def extract_text_from_result(self, ocr_result: Dict) -> Optional[str]:
        """
        从OCR结果中提取文本内容，支持多种响应格式
        
        Args:
            ocr_result: OCR处理结果
            
        Returns:
            str: 提取的文本；如果没有文本返回None
        """
        print(f"\n🔍 开始提取OCR文本，结果类型: {type(ocr_result)}")
        
        # 打印OCR结果的所有键和基本结构
        if isinstance(ocr_result, dict):
            print(f"📊 OCR结果键值: {list(ocr_result.keys())}")
            # 检查每个键的值类型
            for key, value in ocr_result.items():
                value_type = type(value)
                value_size = len(str(value)) if isinstance(value, (str, list, dict)) else "N/A"
                print(f"  └── {key}: {value_type.__name__} (长度/大小: {value_size})")
        else:
            print(f"⚠️ OCR结果不是字典类型: {type(ocr_result)}")
            return str(ocr_result) if ocr_result else None
        
        # 定义多种文本提取路径和优先级
        extraction_strategies = [
            # 1. 直接text字段（可能是Umi-OCR v2.1.5的格式）
            {"name": "直接text字段", "path": lambda x: x.get('text')},
            # 2. data.text路径（原始代码使用）
            {"name": "data.text路径", "path": lambda x: x.get('data', {}).get('text')},
            # 3. content字段
            {"name": "content字段", "path": lambda x: x.get('content')},
            # 4. result.text路径
            {"name": "result.text路径", "path": lambda x: x.get('result', {}).get('text')},
            # 5. pages数组提取
            {"name": "pages数组", "path": lambda x: self._extract_from_pages(x.get('pages', []))},
            # 6. lines数组提取
            {"name": "lines数组", "path": lambda x: self._extract_from_lines(x.get('lines', []))},
            # 7. ocrResult字段
            {"name": "ocrResult字段", "path": lambda x: x.get('ocrResult')},
            # 8. 尝试从response或result字段中的data提取
            {"name": "response.data路径", "path": lambda x: x.get('response', {}).get('data')},
        ]
        
        # 尝试每种提取策略
        for strategy in extraction_strategies:
            try:
                text = strategy["path"](ocr_result)
                if text:
                    # 处理不同类型的结果
                    if isinstance(text, str):
                        print(f"✅ 成功从'{strategy['name']}'提取文本，长度: {len(text)} 字符")
                        # 预览前100个字符
                        preview = text[:100] + "..." if len(text) > 100 else text
                        print(f"   文本预览: {preview}")
                        return text
                    elif isinstance(text, (dict, list)):
                        print(f"⚠️ 从'{strategy['name']}'提取到非字符串类型: {type(text)}")
                        # 递归处理字典或列表
                        if isinstance(text, dict):
                            # 递归搜索字典中的文本
                            recursive_text = self._search_text_in_dict(text)
                            if recursive_text:
                                print(f"✅ 递归搜索找到文本，长度: {len(recursive_text)} 字符")
                                return recursive_text
                        elif isinstance(text, list):
                            # 尝试合并列表内容
                            merged_text = "\n".join(str(item) for item in text if item)
                            if merged_text:
                                print(f"✅ 合并列表内容得到文本，长度: {len(merged_text)} 字符")
                                return merged_text
            except Exception as e:
                print(f"❌ 从'{strategy['name']}'提取文本时出错: {e}")
                import traceback
                traceback.print_exc()
        
        # 所有策略失败，保存完整响应到文件用于分析
        print("❌ 所有文本提取策略都失败了")
        try:
            import json
            # 保存完整响应
            with open('ocr_response_debug_full.json', 'w', encoding='utf-8') as f:
                json.dump(ocr_result, f, ensure_ascii=False, indent=2)
            print("💾 OCR完整响应已保存到: ocr_response_debug_full.json")
            
            # 打印部分响应用于调试
            preview = json.dumps(ocr_result, ensure_ascii=False, indent=2)[:1000] + "..." if len(json.dumps(ocr_result)) > 1000 else json.dumps(ocr_result, ensure_ascii=False, indent=2)
            print(f"📋 OCR响应预览: {preview}")
        except Exception as e:
            print(f"❌ 无法保存或打印OCR响应: {e}")
        
        # 最后尝试从整个响应中提取任何字符串内容
        print("🔄 尝试最后的全局文本提取...")
        all_texts = []
        self._extract_all_strings(ocr_result, all_texts)
        
        if all_texts:
            combined_text = "\n\n".join(all_texts)
            print(f"✅ 全局文本提取找到内容，长度: {len(combined_text)} 字符")
            return combined_text
        
        print("❌ 无法从OCR结果中提取任何文本")
        return None
    
    def _extract_from_pages(self, pages: List) -> Optional[str]:
        """从pages数组提取文本"""
        if not pages or not isinstance(pages, list):
            return None
        
        print(f"📄 从{len(pages)}个页面中提取文本")
        texts = []
        
        for i, page in enumerate(pages):
            page_texts = []
            if isinstance(page, dict):
                # 尝试多种页面文本提取方式
                if 'text' in page:
                    page_texts.append(page['text'])
                    print(f"   页面{i+1}: 直接找到text字段")
                elif 'content' in page:
                    page_texts.append(page['content'])
                    print(f"   页面{i+1}: 从content字段提取")
                elif 'blocks' in page and isinstance(page['blocks'], list):
                    # 尝试从blocks提取
                    for block in page['blocks']:
                        if isinstance(block, dict):
                            if 'text' in block:
                                page_texts.append(block['text'])
                            elif 'lines' in block and isinstance(block['lines'], list):
                                for line in block['lines']:
                                    if isinstance(line, dict) and 'text' in line:
                                        page_texts.append(line['text'])
                    print(f"   页面{i+1}: 从blocks提取了{len(page_texts)}段文本")
                elif 'lines' in page and isinstance(page['lines'], list):
                    # 尝试从lines数组提取
                    line_texts = [line.get('text', '') for line in page['lines'] if isinstance(line, dict)]
                    page_texts.extend(line_texts)
                    print(f"   页面{i+1}: 从lines提取了{len(line_texts)}行文本")
                elif 'paragraphs' in page and isinstance(page['paragraphs'], list):
                    # 尝试从paragraphs提取
                    para_texts = [p.get('text', '') for p in page['paragraphs'] if isinstance(p, dict)]
                    page_texts.extend(para_texts)
                    print(f"   页面{i+1}: 从paragraphs提取了{len(para_texts)}段文本")
            
            if page_texts:
                combined_page_text = "\n".join(page_texts)
                texts.append(f"[页面 {i+1}]\n{combined_page_text}")
        
        result = "\n\n".join(texts) if texts else None
        if result:
            print(f"   总共提取了{len(texts)}页文本")
        return result
    
    def _extract_from_lines(self, lines: List) -> Optional[str]:
        """从lines数组提取文本"""
        if not lines or not isinstance(lines, list):
            return None
        
        print(f"📝 从{len(lines)}行中提取文本")
        texts = []
        
        for i, line in enumerate(lines):
            if isinstance(line, dict):
                if 'text' in line:
                    texts.append(line['text'])
                    # 每10行打印一次进度
                    if (i + 1) % 10 == 0 or i == len(lines) - 1:
                        print(f"   已处理{i+1}/{len(lines)}行")
                elif 'content' in line:
                    texts.append(line['content'])
                elif 'words' in line and isinstance(line['words'], list):
                    # 尝试从words数组提取
                    word_texts = [word.get('text', '') for word in line['words'] if isinstance(word, dict)]
                    if word_texts:
                        texts.append(" ".join(word_texts))
            elif isinstance(line, str):
                texts.append(line)
        
        result = "\n".join(texts) if texts else None
        if result:
            print(f"   成功提取了{len(texts)}行文本")
        return result
    
    def _search_text_in_dict(self, data: Dict) -> Optional[str]:
        """递归搜索字典中的文本内容"""
        texts = []
        self._extract_all_strings(data, texts)
        return "\n".join(texts) if texts else None
    
    def _extract_all_strings(self, data, texts: List[str]):
        """递归提取所有字符串内容"""
        if isinstance(data, dict):
            for key, value in data.items():
                # 优先考虑可能包含文本的键
                text_keywords = ['text', 'content', 'ocr', 'result', 'data']
                if any(keyword in key.lower() for keyword in text_keywords) and isinstance(value, str):
                    # 只添加非空且长度合理的字符串
                    if value.strip() and len(value.strip()) > 2:
                        texts.append(value.strip())
                else:
                    # 继续递归
                    self._extract_all_strings(value, texts)
        elif isinstance(data, list):
            for item in data:
                self._extract_all_strings(item, texts)
        elif isinstance(data, str):
            # 添加独立的字符串（长度合理）
            if data.strip() and len(data.strip()) > 5:
                texts.append(data.strip())

# 简单的测试函数
if __name__ == "__main__":
    processor = OCRProcessor()
    
    # 检查连接
    if processor.check_connection():
        print("Umi-OCR服务连接成功")
    else:
        print("Umi-OCR服务连接失败，请确保服务已启动")
