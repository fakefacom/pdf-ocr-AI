import os
import json
from typing import Dict, Any, List
from docx import Document
from docx.shared import Inches
import datetime

def get_pdf_files(directory: str) -> List[str]:
    """
    获取目录下所有PDF文件
    
    Args:
        directory: 目录路径
        
    Returns:
        List[str]: PDF文件路径列表
    """
    pdf_files = []
    try:
        for root, _, files in os.walk(directory):
            for file in files:
                if file.lower().endswith('.pdf'):
                    pdf_files.append(os.path.join(root, file))
    except Exception as e:
        print(f"获取PDF文件列表失败: {e}")
    
    return pdf_files

def save_json(data: Dict[str, Any], file_path: str):
    """
    保存数据到JSON文件
    
    Args:
        data: 要保存的数据
        file_path: 文件路径
    """
    try:
        # 确保目录存在
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"保存JSON文件失败: {e}")
        return False

def load_json(file_path: str) -> Dict[str, Any]:
    """
    从JSON文件加载数据
    
    Args:
        file_path: 文件路径
        
    Returns:
        Dict: 加载的数据
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载JSON文件失败: {e}")
        return {}

def generate_word_report(case_data: Dict[str, Any], file_path: str):
    """
    生成Word格式的案件报告
    
    Args:
        case_data: 案件数据
        file_path: 文件路径
    """
    try:
        # 创建文档
        doc = Document()
        
        # 添加标题
        doc.add_heading('案件综合信息报告', 0)
        
        # 添加生成时间
        doc.add_paragraph(f'生成时间: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
        doc.add_paragraph()
        
        # 案件基本信息
        doc.add_heading('一、案件基本信息', level=1)
        
        info_items = [
            ('案件名称', case_data.get('case_name', '')),
            ('案由', case_data.get('case_type', '')),
            ('诉讼请求', case_data.get('litigation_request', '')),
            ('事实理由', case_data.get('facts_reasons', '')),
            ('管辖法院', case_data.get('jurisdiction_court', '')),
            ('争议焦点', case_data.get('dispute_focus', ''))
        ]
        
        for label, content in info_items:
            doc.add_heading(f'{label}:', level=2)
            doc.add_paragraph(content if content else '无')
        
        # 当事人信息
        parties_sections = [
            ('二、原告信息', 'plaintiffs', '原告'),
            ('三、被告信息', 'defendants', '被告'),
            ('四、第三人信息', 'third_parties', '第三人')
        ]
        
        for section_title, key, party_type in parties_sections:
            doc.add_heading(section_title, level=1)
            parties = case_data.get(key, [])
            
            if not parties:
                doc.add_paragraph(f'无{party_type}信息')
                continue
            
            for i, party in enumerate(parties):
                doc.add_heading(f'{party_type}{i+1}:', level=2)
                
                party_info = [
                    ('姓名', party.get('name', '')),
                    ('性别', party.get('gender', '')),
                    ('年龄', str(party.get('age', ''))),
                    ('身份证号', party.get('id_card', '')),
                    ('地址', party.get('address', '')),
                    ('联系方式', party.get('contact_info', ''))
                ]
                
                for label, value in party_info:
                    if value:
                        doc.add_paragraph(f'{label}: {value}')
        
        # 证据信息
        doc.add_heading('五、证据信息', level=1)
        evidences = case_data.get('evidences', [])
        
        if not evidences:
            doc.add_paragraph('无证据信息')
        else:
            for i, evidence in enumerate(evidences):
                doc.add_heading(f'证据{i+1}:', level=2)
                doc.add_paragraph(f'名称: {evidence.get("evidence_name", "")}')
                doc.add_paragraph(f'证明对象: {evidence.get("prove_object", "")}')
        
        # 保存文档
        # 确保目录存在
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        doc.save(file_path)
        return True
    except Exception as e:
        print(f"生成Word报告失败: {e}")
        return False

def validate_directory(directory: str) -> bool:
    """
    验证目录是否存在且可访问
    
    Args:
        directory: 目录路径
        
    Returns:
        bool: 目录是否有效
    """
    return os.path.isdir(directory) and os.access(directory, os.R_OK | os.W_OK)

def create_directory(directory: str) -> bool:
    """
    创建目录
    
    Args:
        directory: 目录路径
        
    Returns:
        bool: 是否创建成功
    """
    try:
        os.makedirs(directory, exist_ok=True)
        return True
    except Exception as e:
        print(f"创建目录失败: {e}")
        return False

def ensure_directory(directory: str) -> bool:
    """
    确保目录存在，如果不存在则创建
    
    Args:
        directory: 目录路径
        
    Returns:
        bool: 是否成功
    """
    if not validate_directory(directory):
        return create_directory(directory)
    return True

def get_file_name_without_extension(file_path: str) -> str:
    """
    获取文件名（不含扩展名）
    
    Args:
        file_path: 文件路径
        
    Returns:
        str: 文件名（不含扩展名）
    """
    return os.path.splitext(os.path.basename(file_path))[0]

def get_file_extension(file_path: str) -> str:
    """
    获取文件扩展名
    
    Args:
        file_path: 文件路径
        
    Returns:
        str: 文件扩展名（不含点）
    """
    return os.path.splitext(file_path)[1][1:].lower()

def ensure_unique_filename(file_path: str) -> str:
    """
    确保文件名唯一，如果已存在则添加数字后缀
    
    Args:
        file_path: 文件路径
        
    Returns:
        str: 唯一的文件路径
    """
    if not os.path.exists(file_path):
        return file_path
    
    base, ext = os.path.splitext(file_path)
    counter = 1
    
    while True:
        new_path = f"{base}_{counter}{ext}"
        if not os.path.exists(new_path):
            return new_path
        counter += 1
