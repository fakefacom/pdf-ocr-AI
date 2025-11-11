import requests
import json
import os
from typing import Dict, List, Optional

class AIProcessor:
    def __init__(self, api_key: str = None, base_url: str = "https://api.deepseek.com/v1"):
        """
        初始化AI处理器
        
        Args:
            api_key: DeepSeek API密钥
            base_url: DeepSeek API的基础URL
        """
        self.api_key = api_key
        self.base_url = base_url
        self.chat_endpoint = f"{base_url}/chat/completions"
    
    def set_api_key(self, api_key: str):
        """
        设置API密钥
        
        Args:
            api_key: DeepSeek API密钥
        """
        self.api_key = api_key
    
    def check_connection(self) -> bool:
        """
        检查与DeepSeek API的连接状态
        
        Returns:
            bool: 连接是否成功
        """
        if not self.api_key:
            print("未设置DeepSeek API密钥")
            return False
        
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
            
            # 发送一个简单的请求测试连接
            data = {
                "model": "deepseek-chat",
                "messages": [{"role": "user", "content": "test"}],
                "max_tokens": 5
            }
            
            response = requests.post(
                self.chat_endpoint,
                headers=headers,
                json=data,
                timeout=10
            )
            
            return response.status_code == 200
        except Exception as e:
            print(f"DeepSeek API连接检查失败: {e}")
            return False
    
    def process_legal_text(self, text: str, file_name: str = "") -> Optional[Dict]:
        """
        处理法律文本，提取案件结构化信息
        
        Args:
            text: 待处理的文本
            file_name: 文件名（作为标签使用）
            
        Returns:
            Dict: 提取的结构化案件信息；如果失败返回None
        """
        # 增加空文本检查
        if not text or not text.strip():
            print(f"警告: 对文件'{file_name}'进行AI分析时，OCR文本为空")
            return {"error": "无有效OCR文本内容", "file_name": file_name}
        
        if not self.api_key:
            print("未设置DeepSeek API密钥")
            return {"error": "未设置API密钥"}
        
        try:
            print(f"开始对文件'{file_name}'进行AI分析，文本长度: {len(text)} 字符")
            
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
            
            # 构建提示词
            prompt = self._build_legal_prompt(text, file_name)
            
            # 准备请求数据
            data = {
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": "你是一名专业的法律文本分析助手，擅长从法律文件中提取结构化信息。请严格按照指定的JSON格式输出结果。"},
                    {"role": "user", "content": prompt}
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": 4000
            }
            
            # 发送请求
            response = requests.post(
                self.chat_endpoint,
                headers=headers,
                json=data,
                timeout=60
            )
            
            if response.status_code == 200:
                try:
                    result = response.json()
                    if "choices" in result and len(result["choices"]) > 0:
                        content = result["choices"][0]["message"]["content"]
                        try:
                            # 解析JSON响应
                            structured_data = json.loads(content)
                            
                            # 确保返回的结构包含所需的所有信息类别，使用与数据库匹配的字段名
                            # 标准化处理，确保关键字段正确映射
                            # 处理适用法律字段 - 确保为字符串类型
                            legal_app = structured_data.get('legal_application')
                            if isinstance(legal_app, dict):
                                # 如果是字典，尝试获取条款名称或内容
                                legal_app_str = legal_app.get('clause_name', '')
                                if legal_app_str and 'clause_content' in legal_app:
                                    legal_app_str += ': ' + legal_app.get('clause_content', '')
                                legal_app = legal_app_str if legal_app_str else None
                            
                            # 如果legal_application为空，尝试从applicable_law获取
                            if not legal_app:
                                applicable_law = structured_data.get('applicable_law')
                                if isinstance(applicable_law, dict):
                                    applicable_law_str = applicable_law.get('clause_name', '')
                                    if applicable_law_str and 'clause_content' in applicable_law:
                                        applicable_law_str += ': ' + applicable_law.get('clause_content', '')
                                    legal_app = applicable_law_str if applicable_law_str else None
                                else:
                                    legal_app = applicable_law
                            
                            # 处理审理过程字段 - 确保为字符串类型
                            trial_proc = structured_data.get('trial_procedure')
                            if isinstance(trial_proc, dict):
                                # 如果是字典，尝试组合信息
                                proc_parts = []
                                if 'court_date' in trial_proc:
                                    proc_parts.append(f"开庭时间: {trial_proc['court_date']}")
                                if 'procedures' in trial_proc:
                                    proc_parts.append(f"审理程序: {trial_proc['procedures']}")
                                if 'trial_stage' in trial_proc:
                                    proc_parts.append(f"审理阶段: {trial_proc['trial_stage']}")
                                trial_proc = '; '.join(proc_parts) if proc_parts else None
                            
                            # 如果trial_procedure为空，尝试从trial_process获取
                            if not trial_proc:
                                trial_process = structured_data.get('trial_process')
                                if isinstance(trial_process, dict):
                                    proc_parts = []
                                    if 'court_date' in trial_process:
                                        proc_parts.append(f"开庭时间: {trial_process['court_date']}")
                                    if 'procedures' in trial_process:
                                        proc_parts.append(f"审理程序: {trial_process['procedures']}")
                                    if 'trial_stage' in trial_process:
                                        proc_parts.append(f"审理阶段: {trial_process['trial_stage']}")
                                    trial_proc = '; '.join(proc_parts) if proc_parts else None
                                else:
                                    trial_proc = trial_process
                            
                            normalized_result = {
                                'case_name': structured_data.get('case_name', None),
                                'case_type': structured_data.get('case_type', None),
                                'case_number': structured_data.get('case_number', None),
                                'litigation_request': structured_data.get('litigation_request', None),
                                'facts_reasons': structured_data.get('facts_reasons', None),
                                'jurisdiction_court': structured_data.get('jurisdiction_court', None),
                                'dispute_focus': structured_data.get('dispute_focus', None),
                                'judgment_result': structured_data.get('judgment_result', None),
                                'plaintiffs': structured_data.get('plaintiffs', []),
                                'defendants': structured_data.get('defendants', []),
                                'third_parties': structured_data.get('third_parties', []),
                                'evidences': structured_data.get('evidences', []),
                                'legal_application': legal_app,  # 已处理为字符串或None
                                'judgment_date': structured_data.get('judgment_date', None),
                                'trial_procedure': trial_proc  # 已处理为字符串或None
                            }
                            
                            # 打印字段映射状态，用于调试
                            print(f"\n=== 字段映射状态 ({file_name}) ===")
                            key_fields = ['case_name', 'case_type', 'legal_application', 'trial_procedure']
                            for field in key_fields:
                                value = normalized_result.get(field)
                                status = "✅ 已映射" if value and (isinstance(value, str) and value.strip()) else "❌ 未映射"
                                print(f"{field}: {status}")
                            
                            print(f"成功从文件'{file_name}'提取结构化信息")
                            return normalized_result
                        except json.JSONDecodeError as e:
                            print(f"解析AI返回的JSON失败: {e}")
                            print(f"原始响应内容: {content}")
                            return {"error": "AI返回数据格式错误", "raw_content": content}
                    else:
                        print(f"DeepSeek API返回结果格式异常: {result}")
                        return {"error": "API返回格式异常"}
                except Exception as e:
                    print(f"处理API响应时出错: {e}")
                    print(f"原始响应: {response.text}")
                    return {"error": "处理响应失败"}
            else:
                error_msg = f"DeepSeek API请求失败，状态码: {response.status_code}, 响应: {response.text}"
                print(error_msg)
                return {"error": error_msg}
        except json.JSONDecodeError as e:
            print(f"解析JSON时出错: {e}")
            return {"error": "JSON解析失败"}
        except Exception as e:
            print(f"AI处理过程中出错: {e}")
            import traceback
            traceback.print_exc()
            return {"error": str(e)}
    
    def _build_legal_prompt(self, text: str, file_name: str) -> str:
        """
        构建法律文本分析提示词，提取所有数据库字段
        
        Args:
            text: 待分析的文本
            file_name: 文件名
            
        Returns:
            str: 构建的提示词
        """
        # 对于超长文本，截取重点部分进行分析
        max_text_length = 15000  # 根据API限制调整
        if len(text) > max_text_length:
            # 保留开头5000字和结尾10000字
            processed_text = text[:5000] + "\n[文本过长，中间部分省略]\n" + text[-10000:]
        else:
            processed_text = text
            
        return f'''
请分析以下法律文档内容，提取结构化的案件信息。文件名标签为：{file_name}

文档内容：
{processed_text}

请按照以下JSON格式严格输出结构化信息，包含所有数据库字段：
{{
  "case_name": "案件名称",
  "case_type": "案由",
  "case_number": "案号",
  "litigation_request": "诉讼请求",
  "facts_reasons": "事实理由",
  "jurisdiction_court": "管辖法院",
  "dispute_focus": "争议焦点",
  "judgment_result": "判决结果",
  "plaintiffs": [
    {{
      "name": "原告姓名",
      "id_type": "证件类型",
      "id_number": "证件号码",
      "contact": "联系方式",
      "gender": "性别",
      "age": 年龄,
      "address": "地址",
      "legal_representative": "法定代表人",
      "legal_representative_position": "法定代表人职务",
      "agent_name": "委托代理人姓名",
      "agent_type": "代理人类型",
      "agent_contact": "代理人联系方式"
    }}
  ],
  "defendants": [
    {{
      "name": "被告姓名",
      "id_type": "证件类型",
      "id_number": "证件号码",
      "contact": "联系方式",
      "gender": "性别",
      "age": 年龄,
      "address": "地址",
      "legal_representative": "法定代表人",
      "legal_representative_position": "法定代表人职务",
      "agent_name": "委托代理人姓名",
      "agent_type": "代理人类型",
      "agent_contact": "代理人联系方式"
    }}
  ],
  "third_parties": [
    {{
      "name": "第三人姓名",
      "gender": "性别",
      "age": 年龄,
      "address": "地址",
      "legal_representative": "法定代表人",
      "legal_representative_position": "法定代表人职务",
      "agent_name": "委托代理人姓名",
      "agent_type": "代理人类型",
      "agent_contact": "代理人联系方式"
    }}
  ],
  "evidences": [
    {{
      "name": "证据名称",
      "type": "证据类型",
      "content_summary": "内容摘要",
      "prove_object": "证明对象",
      "provider": "提供方",
      "examination_result": "质证结果",
      "court_recognized": true
    }}
  ],
  "legal_application": {{
    "clause_name": "条款名称",
    "clause_content": "条款内容"
  }},
  "judgment_date": "判决日期",
  "trial_procedure": {{
    "court_date": "开庭时间",
    "procedures": "审理程序",
    "trial_stage": "审理阶段"
  }}
}}

请注意：
1. 提取所有数据库字段，确保完整性，特别关注原告、被告、第三人的详细基本情况和争议焦点
2. 当事人信息（原告、被告、第三人）应尽可能提取完整，包括个人基本情况、法定代表人信息和委托代理人信息
3. 争议焦点字段必须从文本中提取，反映案件核心争议问题
4. 证据信息需包含名称、类型、内容摘要、证明对象、提供方、质证结果和法院是否采信
5. 对于企业或组织类型的当事人，重点提取名称、法定代表人和委托代理人信息
6. 对于个人类型的当事人，重点提取姓名、性别、年龄、证件号码和联系方式
7. 如果某些信息在文档中不存在，请设置为null，不要使用空字符串
8. 对于结构化字段（对象、数组），请保持正确的数据类型
9. 判决日期格式为YYYY-MM-DD
10. 确保输出是有效的JSON格式，不含任何额外的解释或说明文字
11. 如有多个当事人或证据，请全部提取
12. 【非常重要】适用法律必须使用字段名"legal_application"，且返回字符串格式，例如："《中华人民共和国民法典》第五百七十七条、第五百七十九条"，不要返回JSON对象
13. 【非常重要】审理过程必须使用字段名"trial_procedure"，且返回字符串格式，例如："公开开庭审理；合议庭审理"，不要返回JSON对象
14. 确保所有字段名称与数据库严格匹配，特别是legal_application和trial_procedure，这两个字段名称的正确使用至关重要
'''
    
    def batch_process_legal_texts(self, texts: Dict[str, str]) -> Dict[str, Optional[Dict]]:
        """
        批量处理多个法律文本
        
        Args:
            texts: 文件名到文本内容的映射
            
        Returns:
            Dict: 文件名到结构化案件信息的映射
        """
        results = {}
        total_files = len(texts)
        
        for index, (file_name, text) in enumerate(texts.items()):
            print(f"处理文本 {index + 1}/{total_files}: {file_name}")
            
            result = self.process_legal_text(text, file_name)
            results[file_name] = result
            
            # 避免请求过于频繁
            if index < total_files - 1:
                import time
                time.sleep(2)
        
        return results

# 简单的测试函数
if __name__ == "__main__":
    # 注意：这里需要设置有效的API密钥才能进行测试
    processor = AIProcessor(api_key="your_api_key_here")
    
    # 测试连接
    if processor.check_connection():
        print("DeepSeek API连接成功")
    else:
        print("DeepSeek API连接失败，请检查API密钥")
