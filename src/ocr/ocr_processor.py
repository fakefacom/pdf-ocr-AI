import requests
import json
import os
import time
import zipfile
import io
from typing import Dict, List, Optional, Tuple

class OCRProcessor:
    def __init__(self, base_url: str = "http://127.0.0.1:1224"):
        """
        初始化OCR处理器
        
        Args:
            base_url: Umi-OCR服务的基础URL
        """
        self.base_url = base_url
        # 根据Umi-OCR v2.1.5的实际情况设置端点 - 尝试多种可能的端点
        self.ocr_endpoints = [
            f"{base_url}/api/ocr",
            f"{base_url}/ocr",
            f"{base_url}/api/recognize",
            f"{base_url}/recognize",
            f"{base_url}/parse"
        ]
        self.status_endpoint = f"{base_url}/"
        # 当前使用的OCR端点
        self.current_ocr_endpoint = self.ocr_endpoints[0]
        # PDF专用API相关配置
        self.pdf_upload_endpoint = f"{base_url}/api/doc/upload"
        self.pdf_result_endpoint = f"{base_url}/api/doc/result"
        self.pdf_download_endpoint = f"{base_url}/api/doc/download"
        self.pdf_clear_endpoint = f"{base_url}/api/doc/clear/"
        self.max_pdf_process_time = 600  # PDF处理最大等待时间（秒）
        self.pdf_check_interval = 2  # PDF处理状态检查间隔（秒）
    
    def check_connection(self) -> bool:
        """
        检查与Umi-OCR服务的连接状态
        
        Returns:
            bool: 连接是否成功
        """
        try:
            print(f"正在检查Umi-OCR服务连接: {self.status_endpoint}")
            response = requests.get(self.status_endpoint, timeout=10)
            
            # 扩展连接检查逻辑
            is_success = response.status_code == 200
            response_text = response.text
            print(f"连接检查响应: 状态码={response.status_code}, 响应长度={len(response_text)}字符")
            
            # 检查是否包含Umi-OCR标识或API相关信息
            contains_umi_ocr = "Umi-OCR" in response_text
            contains_api_info = "api" in response_text.lower() or "ocr" in response_text.lower()
            
            if not (contains_umi_ocr or contains_api_info):
                print(f"警告: 响应不包含Umi-OCR标识，内容预览: {response_text[:100]}...")
                print(f"请确认{self.base_url}是正确的Umi-OCR服务地址")
            
            return is_success
        except requests.exceptions.ConnectionError as e:
            print(f"Umi-OCR服务连接失败: 无法连接到 {self.base_url}，请确认服务已启动")
            print(f"连接错误详情: {e}")
            return False
        except requests.exceptions.Timeout as e:
            print(f"Umi-OCR服务连接超时: 连接 {self.base_url} 超时，请检查网络和服务状态")
            print(f"超时错误详情: {e}")
            return False
        except Exception as e:
            print(f"Umi-OCR连接检查出现其他错误: {e}")
            import traceback
            print(f"错误堆栈: {traceback.format_exc()[:300]}...")
            return False
    
    def ocr_file(self, file_path: str) -> Optional[Dict]:
        """
        对单个文件进行OCR处理
        
        Args:
            file_path: 文件路径
            
        Returns:
            Dict: OCR结果，包含识别文本等信息；如果失败返回None
        """
        print(f"\n🔄 开始OCR处理文件: {file_path}")
        
        # 详细的文件检查
        if not os.path.exists(file_path):
            print(f"❌ 文件不存在: {file_path}")
            return None
        
        if not os.path.isfile(file_path):
            print(f"❌ 路径不是文件: {file_path}")
            return None
        
        # 检查文件大小
        file_size = os.path.getsize(file_path)
        print(f"📄 文件大小: {file_size / 1024:.2f} KB")
        
        # 检查文件是否可读取
        try:
            with open(file_path, 'rb') as f:
                # 尝试读取前100字节来验证文件是否可读
                test_read = f.read(100)
            print(f"📝 文件可读验证成功")
            
            # 检查文件扩展名是否为PDF
            file_ext = os.path.splitext(file_path)[1].lower()
            if file_ext != '.pdf':
                print(f"⚠️ 文件不是PDF格式: {file_ext}，继续处理但可能会失败")
            else:
                print(f"✅ 确认为PDF格式文件")
                # PDF文件使用专用API处理
                print("🚀 尝试使用PDF专用API处理")
                pdf_result = self._process_pdf_with_dedicated_api(file_path)
                if pdf_result:
                    return pdf_result
                else:
                    print("⚠️ PDF专用API处理失败，尝试使用通用OCR处理")
                
        except PermissionError:
            print(f"❌ 无权限读取文件: {file_path}")
            return None
        except Exception as e:
            print(f"❌ 文件访问错误: {e}")
            return None
        
        # 检查连接
        print("🔌 检查OCR服务连接状态...")
        if not self.check_connection():
            print("❌ Umi-OCR服务未连接或不可用")
            return None
        
        try:
            print(f"开始OCR处理: {file_path}")
            print(f"可用OCR端点列表: {self.ocr_endpoints}")
            
            success_result = None
            
            # 尝试所有可能的端点，直到成功
            for endpoint in self.ocr_endpoints:
                self.current_ocr_endpoint = endpoint
                print(f"\n🔄 尝试使用端点: {endpoint}")
                
                # 格式1：multipart/form-data (Umi-OCR v2.x推荐格式)
                try:
                    print("🔄 尝试使用multipart/form-data格式...")
                    
                    # 先读取文件内容到内存，确保文件读取成功
                    with open(file_path, 'rb') as f:
                        file_content = f.read()
                    
                    print(f"📄 文件内容大小: {len(file_content)} 字节")
                    
                    # 准备multipart/form-data请求
                    # 注意：Umi-OCR v2.x需要使用特定的字段名，可能需要调整
                    files = {
                        'file': (os.path.basename(file_path), file_content, 'application/pdf')
                    }
                    
                    # 可选参数 - 根据Umi-OCR文档调整参数名
                    data = {
                        'lang': 'chi_sim+eng',  # 中英文识别
                        'format': 'json',
                        'enable_debug': 'true'  # 启用调试模式获取更多信息
                    }
                    
                    print(f"📡 正在发送OCR请求到: {self.current_ocr_endpoint}")
                    print(f"📋 请求参数: {data}")
                    
                    # 使用更详细的请求配置
                    response = requests.post(
                        self.current_ocr_endpoint,
                        files=files,
                        data=data,
                        timeout=120,  # 设置较长的超时时间
                        verify=False,  # 忽略SSL证书验证
                        allow_redirects=True  # 允许重定向
                    )
                    
                    # 如果响应成功且不包含错误码801，跳出循环
                    if response.status_code == 200:
                        try:
                            result = response.json()
                            if not (isinstance(result, dict) and result.get('code') == 801):
                                print(f"✅ 成功收到有效响应，无需尝试其他端点")
                                success_result = result
                                break
                        except:
                            pass  # 继续尝试
                    
                    # 记录请求状态
                    print(f"✅ 请求发送成功，响应状态码: {response.status_code}")
                    print(f"📏 响应内容长度: {len(response.content)} 字节")
                    
                    # 即使状态码不是200，也尝试解析响应内容
                    try:
                        result = response.json()
                        print(f"📊 成功解析JSON响应")
                        
                        # 检查是否是有效的OCR结果
                        if 'code' not in result or result.get('code') != 801:
                            success_result = result
                            print(f"✅ 获取到有效OCR结果，状态码: {response.status_code}")
                            return result
                        
                        # 检查响应内容是否有效
                        if result and isinstance(result, dict):
                            # 检查是否包含错误信息
                            if 'error' in result or ('code' in result and result.get('code') != 0):
                                print(f"⚠️ 响应包含错误信息: {result}")
                            else:
                                print(f"✅ 响应内容有效")
                        return result
                    except json.JSONDecodeError:
                        print(f"⚠️ 无法解析JSON响应")
                        # 记录原始响应内容用于调试
                        response_content = response.text[:500] + ('...' if len(response.text) > 500 else '')
                        print(f"📝 原始响应内容: {response_content}")
                        # 将响应文本作为结果返回
                        return {"text": response.text, "raw_response": True}
                except Exception as e1:
                    print(f"❌ 格式1请求失败: {str(e1)}")
                    import traceback
                    print(f"错误详情: {traceback.format_exc()[:300]}...")
                    # 继续尝试其他格式，不立即返回错误
                
                # 格式2：application/octet-stream (传统格式)
                try:
                    print("🔄 尝试使用application/octet-stream格式...")
                    
                    # 确保文件读取成功
                    with open(file_path, 'rb') as f:
                        file_data = f.read()
                    
                    print(f"📄 文件内容大小: {len(file_data)} 字节")
                    
                    # 设置更详细的请求头
                    headers = {
                        'Content-Type': 'application/octet-stream',
                        'Content-Length': str(len(file_data)),
                        'Accept': 'application/json',
                        'User-Agent': 'OCR-Processor/1.0'
                    }
                    
                    print(f"📡 正在发送OCR请求到: {self.current_ocr_endpoint}")
                    print(f"📋 请求头: {headers}")
                    
                    response = requests.post(
                        self.current_ocr_endpoint,
                        data=file_data,
                        headers=headers,
                        timeout=120,
                        verify=False,  # 忽略SSL证书验证
                        allow_redirects=True  # 允许重定向
                    )
                    
                    # 如果响应成功且不包含错误码801，跳出循环
                    if response.status_code == 200:
                        try:
                            result = response.json()
                            if not (isinstance(result, dict) and result.get('code') == 801):
                                print(f"✅ 成功收到有效响应，无需尝试其他端点")
                                success_result = result
                                break
                        except:
                            pass  # 继续尝试
                    
                    print(f"✅ 请求发送成功，响应状态码: {response.status_code}")
                    print(f"📏 响应内容长度: {len(response.content)} 字节")
                    
                    # 无论状态码如何，都尝试解析响应内容
                    try:
                        result = response.json()
                        print(f"📊 成功解析JSON响应")
                        
                        # 检查是否是有效的OCR结果
                        if 'code' not in result or result.get('code') != 801:
                            success_result = result
                            print(f"✅ 获取到有效OCR结果，状态码: {response.status_code}")
                            return result
                        
                        # 检查响应内容是否有效
                        if result and isinstance(result, dict):
                            # 检查是否包含错误信息
                            if 'error' in result or ('code' in result and result.get('code') != 0):
                                print(f"⚠️ 响应包含错误信息: {result}")
                            else:
                                print(f"✅ 响应内容有效")
                        return result
                    except json.JSONDecodeError:
                        print(f"⚠️ 无法解析JSON响应")
                        # 记录原始响应内容
                        response_content = response.text[:500] + ('...' if len(response.text) > 500 else '')
                        print(f"📝 原始响应内容: {response_content}")
                        return {"text": response.text, "raw_response": True, "format": "octet-stream"}
                except Exception as e2:
                    print(f"❌ 格式2请求失败: {str(e2)}")
                    import traceback
                    print(f"错误详情: {traceback.format_exc()[:200]}...")
                    # 继续尝试其他格式
                
                # 格式3：原始格式（保持原有实现的兼容性）
                try:
                    print("🔄 尝试使用原始请求格式...")
                    
                    # 确保文件读取成功
                    with open(file_path, 'rb') as f:
                        # 先读取文件内容确保可读
                        f.read(100)
                    
                    print(f"📄 准备发送文件: {os.path.basename(file_path)}")
                    files = {"file": open(file_path, "rb")}
                    data = {"options": json.dumps({"data.format": "text"})}
                    
                    print(f"📡 正在发送OCR请求到: {self.current_ocr_endpoint}")
                    print(f"📋 请求参数: {data}")
                    
                    response = requests.post(
                        self.current_ocr_endpoint,
                        files=files,
                        data=data,
                        timeout=120,
                        verify=False,  # 忽略SSL证书验证
                        allow_redirects=True  # 允许重定向
                    )
                    
                    # 如果响应成功且不包含错误码801，跳出循环
                    if response.status_code == 200:
                        try:
                            result = response.json()
                            if not (isinstance(result, dict) and result.get('code') == 801):
                                print(f"✅ 成功收到有效响应，无需尝试其他端点")
                                success_result = result
                                break
                        except:
                            pass  # 继续尝试
                    
                    print(f"✅ 请求发送成功，响应状态码: {response.status_code}")
                    print(f"📏 响应内容长度: {len(response.content)} 字节")
                    
                    # 确保文件被关闭
                    files["file"].close()
                    
                    try:
                        result = response.json()
                        print(f"📊 成功解析JSON响应")
                        
                        # 检查是否是有效的OCR结果
                        if 'code' not in result or result.get('code') != 801:
                            success_result = result
                            print(f"✅ 获取到有效OCR结果，状态码: {response.status_code}")
                            return result
                        
                        # 检查响应内容是否有效
                        if result and isinstance(result, dict):
                            # 检查是否包含错误信息
                            if 'error' in result or ('code' in result and result.get('code') != 0):
                                print(f"⚠️ 响应包含错误信息: {result}")
                            else:
                                print(f"✅ 响应内容有效")
                        return result
                    except json.JSONDecodeError:
                        print(f"⚠️ 无法解析JSON响应")
                        response_content = response.text[:500] + ('...' if len(response.text) > 500 else '')
                        print(f"📝 原始响应内容: {response_content}")
                        return {"text": response.text, "raw_response": True, "format": "raw_format"}
                except Exception as e3:
                    print(f"❌ 格式3请求失败: {str(e3)}")
                    import traceback
                    print(f"错误详情: {traceback.format_exc()[:200]}...")
                    # 继续尝试
                
                # 尝试检查服务状态和根路径
                try:
                    print("🔄 尝试检查OCR服务状态...")
                    status_response = requests.get(self.status_endpoint, timeout=5, verify=False)
                    print(f"✅ 服务状态响应: {status_response.status_code}, 内容: {status_response.text[:200]}...")
                    
                    # 尝试直接使用根路径进行OCR（Umi-OCR v2.1.5可能的端点）
                    if hasattr(self, 'status_endpoint') and self.status_endpoint.endswith('/'):
                        try:
                            print("🔄 尝试使用根路径作为OCR端点...")
                            with open(file_path, 'rb') as file_obj:
                                files = {'file': (os.path.basename(file_path), file_obj, 'application/pdf')}
                                
                                root_response = requests.post(
                                    self.status_endpoint,  # 使用根路径
                                    files=files,
                                    timeout=120,
                                    verify=False  # 忽略SSL证书验证
                                )
                            
                            print(f"✅ 根路径请求状态码: {root_response.status_code}")
                            
                            try:
                                result = root_response.json()
                                print("📊 根路径返回JSON响应")
                                return result
                            except json.JSONDecodeError:
                                print(f"⚠️ 根路径响应不是JSON，内容类型: {root_response.headers.get('Content-Type')}")
                                response_content = root_response.text[:500] + ('...' if len(root_response.text) > 500 else '')
                                print(f"📝 根路径原始响应内容: {response_content}")
                                return {"text": root_response.text, "raw_response": True, "format": "root_endpoint"}
                        except Exception as e:
                            print(f"❌ 根路径OCR请求失败: {str(e)}")
                            import traceback
                            print(f"错误详情: {traceback.format_exc()[:200]}...")
                except Exception as e4:
                    print(f"❌ 服务状态检查失败: {str(e4)}")
                
                # 如果在当前端点找到成功结果，跳出循环
                if success_result is not None:
                    print(f"✅ 在端点 {endpoint} 成功获取OCR结果")
                    break
            
            # 循环结束后，返回成功结果或错误信息
            if success_result is not None:
                print(f"✅ OCR处理完成，返回成功结果")
                return success_result
            else:
                print("❌ 所有OCR请求格式和端点均失败")
                return {"error": "所有OCR请求格式和端点均失败", "code": 801, "data": "无法获取有效OCR响应"}
        except Exception as e:
            print(f"❌ OCR处理出现未捕获的异常: {str(e)}")
            import traceback
            print(f"错误堆栈: {traceback.format_exc()[:300]}...")
            return {"error": "OCR处理异常", "details": str(e)}
    
    def batch_ocr_files(self, file_paths: List[str], interval: int = 1) -> Dict[str, Dict]:
        """
        批量处理多个文件
        
        Args:
            file_paths: 文件路径列表
            interval: 文件处理间隔（秒）
            
        Returns:
            Dict: 包含所有文件OCR结果的字典，键为文件路径，值为OCR结果
        """
        print(f"\n📋 开始批量OCR处理，共 {len(file_paths)} 个文件")
        results = {}
        success_count = 0
        failed_count = 0
        
        # 过滤出PDF文件
        pdf_files = [f for f in file_paths if f.lower().endswith('.pdf')]
        non_pdf_files = [f for f in file_paths if not f.lower().endswith('.pdf')]
        
        print(f"📄 PDF文件数量: {len(pdf_files)}")
        print(f"📄 非PDF文件数量: {len(non_pdf_files)}")
        
        # 处理所有文件
        for i, file_path in enumerate(file_paths, 1):
            print(f"\n🔄 处理文件 {i}/{len(file_paths)}: {file_path}")
            
            try:
                # 检查文件是否存在
                if not os.path.exists(file_path):
                    print(f"❌ 文件不存在: {file_path}")
                    results[file_path] = {"error": "文件不存在"}
                    failed_count += 1
                    continue
                
                # 检查文件是否为PDF，如果是则优先使用专用API
                if file_path.lower().endswith('.pdf'):
                    print("🚀 使用PDF专用API处理")
                    result = self._process_pdf_with_dedicated_api(file_path)
                    if not result:
                        print("⚠️ PDF专用API处理失败，尝试使用通用OCR处理")
                        result = self.ocr_file(file_path)
                else:
                    # 非PDF文件使用通用OCR处理
                    print("🔍 使用通用OCR处理")
                    result = self.ocr_file(file_path)
                
                if result:
                    print(f"✅ 处理成功: {file_path}")
                    results[file_path] = result
                    success_count += 1
                else:
                    print(f"❌ 处理失败: {file_path}")
                    results[file_path] = {"error": "OCR处理失败"}
                    failed_count += 1
                    
            except Exception as e:
                print(f"❌ 处理异常: {file_path} - {str(e)}")
                results[file_path] = {"error": str(e)}
                failed_count += 1
                
            # 如果不是最后一个文件，添加间隔
            if i < len(file_paths):
                print(f"⏱️ 等待 {interval} 秒后处理下一个文件...")
                time.sleep(interval)
        
        print(f"\n📊 批量处理完成")
        print(f"✅ 成功: {success_count} 个文件")
        print(f"❌ 失败: {failed_count} 个文件")
        
        # 保存处理统计信息
        self._save_processing_stats(results)
        
        return results
    
    def _save_processing_stats(self, results: Dict[str, Dict]) -> None:
        """
        保存处理统计信息到调试文件
        
        Args:
            results: OCR处理结果字典
        """
        try:
            stats = {
                "total": len(results),
                "success": sum(1 for r in results.values() if r and "error" not in r),
                "failed": sum(1 for r in results.values() if not r or "error" in r),
                "details": {}
            }
            
            for file_path, result in results.items():
                stats["details"][file_path] = {
                    "status": "success" if result and "error" not in result else "failed",
                    "message": result.get("error", "success") if result else "处理失败"
                }
            
            # 保存到调试目录
            debug_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug")
            os.makedirs(debug_dir, exist_ok=True)
            
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            stats_file = os.path.join(debug_dir, f"processing_stats_{timestamp}.json")
            
            with open(stats_file, 'w', encoding='utf-8') as f:
                json.dump(stats, f, ensure_ascii=False, indent=2)
            
            print(f"📊 处理统计已保存到: {stats_file}")
            
        except Exception as e:
            print(f"⚠️ 保存处理统计失败: {e}")
    
    def _process_pdf_with_dedicated_api(self, pdf_path: str) -> Optional[Dict]:
        """
        使用Umi-OCR专用API处理PDF文件
        
        Args:
            pdf_path: PDF文件路径
        
        Returns:
            包含OCR结果的字典，如果失败返回None
        """
        try:
            print(f"📤 开始上传PDF到专用API: {self.pdf_upload_endpoint}")
            
            # 1. 上传PDF，获取任务ID
            with open(pdf_path, 'rb') as pdf_file:
                files = {'file': pdf_file}
                # 设置识别参数
                data = {'json': json.dumps({"doc.extractionMode": "mixed"})}
                upload_response = requests.post(
                    self.pdf_upload_endpoint, 
                    files=files, 
                    data=data, 
                    timeout=30
                )
            
            print(f"📥 上传响应状态码: {upload_response.status_code}")
            upload_result = upload_response.json()
            print(f"📊 上传响应: {json.dumps(upload_result, ensure_ascii=False)}")
            
            if upload_result.get('code') != 100:
                print(f"❌ PDF上传失败: {upload_result.get('message', '未知错误')}")
                return None
            
            task_id = upload_result['data']
            print(f"✅ 任务已创建，ID: {task_id}")
            
            # 2. 轮询查询任务状态
            print(f"⏳ 开始轮询任务状态，每{self.pdf_check_interval}秒检查一次...")
            start_time = time.time()
            while time.time() - start_time < self.max_pdf_process_time:
                time.sleep(self.pdf_check_interval)
                
                status_payload = {"id": task_id, "is_data": True, "format": "text"}
                status_response = requests.post(
                    self.pdf_result_endpoint, 
                    json=status_payload,
                    timeout=10
                )
                
                status_data = status_response.json()
                
                if status_data.get('code') == 100:
                    processed = status_data.get('processed_count', 0)
                    total = status_data.get('pages_count', 0)
                    progress = f"{processed}/{total}页" if total > 0 else f"{processed}页"
                    print(f"📈 处理进度: {progress}")
                    
                    if status_data.get('is_done'):
                        if status_data.get('state') == 'success':
                            print("🎉 OCR处理成功！")
                            # 3. 下载结果
                            txt_content, pdf_path = self._download_pdf_process_results(task_id)
                            
                            # 4. 清理任务
                            self._clear_pdf_task(task_id)
                            
                            return {
                                "code": 100,
                                "data": {
                                    "text": txt_content,
                                    "pdf_path": pdf_path,
                                    "pages_count": total,
                                    "task_id": task_id
                                }
                            }
                        else:
                            error_msg = status_data.get('message', '未知错误')
                            print(f"❌ PDF处理失败: {error_msg}")
                            self._clear_pdf_task(task_id)
                            return None
                else:
                    print(f"⚠️ 状态查询失败: {status_data.get('message', '未知错误')}")
            
            # 超时
            print("⏰ PDF处理超时")
            self._clear_pdf_task(task_id)
            return None
            
        except Exception as e:
            print(f"❌ PDF专用API处理异常: {str(e)}")
            import traceback
            print(f"错误详情: {traceback.format_exc()[:300]}...")
            return None
    
    def _download_pdf_process_results(self, task_id: str) -> Tuple[str, str]:
        """
        下载PDF处理结果
        
        Args:
            task_id: 任务ID
        
        Returns:
            (文本内容, 可搜索PDF路径)
        """
        try:
            print(f"⬇️ 请求下载处理结果")
            # 请求下载结果
            download_payload = {
                "id": task_id,
                "file_types": ["txt", "pdfLayered"]
            }
            
            download_response = requests.post(
                self.pdf_download_endpoint, 
                json=download_payload,
                timeout=60
            )
            
            download_info = download_response.json()
            print(f"📥 下载响应: {json.dumps(download_info, ensure_ascii=False)}")
            
            if download_info.get('code') != 100:
                raise Exception(f"下载请求失败: {download_info.get('message')}")
            
            download_url = download_info.get('data')
            if not download_url:
                raise Exception("下载链接为空")
            
            print(f"📥 下载文件: {download_url}")
            # 下载ZIP文件
            file_response = requests.get(download_url, timeout=120)
            
            # 创建临时目录保存结果
            temp_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "temp_results")
            os.makedirs(temp_dir, exist_ok=True)
            
            # 解压ZIP文件
            txt_content = ""
            pdf_path = ""
            
            with zipfile.ZipFile(io.BytesIO(file_response.content)) as zip_ref:
                for info in zip_ref.infolist():
                    if info.filename.endswith('.txt'):
                        # 读取文本内容
                        with zip_ref.open(info) as txt_file:
                            txt_content = txt_file.read().decode('utf-8')
                            print(f"✅ 提取文本内容，长度: {len(txt_content)} 字符")
                    elif info.filename.endswith('.pdf'):
                        # 保存可搜索PDF
                        pdf_output_path = os.path.join(temp_dir, f"{task_id}_{info.filename}")
                        with open(pdf_output_path, 'wb') as pdf_file:
                            pdf_file.write(zip_ref.read(info))
                        pdf_path = pdf_output_path
                        print(f"✅ 保存可搜索PDF: {pdf_path}")
            
            return txt_content, pdf_path
            
        except Exception as e:
            print(f"❌ 下载结果失败: {str(e)}")
            return "", ""
    
    def _clear_pdf_task(self, task_id: str) -> None:
        """
        清理PDF处理任务
        
        Args:
            task_id: 任务ID
        """
        try:
            clear_url = f"{self.pdf_clear_endpoint}{task_id}"
            print(f"🧹 清理任务: {clear_url}")
            requests.get(clear_url, timeout=10)
            print("✅ 任务已清理")
        except Exception as e:
            print(f"⚠️ 清理任务失败: {str(e)}")
    
    def extract_text_from_result(self, ocr_result: Dict) -> Optional[str]:
        """
        从OCR结果中提取文本内容，支持多种响应格式
        
        Args:
            ocr_result: OCR处理结果
            
        Returns:
            str: 提取的文本；如果没有文本返回None
        """
        print(f"\n🔍 开始提取OCR文本，结果类型: {type(ocr_result)}")
        
        # 保存OCR结果用于调试
        try:
            # 确保目录存在
            debug_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug")
            os.makedirs(debug_dir, exist_ok=True)
            
            debug_file = os.path.join(debug_dir, 'ocr_response_latest.json')
            with open(debug_file, 'w', encoding='utf-8') as f:
                json.dump(ocr_result, f, ensure_ascii=False, indent=2)
            print(f"💾 OCR响应已保存到调试文件: {debug_file}")
        except Exception as e:
            print(f"⚠️ 保存OCR响应失败: {e}")
        
        # 检查OCR结果类型
        if not isinstance(ocr_result, dict):
            print(f"⚠️ OCR结果不是字典类型: {type(ocr_result)}")
            # 尝试将非字典类型转换为字符串
            str_result = str(ocr_result) if ocr_result else ""
            print(f"ℹ️ 转换为字符串后的内容: {str_result[:100]}...")
            return str_result if str_result.strip() else None
        
        # 打印OCR结果的所有键和基本结构
        print(f"📊 OCR结果键值: {list(ocr_result.keys())}")
        
        # 优先处理PDF专用API的结果格式
        if ocr_result.get('code') == 100 and 'data' in ocr_result:
            data = ocr_result.get('data', {})
            if isinstance(data, dict) and 'text' in data:
                text = data['text']
                if isinstance(text, str) and text.strip():
                    print(f"✅ 从PDF专用API结果中提取文本，长度: {len(text)} 字符")
                    return text
        
        # 检查是否有错误信息，在遇到错误时立即返回None
        if 'error' in ocr_result or ('code' in ocr_result and ocr_result['code'] != 0 and ocr_result['code'] != 200 and ocr_result['code'] != 100):
            error_msg = ocr_result.get('error') or ocr_result.get('code')
            print(f"❌ OCR结果包含错误: {error_msg}")
            print("   遇到错误响应，不尝试提取文本")
            return None
            
            # 简化的文本提取逻辑，优先检查常见的文本字段
            # 1. 检查是否直接包含text字段
            if 'text' in ocr_result:
                text_content = ocr_result['text']
                if isinstance(text_content, str) and text_content.strip():
                    print(f"✅ 直接从text字段提取到文本，长度: {len(text_content)} 字符")
                    return text_content
            
            # 2. 检查是否包含content字段
            if 'content' in ocr_result:
                content = ocr_result['content']
                if isinstance(content, str) and content.strip():
                    print(f"✅ 从content字段提取到文本，长度: {len(content)} 字符")
                    return content
            
            # 3. 检查是否包含results或data字段
            if 'results' in ocr_result:
                results = ocr_result['results']
                if isinstance(results, list):
                    # 尝试从results列表中提取文本
                    text_parts = []
                    for item in results:
                        if isinstance(item, dict):
                            # 检查item中是否有text、content等字段
                            for key in ['text', 'content', 'value']:
                                if key in item and isinstance(item[key], str):
                                    text_parts.append(item[key])
                    if text_parts:
                        combined_text = '\n'.join(text_parts)
                        print(f"✅ 从results列表提取到文本，合并后长度: {len(combined_text)} 字符")
                        return combined_text
            
            # 检查每个键的值类型，提供更详细的调试信息
            for key, value in ocr_result.items():
                value_type = type(value)
                value_size = len(str(value)) if isinstance(value, (str, list, dict)) else "N/A"
                print(f"  └── {key}: {value_type.__name__} (长度/大小: {value_size})")
                
                # 如果值是列表且不为空，打印第一个元素的类型
                if isinstance(value, list) and value:
                    first_item_type = type(value[0])
                    print(f"      └── 列表第一个元素类型: {first_item_type.__name__}")
                    # 如果第一个元素是字典，打印其键
                    if isinstance(value[0], dict):
                        print(f"      └── 列表第一个元素键: {list(value[0].keys())}")
        else:
            print(f"⚠️ OCR结果不是字典类型: {type(ocr_result)}")
            # 尝试将非字典类型转换为字符串
            str_result = str(ocr_result) if ocr_result else ""
            print(f"ℹ️ 转换为字符串后的内容: {str_result[:100]}...")
            return str_result if str_result.strip() else None
        
        # 定义多种文本提取路径和优先级 - 增加对Umi-OCR v2.1.5格式的支持
        extraction_strategies = [
            # 1. 直接text字段（常见格式）
            {"name": "直接text字段", "path": lambda x: x.get('text')},
            # 2. data.text路径（原始代码使用）
            {"name": "data.text路径", "path": lambda x: x.get('data', {}).get('text')},
            # 3. Umi-OCR v2.1.5可能的格式
            {"name": "Umi-OCR v2.1.5格式1", "path": lambda x: x.get('data', {}).get('content')},
            {"name": "Umi-OCR v2.1.5格式2", "path": lambda x: x.get('content')},
            # 4. 检查是否有pages数组（分页结果）
            {"name": "pages数组", "path": lambda x: self._extract_from_pages(x.get('pages', []))},
            # 5. 检查是否有blocks数组（块结果）
            {"name": "blocks数组", "path": lambda x: self._extract_from_blocks(x.get('blocks', []))},
            # 6. 检查是否有lines数组（行结果）
            {"name": "lines数组", "path": lambda x: self._extract_from_lines(x.get('lines', []))},
            # 7. 其他可能的路径
            {"name": "result.text路径", "path": lambda x: x.get('result', {}).get('text')},
            {"name": "ocrResult字段", "path": lambda x: x.get('ocrResult')},
            {"name": "response.data路径", "path": lambda x: x.get('response', {}).get('data')},
        ]
        
        # 尝试每种提取策略
        for strategy in extraction_strategies:
            try:
                text = strategy["path"](ocr_result)
                if text:
                    # 处理不同类型的结果
                    if isinstance(text, str):
                        # 确保文本不为空
                        if text.strip():
                            print(f"✅ 成功从'{strategy['name']}'提取文本，长度: {len(text)} 字符")
                            # 预览前100个字符
                            preview = text[:100] + "..." if len(text) > 100 else text
                            print(f"   文本预览: {preview}")
                            return text
                        else:
                            print(f"⚠️ 从'{strategy['name']}'提取到空文本")
                    elif isinstance(text, (dict, list)):
                        print(f"⚠️ 从'{strategy['name']}'提取到非字符串类型: {type(text)}")
                        # 递归处理字典或列表
                        if isinstance(text, dict):
                            # 递归搜索字典中的文本
                            recursive_text = self._search_text_in_dict(text)
                            if recursive_text and recursive_text.strip():
                                print(f"✅ 递归搜索找到文本，长度: {len(recursive_text)} 字符")
                                return recursive_text
                        elif isinstance(text, list):
                            # 尝试合并列表内容
                            merged_text = "\n".join(str(item) for item in text if item)
                            if merged_text and merged_text.strip():
                                print(f"✅ 合并列表内容得到文本，长度: {len(merged_text)} 字符")
                                return merged_text
            except Exception as e:
                print(f"❌ 从'{strategy['name']}'提取文本时出错: {e}")
        
        # 所有策略失败，进行更全面的搜索
        print("🔄 尝试深度文本提取...")
        all_texts = []
        self._extract_all_strings(ocr_result, all_texts)
        
        # 去重并合并
        unique_texts = list(set(all_texts))
        if unique_texts:
            # 按长度排序，优先保留长文本
            unique_texts.sort(key=len, reverse=True)
            combined_text = "\n\n".join(unique_texts)
            print(f"✅ 深度提取找到内容，长度: {len(combined_text)} 字符")
            print(f"   找到{len(unique_texts)}个文本片段")
            return combined_text
        
        print("❌ 无法从OCR结果中提取任何有效文本")
        # 返回None而不是标记文本，以便更好地识别无效结果
        return None
    
    def _extract_from_pages(self, pages: List) -> Optional[str]:
        """从pages数组提取文本"""
        if not pages or not isinstance(pages, list):
            return None
        
        print(f"📄 从{len(pages)}个页面中提取文本")
        texts = []
        total_extracted = 0
        
        for i, page in enumerate(pages):
            page_texts = []
            if isinstance(page, dict):
                # 增加更多的提取路径
                extraction_points = [
                    ('text', page.get('text')),
                    ('content', page.get('content')),
                    ('fullText', page.get('fullText')),
                    ('pageText', page.get('pageText')),
                ]
                
                # 尝试直接字段
                for key, value in extraction_points:
                    if value and isinstance(value, str) and value.strip():
                        page_texts.append(value)
                        print(f"   页面{i+1}: 从{key}字段提取文本")
                        break
                
                # 如果没有直接找到文本，尝试嵌套结构
                if not page_texts:
                    # 尝试从blocks提取
                    if 'blocks' in page and isinstance(page['blocks'], list):
                        block_texts = self._extract_from_blocks(page['blocks'])
                        if block_texts:
                            page_texts.append(block_texts)
                            print(f"   页面{i+1}: 从blocks提取文本")
                    
                    # 尝试从lines提取
                    elif 'lines' in page and isinstance(page['lines'], list):
                        line_texts = self._extract_from_lines(page['lines'])
                        if line_texts:
                            page_texts.append(line_texts)
                            print(f"   页面{i+1}: 从lines提取文本")
                    
                    # 尝试从paragraphs提取
                    elif 'paragraphs' in page and isinstance(page['paragraphs'], list):
                        para_texts = []
                        for para in page['paragraphs']:
                            if isinstance(para, dict):
                                para_text = para.get('text') or para.get('content')
                                if para_text and isinstance(para_text, str) and para_text.strip():
                                    para_texts.append(para_text)
                        if para_texts:
                            page_texts.append("\n".join(para_texts))
                            print(f"   页面{i+1}: 从paragraphs提取文本")
            
            if page_texts:
                combined_page_text = "\n".join(page_texts)
                if combined_page_text.strip():
                    texts.append(f"[页面 {i+1}]\n{combined_page_text}")
                    total_extracted += 1
        
        result = "\n\n".join(texts) if texts else None
        if result:
            print(f"   成功从{total_extracted}/{len(pages)}页提取文本")
        return result
    
    def _extract_from_lines(self, lines: List) -> Optional[str]:
        """从lines数组提取文本"""
        if not lines or not isinstance(lines, list):
            return None
        
        print(f"📝 从{len(lines)}行中提取文本")
        texts = []
        valid_lines = 0
        
        for i, line in enumerate(lines):
            if isinstance(line, dict):
                # 尝试多种文本字段
                text_options = ['text', 'content', 'lineText', 'fullText']
                found_text = None
                
                for text_key in text_options:
                    if text_key in line and line[text_key] and isinstance(line[text_key], str) and line[text_key].strip():
                        found_text = line[text_key]
                        break
                
                if found_text:
                    texts.append(found_text)
                    valid_lines += 1
                    # 每10行打印一次进度
                    if (i + 1) % 10 == 0 or i == len(lines) - 1:
                        print(f"   已处理{i+1}/{len(lines)}行，提取{valid_lines}行有效文本")
                elif 'words' in line and isinstance(line['words'], list):
                    # 尝试从words数组提取
                    word_texts = []
                    for word in line['words']:
                        if isinstance(word, dict):
                            word_text = word.get('text') or word.get('content')
                            if word_text and isinstance(word_text, str) and word_text.strip():
                                word_texts.append(word_text)
                    
                    if word_texts:
                        words_combined = " ".join(word_texts)
                        texts.append(words_combined)
                        valid_lines += 1
                        if (i + 1) % 10 == 0 or i == len(lines) - 1:
                            print(f"   已处理{i+1}/{len(lines)}行，提取{valid_lines}行有效文本")
            elif isinstance(line, str) and line.strip():
                texts.append(line)
                valid_lines += 1
        
        result = "\n".join(texts) if texts else None
        if result:
            print(f"   成功提取了{valid_lines}行有效文本")
        return result
    
    def _search_text_in_dict(self, data: Dict) -> Optional[str]:
        """递归搜索字典中的文本内容"""
        texts = []
        self._extract_all_strings(data, texts)
        return "\n".join(texts) if texts else None
    
    def _extract_from_blocks(self, blocks: List) -> Optional[str]:
        """从blocks数组提取文本"""
        if not blocks or not isinstance(blocks, list):
            return None
        
        print(f"📋 从{len(blocks)}个块中提取文本")
        texts = []
        
        for i, block in enumerate(blocks):
            if isinstance(block, dict):
                # 尝试直接获取文本
                if 'text' in block and block['text'] and isinstance(block['text'], str) and block['text'].strip():
                    texts.append(block['text'])
                elif 'content' in block and block['content'] and isinstance(block['content'], str) and block['content'].strip():
                    texts.append(block['content'])
                # 尝试从嵌套的lines或words提取
                elif 'lines' in block:
                    line_text = self._extract_from_lines(block['lines'])
                    if line_text:
                        texts.append(line_text)
                elif 'words' in block and isinstance(block['words'], list):
                    word_texts = []
                    for word in block['words']:
                        if isinstance(word, dict):
                            word_text = word.get('text') or word.get('content')
                            if word_text and isinstance(word_text, str) and word_text.strip():
                                word_texts.append(word_text)
                    if word_texts:
                        texts.append(" ".join(word_texts))
        
        result = "\n".join(texts) if texts else None
        if result:
            print(f"   成功从{len(texts)}个块提取文本")
        return result
    
    def _extract_all_strings(self, data, texts: List[str]):
        """递归提取所有字符串内容"""
        if isinstance(data, dict):
            for key, value in data.items():
                # 放宽文本键的匹配规则
                text_keywords = ['text', 'content', 'ocr', 'result', 'data', 'full', 'page', 'line', 'block', 'word']
                if any(keyword in key.lower() for keyword in text_keywords) and isinstance(value, str):
                    # 降低长度要求，捕获更多潜在文本
                    if value.strip() and len(value.strip()) >= 2:
                        texts.append(value.strip())
                else:
                    # 继续递归
                    self._extract_all_strings(value, texts)
        elif isinstance(data, list):
            for item in data:
                self._extract_all_strings(item, texts)
        elif isinstance(data, str):
            # 降低长度要求，确保捕获有意义的文本
            if data.strip() and len(data.strip()) >= 2:
                texts.append(data.strip())

# 简单的测试函数
if __name__ == "__main__":
    processor = OCRProcessor()
    
    # 检查连接
    if processor.check_connection():
        print("Umi-OCR服务连接成功")
    else:
        print("Umi-OCR服务连接失败，请确保服务已启动")
