from PyQt5.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QVBoxLayout, QHBoxLayout, 
    QPushButton, QFileDialog, QListWidget, QProgressBar, QMessageBox,
    QLabel, QSplitter, QTextEdit, QGroupBox, QFormLayout, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QAction, QMenu,
    QMenuBar, QToolBar, QStatusBar, QTreeWidget, QTreeWidgetItem,
    QComboBox, QDialog, QInputDialog, QColorDialog, QFontDialog,
    QDockWidget, QMessageBox, QSpinBox, QScrollArea, QDateEdit
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QSize, QDate
from PyQt5.QtGui import QIcon, QFont, QColor
import os
import sys

# 导入自定义模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.ocr.ocr_processor import OCRProcessor
from src.ai.ai_processor import AIProcessor
from src.database.db_manager import DatabaseManager
from src.config.config_manager import ConfigManager
from src.utils.file_utils import (
    get_pdf_files, save_json, generate_word_report,
    get_file_name_without_extension, ensure_unique_filename
)
import datetime
from docx import Document

class OCRThread(QThread):
    """
    OCR处理线程
    """
    progress_updated = pyqtSignal(int, str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, file_paths, ocr_processor):
        super().__init__()
        self.file_paths = file_paths
        self.ocr_processor = ocr_processor
    
    def run(self):
        try:
            results = {}
            total_files = len(self.file_paths)
            
            for index, file_path in enumerate(self.file_paths):
                file_name = os.path.basename(file_path)
                self.progress_updated.emit(int((index + 1) / total_files * 100), f"正在处理: {file_name}")
                
                result = self.ocr_processor.ocr_file(file_path)
                if result:
                    text = self.ocr_processor.extract_text_from_result(result)
                    results[file_name] = {
                        'path': file_path,
                        'text': text
                    }
                else:
                    results[file_name] = {
                        'path': file_path,
                        'text': '',
                        'error': 'OCR处理失败'
                    }
                
                # 发送进度更新
                self.progress_updated.emit(int((index + 1) / total_files * 100), f"已完成: {file_name}")
            
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))

class AIProcessThread(QThread):
    """
    AI处理线程
    """
    progress_updated = pyqtSignal(int, str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, ocr_results, ai_processor):
        super().__init__()
        self.ocr_results = ocr_results
        self.ai_processor = ai_processor
    
    def run(self):
        try:
            results = {}
            total_files = len(self.ocr_results)
            
            for index, (file_name, data) in enumerate(self.ocr_results.items()):
                if 'text' in data and data['text']:
                    self.progress_updated.emit(int((index + 1) / total_files * 100), f"正在分析: {file_name}")
                    
                    # 使用AI处理文本
                    ai_result = self.ai_processor.process_legal_text(data['text'], file_name)
                    if ai_result:
                        results[file_name] = {
                            'ocr_data': data,
                            'ai_data': ai_result
                        }
                    else:
                        results[file_name] = {
                            'ocr_data': data,
                            'error': 'AI处理失败'
                        }
                else:
                    results[file_name] = {
                        'ocr_data': data,
                        'error': '没有有效的OCR文本'
                    }
                
                # 发送进度更新
                self.progress_updated.emit(int((index + 1) / total_files * 100), f"已分析: {file_name}")
            
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))

class BatchImportTab(QWidget):
    """
    批量入库标签页
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.ocr_results = {}
        self.ai_results = {}
        self.selected_directory = ""
        self.init_ui()
    
    def init_ui(self):
        # 主布局
        main_layout = QVBoxLayout(self)
        
        # 目录选择区域
        dir_group = QGroupBox("选择文件夹")
        dir_layout = QHBoxLayout()
        
        self.dir_path_edit = QLineEdit()
        self.dir_path_edit.setReadOnly(True)
        select_dir_btn = QPushButton("浏览...")
        select_dir_btn.clicked.connect(self.select_directory)
        
        dir_layout.addWidget(self.dir_path_edit)
        dir_layout.addWidget(select_dir_btn)
        dir_group.setLayout(dir_layout)
        
        # 文件列表区域
        files_group = QGroupBox("PDF文件列表")
        files_layout = QVBoxLayout()
        
        self.file_list = QListWidget()
        files_layout.addWidget(self.file_list)
        files_group.setLayout(files_layout)
        
        # 按钮区域
        btn_layout = QHBoxLayout()
        
        self.batch_ocr_btn = QPushButton("批量OCR处理")
        self.batch_ocr_btn.clicked.connect(self.start_ocr_process)
        self.batch_ocr_btn.setEnabled(False)
        
        self.ai_process_btn = QPushButton("AI分析")
        self.ai_process_btn.clicked.connect(self.start_ai_process)
        self.ai_process_btn.setEnabled(False)
        
        self.import_btn = QPushButton("一键入库")
        self.import_btn.clicked.connect(self.import_to_database)
        self.import_btn.setEnabled(False)
        
        btn_layout.addWidget(self.batch_ocr_btn)
        btn_layout.addWidget(self.ai_process_btn)
        btn_layout.addWidget(self.import_btn)
        
        # 进度区域
        progress_group = QGroupBox("处理进度")
        progress_layout = QVBoxLayout()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.status_label = QLabel("就绪")
        
        progress_layout.addWidget(self.progress_bar)
        progress_layout.addWidget(self.status_label)
        progress_group.setLayout(progress_layout)
        
        # 结果显示区域
        results_group = QGroupBox("处理结果")
        results_layout = QVBoxLayout()
        
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        results_layout.addWidget(self.result_text)
        results_group.setLayout(results_layout)
        
        # 添加到主布局
        main_layout.addWidget(dir_group)
        main_layout.addWidget(files_group)
        main_layout.addLayout(btn_layout)
        main_layout.addWidget(progress_group)
        main_layout.addWidget(results_group, 1)
    
    def select_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "选择文件夹")
        if directory:
            self.selected_directory = directory
            self.dir_path_edit.setText(directory)
            
            # 获取并显示PDF文件列表
            pdf_files = get_pdf_files(directory)
            self.file_list.clear()
            for file_path in pdf_files:
                self.file_list.addItem(os.path.basename(file_path))
            
            # 启用批量OCR按钮
            self.batch_ocr_btn.setEnabled(len(pdf_files) > 0)
            
            # 重置结果
            self.ocr_results = {}
            self.ai_results = {}
            self.ai_process_btn.setEnabled(False)
            self.import_btn.setEnabled(False)
            self.result_text.clear()
    
    def start_ocr_process(self):
        # 检查OCR服务连接
        config = ConfigManager()
        ocr_base_url = config.get('ocr.base_url', 'http://127.0.0.1:1224')
        ocr_processor = OCRProcessor(base_url=ocr_base_url)
        
        if not ocr_processor.check_connection():
            QMessageBox.critical(self, "连接失败", "无法连接到Umi-OCR服务，请确保服务已启动并运行在指定地址。")
            return
        
        # 获取文件路径列表
        pdf_files = get_pdf_files(self.selected_directory)
        if not pdf_files:
            QMessageBox.warning(self, "警告", "所选文件夹中没有PDF文件。")
            return
        
        # 禁用按钮
        self.batch_ocr_btn.setEnabled(False)
        self.ai_process_btn.setEnabled(False)
        self.import_btn.setEnabled(False)
        
        # 启动OCR线程
        self.ocr_thread = OCRThread(pdf_files, ocr_processor)
        self.ocr_thread.progress_updated.connect(self.update_progress)
        self.ocr_thread.finished.connect(self.ocr_process_finished)
        self.ocr_thread.error.connect(self.show_error)
        self.ocr_thread.start()
    
    def start_ai_process(self):
        # 检查AI服务配置
        config = ConfigManager()
        api_key = config.get('ai.api_key', '')
        ai_base_url = config.get('ai.base_url', 'https://api.deepseek.com/v1')
        
        if not api_key:
            QMessageBox.warning(self, "配置缺失", "DeepSeek API密钥未设置，请在系统设置中配置。")
            return
        
        ai_processor = AIProcessor(api_key=api_key, base_url=ai_base_url)
        
        # 检查连接
        if not ai_processor.check_connection():
            QMessageBox.critical(self, "连接失败", "无法连接到DeepSeek API服务，请检查API密钥。")
            return
        
        # 禁用按钮
        self.batch_ocr_btn.setEnabled(False)
        self.ai_process_btn.setEnabled(False)
        self.import_btn.setEnabled(False)
        
        # 启动AI线程
        self.ai_thread = AIProcessThread(self.ocr_results, ai_processor)
        self.ai_thread.progress_updated.connect(self.update_progress)
        self.ai_thread.finished.connect(self.ai_process_finished)
        self.ai_thread.error.connect(self.show_error)
        self.ai_thread.start()
    
    def import_to_database(self):
        if not self.ai_results:
            QMessageBox.warning(self, "警告", "没有可导入的AI分析结果。")
            return
        
        try:
            # 初始化数据库连接
            config = ConfigManager()
            db_path = config.get('database.path')
            db_manager = DatabaseManager(db_path)
            
            imported_count = 0
            
            for file_name, data in self.ai_results.items():
                if 'ai_data' in data:
                    ai_data = data['ai_data']
                    file_path = data['ocr_data']['path']
                    
                    # 处理新版AI返回格式
                    if 'case_info' in ai_data:
                        case_info = ai_data['case_info']
                        parties = ai_data['parties']
                        evidence_list = ai_data['evidences'] if 'evidences' in ai_data else ai_data['evidence']
                    else:
                        # 兼容旧版格式
                        case_info = ai_data
                        parties = {
                            'plaintiffs': ai_data.get('plaintiffs', []),
                            'defendants': ai_data.get('defendants', []),
                            'third_parties': ai_data.get('third_parties', [])
                        }
                        evidence_list = ai_data.get('evidences', [])
                    
                    # 构建当事人基本情况汇总文本
                    def build_parties_summary(parties_list):
                        summaries = []
                        for party in parties_list:
                            if isinstance(party, dict):
                                name = party.get('name', '未知')
                                gender = f"性别: {party.get('gender', '未知')}"
                                age = f"年龄: {party.get('age', '未知')}"
                                address = f"地址: {party.get('address', '未知')}"
                                summaries.append(f"{name} ({gender}, {age}, {address})")
                            else:
                                summaries.append(str(party))
                        return '; '.join(summaries)
                    
                    # 准备案件完整数据
                    case_data = {
                        'case_name': case_info.get('case_name', '未命名案件'),
                        'case_type': case_info.get('case_type', ''),
                        'case_number': case_info.get('case_number', ''),  # 案号
                        'litigation_request': case_info.get('litigation_request', ''),
                        'facts_reasons': case_info.get('facts_reasons', ''),
                        'jurisdiction_court': case_info.get('jurisdiction_court', ''),
                        'judgment_date': case_info.get('judgment_date'),
                        'judgment_result': case_info.get('judgment_result', ''),
                        'dispute_focus': case_info.get('dispute_focus', ''),  # 争议焦点
                        'trial_procedure': case_info.get('trial_procedure', ''),
                        'applicable_law': case_info.get('applicable_law', ''),
                        'plaintiff_basic_info': build_parties_summary(parties.get('plaintiffs', [])),
                        'defendant_basic_info': build_parties_summary(parties.get('defendants', [])),
                        'third_party_basic_info': build_parties_summary(parties.get('third_parties', []))
                    }
                    
                    # 插入案件信息
                    case_id = db_manager.insert_case(case_data)
                    
                    if case_id:
                        # 插入原告信息
                        for plaintiff in parties.get('plaintiffs', []):
                            if isinstance(plaintiff, dict):
                                plaintiff_data = {
                                    'name': plaintiff.get('name', '未知原告'),
                                    'gender': plaintiff.get('gender', ''),
                                    'age': plaintiff.get('age', ''),
                                    'id_card': plaintiff.get('id_card', ''),
                                    'address': plaintiff.get('address', ''),
                                    'contact_info': plaintiff.get('contact_info', ''),
                                    'legal_representative': plaintiff.get('legal_representative', ''),
                                    'legal_representative_position': plaintiff.get('legal_representative_position', ''),
                                    'agent_name': plaintiff.get('agent_name', ''),
                                    'agent_type': plaintiff.get('agent_type', ''),
                                    'agent_contact': plaintiff.get('agent_contact', '')
                                }
                            else:
                                # 兼容字符串格式
                                plaintiff_data = {
                                    'name': str(plaintiff),
                                    'gender': '',
                                    'age': '',
                                    'id_card': '',
                                    'address': '',
                                    'contact_info': ''
                                }
                            db_manager.insert_party(case_id, '原告', plaintiff_data)
                        
                        # 插入被告信息
                        for defendant in parties.get('defendants', []):
                            if isinstance(defendant, dict):
                                defendant_data = {
                                    'name': defendant.get('name', '未知被告'),
                                    'gender': defendant.get('gender', ''),
                                    'age': defendant.get('age', ''),
                                    'id_card': defendant.get('id_card', ''),
                                    'address': defendant.get('address', ''),
                                    'contact_info': defendant.get('contact_info', ''),
                                    'legal_representative': defendant.get('legal_representative', ''),
                                    'legal_representative_position': defendant.get('legal_representative_position', ''),
                                    'agent_name': defendant.get('agent_name', ''),
                                    'agent_type': defendant.get('agent_type', ''),
                                    'agent_contact': defendant.get('agent_contact', '')
                                }
                            else:
                                # 兼容字符串格式
                                defendant_data = {
                                    'name': str(defendant),
                                    'gender': '',
                                    'age': '',
                                    'id_card': '',
                                    'address': '',
                                    'contact_info': ''
                                }
                            db_manager.insert_party(case_id, '被告', defendant_data)
                        
                        # 插入第三人信息
                        for third_party in parties.get('third_parties', []):
                            if isinstance(third_party, dict):
                                third_party_data = {
                                    'name': third_party.get('name', '未知第三人'),
                                    'gender': third_party.get('gender', ''),
                                    'age': third_party.get('age', ''),
                                    'id_card': third_party.get('id_card', ''),
                                    'address': third_party.get('address', ''),
                                    'contact_info': third_party.get('contact_info', ''),
                                    'legal_representative': third_party.get('legal_representative', ''),
                                    'legal_representative_position': third_party.get('legal_representative_position', ''),
                                    'agent_name': third_party.get('agent_name', ''),
                                    'agent_type': third_party.get('agent_type', ''),
                                    'agent_contact': third_party.get('agent_contact', '')
                                }
                            else:
                                # 兼容字符串格式
                                third_party_data = {
                                    'name': str(third_party),
                                    'gender': '',
                                    'age': '',
                                    'id_card': '',
                                    'address': '',
                                    'contact_info': ''
                                }
                            db_manager.insert_party(case_id, '第三人', third_party_data)
                        
                        # 插入证据信息
                        for evidence in evidence_list:
                            evidence_data = {
                                'evidence_name': evidence.get('evidence_name', '未命名证据'),
                                'evidence_type': evidence.get('evidence_type', ''),
                                'evidence_path': file_path,
                                'prove_object': evidence.get('prove_object', ''),
                                'evidence_content': evidence.get('evidence_content', ''),
                                'provider': evidence.get('provider', ''),
                                'collection_time': evidence.get('collection_time'),
                                'examination_result': evidence.get('examination_result', ''),
                                'court_recognized': evidence.get('court_recognized', False)
                            }
                            db_manager.insert_evidence(case_id, evidence_data)
                        
                        # 保存诉讼文件信息
                        db_manager.insert_document(case_id, '判决书', file_path)
                        
                        # 生成并保存JSON和Word文件
                        json_file_path = os.path.join(
                            self.selected_directory, 
                            f"{get_file_name_without_extension(file_name)}_案件信息.json"
                        )
                        json_file_path = ensure_unique_filename(json_file_path)
                        save_json(ai_data, json_file_path)
                        
                        word_file_path = os.path.join(
                            self.selected_directory, 
                            f"{get_file_name_without_extension(file_name)}_案件信息.docx"
                        )
                        word_file_path = ensure_unique_filename(word_file_path)
                        generate_word_report(ai_data, word_file_path)
                        
                        imported_count += 1
            
            db_manager.close()
            
            self.result_text.append(f"\n已成功导入 {imported_count} 个案件到数据库。")
            QMessageBox.information(self, "导入成功", f"已成功导入 {imported_count} 个案件到数据库。")
        
        except Exception as e:
            self.result_text.append(f"\n导入数据库时出错: {str(e)}")
            QMessageBox.critical(self, "导入失败", f"导入数据库时出错: {str(e)}")
    
    def update_progress(self, value, status):
        self.progress_bar.setValue(value)
        self.status_label.setText(status)
    
    def ocr_process_finished(self, results):
        self.ocr_results = results
        
        # 更新结果文本
        self.result_text.clear()
        
        # 创建合并的OCR结果数据
        merged_ocr_data = {}
        success_count = 0
        
        for file_name, data in results.items():
            if 'error' in data:
                self.result_text.append(f"文件: {file_name} - 错误: {data['error']}")
            else:
                # 提取文件名（不含扩展名）作为标题
                title = get_file_name_without_extension(file_name)
                text = data.get('text', '')
                
                # 添加到合并数据
                merged_ocr_data[title] = text
                
                # 显示预览
                text_preview = text[:200] + "..." if text and len(text) > 200 else text
                self.result_text.append(f"文件: {file_name} - OCR成功")
                self.result_text.append(f"预览: {text_preview}\n")
                
                success_count += 1
        
        # 保存合并的OCR结果到JSON文件
        if merged_ocr_data:
            try:
                # 生成保存路径
                output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "test_output")
                os.makedirs(output_dir, exist_ok=True)
                
                # 保存JSON文件
                json_path = os.path.join(output_dir, "合并OCR结果.json")
                if save_json(merged_ocr_data, json_path):
                    self.result_text.append(f"\n✅ 已保存合并OCR结果到: {json_path}")
                
                # 生成Word报告
                word_doc = Document()
                word_doc.add_heading('OCR识别结果汇总报告', 0)
                word_doc.add_paragraph(f'生成时间: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
                word_doc.add_paragraph()
                
                # 添加每个文件的OCR内容
                for title, content in merged_ocr_data.items():
                    word_doc.add_heading(title, level=1)
                    word_doc.add_paragraph(content if content else "[无内容]")
                    word_doc.add_page_break()
                
                # 保存Word文件
                word_path = os.path.join(output_dir, "合并OCR结果.docx")
                word_doc.save(word_path)
                self.result_text.append(f"✅ 已生成Word报告到: {word_path}")
                
            except Exception as e:
                self.result_text.append(f"\n❌ 保存结果文件时出错: {str(e)}")
        
        self.result_text.append(f"\n📊 OCR处理完成: 成功{success_count}/{len(results)}个文件")
        
        # 启用AI处理按钮
        self.ai_process_btn.setEnabled(success_count > 0)
        self.batch_ocr_btn.setEnabled(True)
    
    def ai_process_finished(self, results):
        self.ai_results = results
        
        # 数据库字段定义（根据需求提取的所有字段）
        database_fields = {
            'case_name': '案件名称',
            'case_type': '案由',
            'case_number': '案号',
            'litigation_request': '诉讼请求',
            'facts_reasons': '事实理由',
            'jurisdiction_court': '管辖法院',
            'dispute_focus': '争议焦点',
            'judgment_result': '判决结果',
            'plaintiffs': '原告信息',
            'defendants': '被告信息',
            'third_parties': '第三人信息',
            'evidences': '证据信息',
            'applicable_law': '适用法律',
            'judgment_date': '判决日期',
            'trial_process': '审理过程'
        }
        
        # 更新结果文本
        self.result_text.append("\n=== AI分析结果详情 ===\n")
        
        # 创建合并的AI分析结果数据
        merged_ai_data = {}
        success_count = 0
        
        for file_name, data in results.items():
            title = get_file_name_without_extension(file_name)
            
            if 'error' in data:
                self.result_text.append(f"文件: {file_name} - 错误: {data['error']}\n")
                merged_ai_data[title] = {'error': data['error']}
            elif 'ai_data' in data:
                ai_data = data['ai_data']
                self.result_text.append(f"\n📄 文件: {file_name} - AI分析结果")
                
                # 详细显示每个字段的提取情况
                extracted_data = {}
                extracted_count = 0
                total_fields = len(database_fields)
                
                for field_key, field_name in database_fields.items():
                    value = ai_data.get(field_key)
                    # 判断字段是否有有效数据
                    has_value = bool(value)
                    if isinstance(value, (list, dict)):
                        has_value = bool(len(value) > 0 if isinstance(value, list) else len(value.keys()) > 0)
                    
                    if has_value:
                        extracted_count += 1
                        status = "✅"
                        # 为复杂类型生成可读的预览
                        if isinstance(value, list):
                            preview = f"[{len(value)}个项目]"
                            if len(value) > 0 and isinstance(value[0], dict):
                                first_item = value[0]
                                if 'name' in first_item:
                                    preview += f" 第一个: {first_item['name']}"
                        elif isinstance(value, dict):
                            preview = f"{{{len(value)}个属性}}"
                        else:
                            preview = str(value)[:100] + "..." if len(str(value)) > 100 else str(value)
                    else:
                        status = "❌"
                        preview = "未提取到"
                    
                    self.result_text.append(f"  {status} {field_name}: {preview}")
                    extracted_data[field_key] = value if has_value else None
                
                # 显示提取统计
                extraction_rate = (extracted_count / total_fields * 100) if total_fields > 0 else 0
                self.result_text.append(f"\n  📊 提取统计: 成功{extracted_count}/{total_fields}个字段 ({extraction_rate:.1f}%)")
                
                # 添加到合并数据
                merged_ai_data[title] = extracted_data
                success_count += 1
        
        # 保存合并的AI分析结果
        if merged_ai_data:
            try:
                output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "test_output")
                ai_json_path = os.path.join(output_dir, "合并AI分析结果.json")
                if save_json(merged_ai_data, ai_json_path):
                    self.result_text.append(f"\n✅ 已保存合并AI分析结果到: {ai_json_path}")
            except Exception as e:
                self.result_text.append(f"\n❌ 保存AI分析结果时出错: {str(e)}")
        
        self.result_text.append(f"\n📊 AI分析完成: 成功{success_count}/{len(results)}个文件")
        
        # 启用一键入库按钮
        self.import_btn.setEnabled(success_count > 0)
        self.batch_ocr_btn.setEnabled(True)
        self.ai_process_btn.setEnabled(True)
    
    def show_error(self, error_message):
        self.result_text.append(f"\n错误: {error_message}")
        QMessageBox.critical(self, "处理失败", error_message)
        
        # 重新启用按钮
        self.batch_ocr_btn.setEnabled(True)
        if self.ocr_results:
            self.ai_process_btn.setEnabled(True)
        if self.ai_results:
            self.import_btn.setEnabled(True)

class CRUDTab(QWidget):
    """
    案件管理标签页（CRUD功能）
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.db_manager = None
        self.init_ui()
    
    def init_ui(self):
        # 主布局
        main_layout = QVBoxLayout(self)
        
        # 搜索和按钮区域
        search_layout = QHBoxLayout()
        
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索案件名称、案号、争议焦点...")
        search_btn = QPushButton("搜索")
        search_btn.clicked.connect(self.search_cases)
        
        refresh_btn = QPushButton("刷新列表")
        refresh_btn.clicked.connect(self.load_cases)
        
        add_btn = QPushButton("新增案件")
        add_btn.clicked.connect(self.add_case)
        
        search_layout.addWidget(self.search_edit)
        search_layout.addWidget(search_btn)
        search_layout.addWidget(refresh_btn)
        search_layout.addWidget(add_btn)
        
        # 案件列表表格
        self.cases_table = QTableWidget()
        # 设置为用户要求的列数和顺序
        self.cases_table.setColumnCount(18)
        self.cases_table.setHorizontalHeaderLabels([
            'ID', '创建时间', '案件名称', '原告信息', '被告信息', '第三人信息', 
            '案由', '诉讼请求', '事实理由', '管辖法院', '证据组', '争议焦点', '法律适用', 
            '案号', '开庭情况', '判决或调解情况', '办案小结', '更新时间'
        ])
        
        # 设置表格列宽 - 统一所有列的宽度
        header = self.cases_table.horizontalHeader()
        # 为所有列设置统一的固定宽度
        for i in range(18):
            header.setSectionResizeMode(i, QHeaderView.Fixed)
            # 设置统一的列宽为120像素
            self.cases_table.setColumnWidth(i, 120)
        
        # 设置表格选择行为，确保可以选择行
        self.cases_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.cases_table.setSelectionMode(QTableWidget.SingleSelection)
        
        # 表格右键菜单
        self.cases_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.cases_table.customContextMenuRequested.connect(self.show_table_context_menu)
        
        # 底部按钮区域
        btn_layout = QHBoxLayout()
        
        edit_btn = QPushButton("编辑案件")
        edit_btn.clicked.connect(self.edit_case)
        
        delete_btn = QPushButton("删除案件")
        delete_btn.clicked.connect(self.delete_case)
        
        btn_layout.addWidget(edit_btn)
        btn_layout.addWidget(delete_btn)
        btn_layout.addStretch()
        
        # 添加所有组件到主布局
        main_layout.addLayout(search_layout)
        main_layout.addWidget(self.cases_table, 1)
        main_layout.addLayout(btn_layout)
        
        # 初始化数据库连接
        self.init_db()

    def init_db(self):
        try:
            config = ConfigManager()
            db_path = config.get('database.path')
            self.db_manager = DatabaseManager(db_path)
            
            # 检查是否有任何案件记录，如果没有则创建默认记录
            cases = self.db_manager.get_all_cases()
            if not cases:
                self.create_default_case()
                
            self.load_cases()
        except Exception as e:
            QMessageBox.critical(self, "数据库错误", f"初始化数据库时出错: {str(e)}")
            
    def create_default_case(self):
        # 创建默认案件记录，所有字段值为"一"
        try:
            default_case = {
                'case_name': '一',
                'case_number': '一',
                'case_type': '一',
                'litigation_request': '一',
                'court': '一',
                'dispute_focus': '一',
                'plaintiff_info': '一',
                'defendant_info': '一',
                'third_party_info': '一',
                'legal_issues': '一',
                'evidence_list': '一',
                'case_summary': '一',
                'legal_analysis': '一',
                'judgment_trend': '一'
            }
            
            # 调用正确的添加案件方法
            case_id = self.db_manager.insert_case(default_case)
            print(f"已创建默认案件记录，ID: {case_id}")
        except Exception as e:
            print(f"创建默认案件记录失败: {str(e)}")

    def load_cases(self):
        if not self.db_manager:
            return
        
        try:
            cases = self.db_manager.get_all_cases()
            self.cases_table.setRowCount(len(cases))
            
            for row, case in enumerate(cases):
                # 确保case是足够长的元组
                while len(case) < 17:  # 确保至少有17个元素（索引0-16）
                    case = case + (None,)
                
                # 1. ID (索引0)
                self.cases_table.setItem(row, 0, QTableWidgetItem(str(case[0])))
                
                # 2. 创建时间 (索引1)
                self.cases_table.setItem(row, 1, QTableWidgetItem(case[1] or ''))
                
                # 3. 案件名称 (索引2)
                self.cases_table.setItem(row, 2, QTableWidgetItem(case[2] or ''))
                
                # 4. 原告信息 (索引3)
                plaintiff_text = case[3][:50] + '...' if case[3] and len(case[3]) > 50 else (case[3] or '')
                self.cases_table.setItem(row, 3, QTableWidgetItem(plaintiff_text))
                
                # 5. 被告信息 (索引4)
                defendant_text = case[4][:50] + '...' if case[4] and len(case[4]) > 50 else (case[4] or '')
                self.cases_table.setItem(row, 4, QTableWidgetItem(defendant_text))
                
                # 6. 第三人信息 (索引5)
                third_party_text = case[5][:50] + '...' if case[5] and len(case[5]) > 50 else (case[5] or '')
                self.cases_table.setItem(row, 5, QTableWidgetItem(third_party_text))
                
                # 7. 案由 (索引6)
                self.cases_table.setItem(row, 6, QTableWidgetItem(case[6] or ''))
                
                # 8. 诉讼请求 (索引7)
                request_text = case[7][:50] + '...' if case[7] and len(case[7]) > 50 else (case[7] or '')
                self.cases_table.setItem(row, 7, QTableWidgetItem(request_text))
                
                # 9. 事实理由 (索引8)
                facts_text = case[8][:50] + '...' if case[8] and len(case[8]) > 50 else (case[8] or '')
                self.cases_table.setItem(row, 8, QTableWidgetItem(facts_text))
                
                # 10. 管辖法院 (索引9)
                self.cases_table.setItem(row, 9, QTableWidgetItem(case[9] or ''))
                
                # 11. 证据组 (需要从evidences表获取)
                try:
                    evidences = self.db_manager.get_evidences_by_case_id(case[0])
                    if evidences:
                        evidence_summary = f"{len(evidences)}组证据"
                        self.cases_table.setItem(row, 10, QTableWidgetItem(evidence_summary))
                    else:
                        self.cases_table.setItem(row, 10, QTableWidgetItem('无'))
                except:
                    self.cases_table.setItem(row, 10, QTableWidgetItem(''))
                
                # 12. 争议焦点 (索引10)
                focus_text = case[10][:50] + '...' if case[10] and len(case[10]) > 50 else (case[10] or '')
                self.cases_table.setItem(row, 11, QTableWidgetItem(focus_text))
                
                # 13. 法律适用 (索引11)
                law_text = case[11][:50] + '...' if case[11] and len(case[11]) > 50 else (case[11] or '')
                self.cases_table.setItem(row, 12, QTableWidgetItem(law_text))
                
                # 14. 案号 (索引12)
                self.cases_table.setItem(row, 13, QTableWidgetItem(case[12] or ''))
                
                # 15. 开庭情况 (索引13)
                self.cases_table.setItem(row, 14, QTableWidgetItem(case[13] or ''))
                
                # 16. 判决或调解情况 (索引14)
                judgment_text = case[14][:50] + '...' if case[14] and len(case[14]) > 50 else (case[14] or '')
                self.cases_table.setItem(row, 15, QTableWidgetItem(judgment_text))
                
                # 17. 办案小结 (索引15)
                summary_text = case[15][:50] + '...' if case[15] and len(case[15]) > 50 else (case[15] or '')
                self.cases_table.setItem(row, 16, QTableWidgetItem(summary_text))
                
                # 18. 更新时间 (索引16)
                self.cases_table.setItem(row, 17, QTableWidgetItem(case[16] or ''))
                
        except Exception as e:
            print(f"加载案件列表详细错误: {str(e)}")  # 添加控制台打印以调试
            QMessageBox.critical(self, "加载错误", f"加载案件列表时出错: {str(e)}")

    def search_cases(self):
        if not self.db_manager:
            return
        
        search_text = self.search_edit.text()
        if not search_text:
            self.load_cases()
            return
        
        try:
            # 使用优化后的多字段搜索方法
            cases = self.db_manager.search_cases_by_keyword(search_text)
            
            self.cases_table.setRowCount(len(cases))
            
            for row, case in enumerate(cases):
                # 确保case是足够长的元组
                while len(case) < 17:  # 确保至少有17个元素（索引0-16）
                    case = case + (None,)
                
                # 1. ID (索引0)
                self.cases_table.setItem(row, 0, QTableWidgetItem(str(case[0])))
                
                # 2. 创建时间 (索引1)
                self.cases_table.setItem(row, 1, QTableWidgetItem(case[1] or ''))
                
                # 3. 案件名称 (索引2)
                self.cases_table.setItem(row, 2, QTableWidgetItem(case[2] or ''))
                
                # 4. 原告信息 (索引3)
                plaintiff_text = case[3][:50] + '...' if case[3] and len(case[3]) > 50 else (case[3] or '')
                self.cases_table.setItem(row, 3, QTableWidgetItem(plaintiff_text))
                
                # 5. 被告信息 (索引4)
                defendant_text = case[4][:50] + '...' if case[4] and len(case[4]) > 50 else (case[4] or '')
                self.cases_table.setItem(row, 4, QTableWidgetItem(defendant_text))
                
                # 6. 第三人信息 (索引5)
                third_party_text = case[5][:50] + '...' if case[5] and len(case[5]) > 50 else (case[5] or '')
                self.cases_table.setItem(row, 5, QTableWidgetItem(third_party_text))
                
                # 7. 案由 (索引6)
                self.cases_table.setItem(row, 6, QTableWidgetItem(case[6] or ''))
                
                # 8. 诉讼请求 (索引7)
                request_text = case[7][:50] + '...' if case[7] and len(case[7]) > 50 else (case[7] or '')
                self.cases_table.setItem(row, 7, QTableWidgetItem(request_text))
                
                # 9. 事实理由 (索引8)
                facts_text = case[8][:50] + '...' if case[8] and len(case[8]) > 50 else (case[8] or '')
                self.cases_table.setItem(row, 8, QTableWidgetItem(facts_text))
                
                # 10. 管辖法院 (索引9)
                self.cases_table.setItem(row, 9, QTableWidgetItem(case[9] or ''))
                
                # 11. 证据组 (需要从evidences表获取)
                try:
                    evidences = self.db_manager.get_evidences_by_case_id(case[0])
                    if evidences:
                        evidence_summary = f"{len(evidences)}组证据"
                        self.cases_table.setItem(row, 10, QTableWidgetItem(evidence_summary))
                    else:
                        self.cases_table.setItem(row, 10, QTableWidgetItem('无'))
                except:
                    self.cases_table.setItem(row, 10, QTableWidgetItem(''))
                
                # 12. 争议焦点 (索引10)
                focus_text = case[10][:50] + '...' if case[10] and len(case[10]) > 50 else (case[10] or '')
                self.cases_table.setItem(row, 11, QTableWidgetItem(focus_text))
                
                # 13. 法律适用 (索引11)
                law_text = case[11][:50] + '...' if case[11] and len(case[11]) > 50 else (case[11] or '')
                self.cases_table.setItem(row, 12, QTableWidgetItem(law_text))
                
                # 14. 案号 (索引12)
                self.cases_table.setItem(row, 13, QTableWidgetItem(case[12] or ''))
                
                # 15. 开庭情况 (索引13)
                self.cases_table.setItem(row, 14, QTableWidgetItem(case[13] or ''))
                
                # 16. 判决或调解情况 (索引14)
                judgment_text = case[14][:50] + '...' if case[14] and len(case[14]) > 50 else (case[14] or '')
                self.cases_table.setItem(row, 15, QTableWidgetItem(judgment_text))
                
                # 17. 办案小结 (索引15)
                summary_text = case[15][:50] + '...' if case[15] and len(case[15]) > 50 else (case[15] or '')
                self.cases_table.setItem(row, 16, QTableWidgetItem(summary_text))
                
                # 18. 更新时间 (索引16)
                self.cases_table.setItem(row, 17, QTableWidgetItem(case[16] or ''))
        except Exception as e:
            QMessageBox.critical(self, "搜索错误", f"搜索案件时出错: {str(e)}")

    def get_selected_case_id(self):
        selected_rows = self.cases_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "警告", "请先选择一个案件。")
            return None
        
        row = selected_rows[0].row()
        case_id = int(self.cases_table.item(row, 0).text())
        return case_id

    def add_case(self):
        """
        新增案件
        """
        if not self.db_manager:
            QMessageBox.warning(self, "警告", "数据库连接未初始化")
            return
        
        dialog = CaseDetailDialog(self, db_manager=self.db_manager)
        if dialog.exec_() == QDialog.Accepted:
            self.load_cases()
    
    def edit_case(self):
        """
        编辑案件
        """
        case_id = self.get_selected_case_id()
        if not case_id or not self.db_manager:
            return
        
        dialog = CaseDetailDialog(self, case_id=case_id, db_manager=self.db_manager)
        if dialog.exec_() == QDialog.Accepted:
            self.load_cases()
    


    def show_table_context_menu(self, position):
        menu = QMenu()
        
        edit_action = QAction("编辑案件", self)
        edit_action.triggered.connect(self.edit_case)
        
        delete_action = QAction("删除案件", self)
        delete_action.triggered.connect(self.delete_case)
        
        menu.addAction(edit_action)
        menu.addAction(delete_action)
        
        menu.exec_(self.cases_table.viewport().mapToGlobal(position))
    
    def closeEvent(self, event):
        if self.db_manager:
            self.db_manager.close()
        event.accept()
    
    def delete_case(self):
        """
        删除案件
        """
        case_id = self.get_selected_case_id()
        if not case_id or not self.db_manager:
            return
        
        # 获取案件名称用于确认消息
        try:
            case = self.db_manager.get_case_by_id(case_id)
            case_name = case[1] if case else f"ID: {case_id}"
            
            # 显示确认对话框
            reply = QMessageBox.question(
                self, 
                "确认删除", 
                f"确定要删除案件 '{case_name}' 吗？\n删除后相关的当事人、证据和诉讼文件也将被删除。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                if self.db_manager.delete_case(case_id):
                    QMessageBox.information(self, "成功", "案件删除成功")
                    self.load_cases()  # 重新加载表格数据
                else:
                    QMessageBox.critical(self, "错误", "案件删除失败")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"删除案件失败: {str(e)}")

class SettingsDialog(QDialog):
    """
    系统设置对话框
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = ConfigManager()
        self.setWindowTitle("系统设置")
        self.resize(600, 400)
        self.init_ui()
    
    def init_ui(self):
        # 主布局
        main_layout = QVBoxLayout(self)
        
        # 标签页
        self.tab_widget = QTabWidget()
        
        # AI设置标签
        ai_tab = QWidget()
        ai_layout = QFormLayout()
        
        self.ai_api_key_edit = QLineEdit()
        self.ai_api_key_edit.setEchoMode(QLineEdit.Password)
        self.ai_api_key_edit.setText(self.config.get('ai.api_key', ''))
        
        self.ai_base_url_edit = QLineEdit()
        self.ai_base_url_edit.setText(self.config.get('ai.base_url', 'https://api.deepseek.com/v1'))
        
        test_ai_btn = QPushButton("测试连接")
        test_ai_btn.clicked.connect(self.test_ai_connection)
        
        ai_layout.addRow("DeepSeek API密钥:", self.ai_api_key_edit)
        ai_layout.addRow("API基础URL:", self.ai_base_url_edit)
        ai_layout.addWidget(test_ai_btn)
        ai_tab.setLayout(ai_layout)
        
        # OCR设置标签
        ocr_tab = QWidget()
        ocr_layout = QFormLayout()
        
        self.ocr_base_url_edit = QLineEdit()
        self.ocr_base_url_edit.setText(self.config.get('ocr.base_url', 'http://127.0.0.1:1224'))
        
        test_ocr_btn = QPushButton("测试连接")
        test_ocr_btn.clicked.connect(self.test_ocr_connection)
        
        ocr_layout.addRow("Umi-OCR服务地址:", self.ocr_base_url_edit)
        ocr_layout.addWidget(test_ocr_btn)
        ocr_tab.setLayout(ocr_layout)
        
        # 数据库设置标签
        db_tab = QWidget()
        db_layout = QFormLayout()
        
        self.db_path_edit = QLineEdit()
        self.db_path_edit.setText(self.config.get('database.path'))
        self.db_path_edit.setReadOnly(True)
        
        select_db_btn = QPushButton("选择数据库文件")
        select_db_btn.clicked.connect(self.select_db_file)
        
        db_layout.addRow("数据库文件路径:", self.db_path_edit)
        db_layout.addWidget(select_db_btn)
        db_tab.setLayout(db_layout)
        
        # 添加标签页
        self.tab_widget.addTab(ai_tab, "AI设置")
        self.tab_widget.addTab(ocr_tab, "OCR设置")
        self.tab_widget.addTab(db_tab, "数据库设置")
        
        # 按钮区域
        btn_layout = QHBoxLayout()
        
        save_btn = QPushButton("保存")
        save_btn.clicked.connect(self.save_settings)
        
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        
        reset_btn = QPushButton("恢复默认")
        reset_btn.clicked.connect(self.reset_settings)
        
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(reset_btn)
        
        # 添加到主布局
        main_layout.addWidget(self.tab_widget)
        main_layout.addLayout(btn_layout)
    
    def test_ai_connection(self):
        api_key = self.ai_api_key_edit.text()
        base_url = self.ai_base_url_edit.text()
        
        if not api_key:
            QMessageBox.warning(self, "警告", "请输入API密钥。")
            return
        
        processor = AIProcessor(api_key=api_key, base_url=base_url)
        
        if processor.check_connection():
            QMessageBox.information(self, "连接成功", "DeepSeek API连接测试成功。")
        else:
            QMessageBox.critical(self, "连接失败", "DeepSeek API连接测试失败，请检查API密钥和URL。")
    
    def test_ocr_connection(self):
        base_url = self.ocr_base_url_edit.text()
        
        processor = OCRProcessor(base_url=base_url)
        
        if processor.check_connection():
            QMessageBox.information(self, "连接成功", "Umi-OCR服务连接测试成功。")
        else:
            QMessageBox.critical(self, "连接失败", "Umi-OCR服务连接测试失败，请确保服务已启动并运行在指定地址。")
    
    def select_db_file(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, 
            "选择数据库文件", 
            self.db_path_edit.text(), 
            "SQLite数据库 (*.db)"
        )
        
        if file_path:
            self.db_path_edit.setText(file_path)
    
    def save_settings(self):
        try:
            # 保存AI设置
            self.config.set('ai.api_key', self.ai_api_key_edit.text())
            self.config.set('ai.base_url', self.ai_base_url_edit.text())
            
            # 保存OCR设置
            self.config.set('ocr.base_url', self.ocr_base_url_edit.text())
            
            # 保存数据库设置
            self.config.set('database.path', self.db_path_edit.text())
            
            QMessageBox.information(self, "保存成功", "系统设置已成功保存。")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "保存失败", f"保存设置时出错: {str(e)}")
    
    def reset_settings(self):
        reply = QMessageBox.question(
            self, 
            "确认重置", 
            "确定要将所有设置恢复为默认值吗？",
            QMessageBox.Yes | QMessageBox.No, 
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.config.reset_to_default()
            
            # 更新界面
            self.ai_api_key_edit.setText(self.config.get('ai.api_key', ''))
            self.ai_base_url_edit.setText(self.config.get('ai.base_url', 'https://api.deepseek.com/v1'))
            self.ocr_base_url_edit.setText(self.config.get('ocr.base_url', 'http://127.0.0.1:1224'))
            self.db_path_edit.setText(self.config.get('database.path'))
            
            QMessageBox.information(self, "重置成功", "设置已恢复为默认值。")

class MainWindow(QMainWindow):
    """
    主窗口类
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("法律文件PDF-OCR-AI入库系统")
        self.resize(1200, 800)
        self.init_ui()
    
    def init_ui(self):
        # 创建菜单栏
        self.create_menu_bar()
        
        # 创建工具栏
        self.create_tool_bar()
        
        # 创建状态栏
        self.statusBar().showMessage("就绪")
        
        # 创建标签页
        self.tab_widget = QTabWidget()
        
        # 批量入库标签
        self.batch_import_tab = BatchImportTab(self)
        
        # 案件管理标签
        self.crud_tab = CRUDTab(self)
        
        # 添加标签页
        self.tab_widget.addTab(self.batch_import_tab, "批量入库")
        self.tab_widget.addTab(self.crud_tab, "案件管理")
        
        # 设置中央部件
        self.setCentralWidget(self.tab_widget)
    
    def create_menu_bar(self):
        # 文件菜单
        file_menu = self.menuBar().addMenu("文件")
        
        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 操作菜单
        operation_menu = self.menuBar().addMenu("操作")
        
        batch_import_action = QAction("批量入库", self)
        batch_import_action.triggered.connect(lambda: self.tab_widget.setCurrentIndex(0))
        operation_menu.addAction(batch_import_action)
        
        case_manage_action = QAction("案件管理", self)
        case_manage_action.triggered.connect(lambda: self.tab_widget.setCurrentIndex(1))
        operation_menu.addAction(case_manage_action)
        
        # 设置菜单
        settings_menu = self.menuBar().addMenu("设置")
        
        system_settings_action = QAction("系统设置", self)
        system_settings_action.triggered.connect(self.show_settings)
        settings_menu.addAction(system_settings_action)
        
        # 帮助菜单
        help_menu = self.menuBar().addMenu("帮助")
        
        about_action = QAction("关于", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
    
    def create_tool_bar(self):
        toolbar = QToolBar("工具栏", self)
        self.addToolBar(toolbar)
        
        # 批量入库按钮
        batch_import_btn = QAction("批量入库", self)
        batch_import_btn.triggered.connect(lambda: self.tab_widget.setCurrentIndex(0))
        toolbar.addAction(batch_import_btn)
        
        # 案件管理按钮
        case_manage_btn = QAction("案件管理", self)
        case_manage_btn.triggered.connect(lambda: self.tab_widget.setCurrentIndex(1))
        toolbar.addAction(case_manage_btn)
        
        # 分隔符
        toolbar.addSeparator()
        
        # 设置按钮
        settings_btn = QAction("设置", self)
        settings_btn.triggered.connect(self.show_settings)
        toolbar.addAction(settings_btn)
    
    def show_settings(self):
        dialog = SettingsDialog(self)
        dialog.exec_()
    
    def show_about(self):
        QMessageBox.about(
            self, 
            "关于", 
            "法律文件PDF-OCR-AI入库系统\n版本 1.0.0\n\n用于批量处理法律PDF文件，进行OCR识别和AI分析，然后入库管理。"
        )

if __name__ == "__main__":
    # 确保中文正常显示
    import sys
    from PyQt5.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


class CaseDetailDialog(QDialog):
    """
    案件详情编辑对话框
    """
    def __init__(self, parent=None, case_id=None, db_manager=None):
        super().__init__(parent)
        self.case_id = case_id
        self.db_manager = db_manager
        self.setWindowTitle("编辑案件" if case_id else "新增案件")
        self.resize(800, 700)
        self.init_ui()
        
        # 如果是编辑模式，加载案件数据
        if case_id and db_manager:
            self.load_case_data()
    
    def init_ui(self):
        # 创建主布局
        main_layout = QVBoxLayout(self)
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        form_widget = QWidget()
        form_layout = QFormLayout(form_widget)
        
        # 创建表单字段 - 按照案件管理界面显示顺序
        self.id_label = QLabel()  # ID (只读)
        self.created_at_label = QLabel()  # 创建时间 (只读)
        self.case_name_edit = QLineEdit()
        self.plaintiff_basic_info_edit = QTextEdit()  # 原告信息
        self.defendant_basic_info_edit = QTextEdit()  # 被告信息
        self.third_party_basic_info_edit = QTextEdit()  # 第三人信息
        self.case_type_edit = QLineEdit()  # 案由
        self.litigation_request_edit = QTextEdit()  # 诉讼请求
        self.facts_reasons_edit = QTextEdit()  # 事实理由
        self.jurisdiction_court_edit = QLineEdit()  # 管辖法院
        self.evidence_group_label = QLabel()  # 证据组 (只读，需要从其他地方加载)
        self.dispute_focus_edit = QTextEdit()  # 争议焦点
        self.applicable_law_edit = QTextEdit()  # 法律适用
        self.case_number_edit = QLineEdit()  # 案号
        self.trial_procedure_edit = QTextEdit()  # 开庭情况
        self.judgment_result_edit = QTextEdit()  # 判决或调解情况
        self.case_summary_edit = QTextEdit()  # 办案小结
        self.updated_at_label = QLabel()  # 更新时间 (只读)
        
        # 设置文本框高度
        self.plaintiff_basic_info_edit.setMinimumHeight(100)
        self.defendant_basic_info_edit.setMinimumHeight(100)
        self.third_party_basic_info_edit.setMinimumHeight(60)
        self.litigation_request_edit.setMinimumHeight(80)
        self.facts_reasons_edit.setMinimumHeight(80)
        self.dispute_focus_edit.setMinimumHeight(60)
        self.applicable_law_edit.setMinimumHeight(60)
        self.trial_procedure_edit.setMinimumHeight(60)
        self.judgment_result_edit.setMinimumHeight(80)
        self.case_summary_edit.setMinimumHeight(60)
        
        # 添加表单字段 - 按照案件管理界面由左至右的顺序
        form_layout.addRow("ID:", self.id_label)
        form_layout.addRow("创建时间:", self.created_at_label)
        form_layout.addRow("案件名称 *:", self.case_name_edit)
        form_layout.addRow("原告信息:", self.plaintiff_basic_info_edit)
        form_layout.addRow("被告信息:", self.defendant_basic_info_edit)
        form_layout.addRow("第三人信息:", self.third_party_basic_info_edit)
        form_layout.addRow("案由:", self.case_type_edit)
        form_layout.addRow("诉讼请求:", self.litigation_request_edit)
        form_layout.addRow("事实理由:", self.facts_reasons_edit)
        form_layout.addRow("管辖法院:", self.jurisdiction_court_edit)
        form_layout.addRow("证据组:", self.evidence_group_label)
        form_layout.addRow("争议焦点:", self.dispute_focus_edit)
        form_layout.addRow("法律适用:", self.applicable_law_edit)
        form_layout.addRow("案号:", self.case_number_edit)
        form_layout.addRow("开庭情况:", self.trial_procedure_edit)
        form_layout.addRow("判决或调解情况:", self.judgment_result_edit)
        form_layout.addRow("办案小结:", self.case_summary_edit)
        form_layout.addRow("更新时间:", self.updated_at_label)
        
        scroll_area.setWidget(form_widget)
        main_layout.addWidget(scroll_area, 1)
        
        # 按钮区域
        btn_layout = QHBoxLayout()
        save_btn = QPushButton("保存")
        cancel_btn = QPushButton("取消")
        
        save_btn.clicked.connect(self.save_case)
        cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addStretch()
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        
        main_layout.addLayout(btn_layout)
    
    def load_case_data(self):
        try:
            case = self.db_manager.get_case_by_id(self.case_id)
            if case:
                # 按照案件管理界面的字段顺序加载数据
                # 确保case有足够的元素
                while len(case) < 17:  # 确保至少有17个元素（索引0-16）
                    case = case + (None,)
                
                # 1. ID (索引0)
                self.id_label.setText(str(case[0]))
                
                # 2. 创建时间 (索引1)
                self.created_at_label.setText(case[1] or '')
                
                # 3. 案件名称 (索引2)
                self.case_name_edit.setText(case[2] or '')
                
                # 4. 原告信息 (索引3)
                self.plaintiff_basic_info_edit.setText(case[3] or '')
                
                # 5. 被告信息 (索引4)
                self.defendant_basic_info_edit.setText(case[4] or '')
                
                # 6. 第三人信息 (索引5)
                self.third_party_basic_info_edit.setText(case[5] or '')
                
                # 7. 案由 (索引6)
                self.case_type_edit.setText(case[6] or '')
                
                # 8. 诉讼请求 (索引7)
                self.litigation_request_edit.setText(case[7] or '')
                
                # 9. 事实理由 (索引8)
                self.facts_reasons_edit.setText(case[8] or '')
                
                # 10. 管辖法院 (索引9)
                self.jurisdiction_court_edit.setText(case[9] or '')
                
                # 11. 证据组 (从evidences表获取)
                try:
                    evidences = self.db_manager.get_evidences_by_case_id(case[0])
                    if evidences:
                        evidence_summary = f"{len(evidences)}组证据"
                        self.evidence_group_label.setText(evidence_summary)
                    else:
                        self.evidence_group_label.setText("无")
                except:
                    self.evidence_group_label.setText("")
                
                # 12. 争议焦点 (索引10)
                self.dispute_focus_edit.setText(case[10] or '')
                
                # 13. 法律适用 (索引11)
                self.applicable_law_edit.setText(case[11] or '')
                
                # 14. 案号 (索引12)
                self.case_number_edit.setText(case[12] or '')
                
                # 15. 开庭情况 (索引13)
                self.trial_procedure_edit.setText(case[13] or '')
                
                # 16. 判决或调解情况 (索引14)
                self.judgment_result_edit.setText(case[14] or '')
                
                # 17. 办案小结 (索引15)
                self.case_summary_edit.setText(case[15] or '')
                
                # 18. 更新时间 (索引16)
                self.updated_at_label.setText(case[16] or '')
        except Exception as e:
            QMessageBox.critical(self, "加载错误", f"加载案件数据时出错: {str(e)}")
    
    def save_case(self):
        # 验证必填字段
        if not self.case_name_edit.text().strip():
            QMessageBox.warning(self, "警告", "案件名称不能为空")
            return
        
        # 收集表单数据 - 按照数据库字段顺序组织
        case_data = {
            'case_name': self.case_name_edit.text().strip(),
            'plaintiff_info': self.plaintiff_basic_info_edit.toPlainText().strip(),
            'defendant_info': self.defendant_basic_info_edit.toPlainText().strip(),
            'third_party_info': self.third_party_basic_info_edit.toPlainText().strip(),
            'case_type': self.case_type_edit.text().strip(),
            'litigation_request': self.litigation_request_edit.toPlainText().strip(),
            'facts_reasons': self.facts_reasons_edit.toPlainText().strip(),
            'jurisdiction_court': self.jurisdiction_court_edit.text().strip(),
            'dispute_focus': self.dispute_focus_edit.toPlainText().strip(),
            'applicable_law': self.applicable_law_edit.toPlainText().strip(),
            'case_number': self.case_number_edit.text().strip(),
            'trial_procedure': self.trial_procedure_edit.toPlainText().strip(),
            'judgment_result': self.judgment_result_edit.toPlainText().strip(),
            'case_summary': self.case_summary_edit.toPlainText().strip()
        }
        
        try:
            if self.case_id:
                # 更新案件
                if self.db_manager.update_case(self.case_id, case_data):
                    QMessageBox.information(self, "成功", "案件更新成功")
                    self.accept()
                else:
                    QMessageBox.critical(self, "错误", "案件更新失败")
            else:
                # 新增案件
                case_id = self.db_manager.insert_case(case_data)
                if case_id:
                    QMessageBox.information(self, "成功", f"案件添加成功，ID: {case_id}")
                    self.accept()
                else:
                    QMessageBox.critical(self, "错误", "案件添加失败")
        except Exception as e:
            QMessageBox.critical(self, "保存错误", f"保存案件时出错: {str(e)}")