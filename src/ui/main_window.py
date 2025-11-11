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
            debug_info = []
            
            # 确保debug目录存在
            debug_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug")
            os.makedirs(debug_dir, exist_ok=True)
            
            # 记录线程开始
            start_time = datetime.datetime.now()
            self.progress_updated.emit(0, "准备OCR处理...")
            
            # 测试OCR服务连接
            try:
                if hasattr(self.ocr_processor, 'check_connection'):
                    self.progress_updated.emit(0, "检查OCR服务连接...")
                    connection_status = self.ocr_processor.check_connection()
                    if not connection_status:
                        self.progress_updated.emit(0, "警告：OCR服务连接检查失败")
                        debug_info.append({'type': 'connection_warning', 'message': 'OCR服务连接检查失败'})
            except Exception as conn_err:
                self.progress_updated.emit(0, f"OCR连接测试异常: {str(conn_err)}")
                debug_info.append({'type': 'connection_error', 'error': str(conn_err)})
            
            for index, file_path in enumerate(self.file_paths):
                file_name = os.path.basename(file_path)
                file_debug = {
                    'file_name': file_name,
                    'file_path': file_path,
                    'start_time': datetime.datetime.now().isoformat(),
                    'status': 'processing'
                }
                
                self.progress_updated.emit(int((index + 1) / total_files * 100), f"正在处理: {file_name}")
                
                try:
                    # 文件存在性和权限检查
                    if not os.path.exists(file_path):
                        error_msg = f"文件不存在: {file_path}"
                        self.progress_updated.emit(int((index + 1) / total_files * 100), f"错误: {error_msg}")
                        results[file_name] = {
                            'path': file_path,
                            'text': '',
                            'error': error_msg
                        }
                        file_debug['status'] = 'error'
                        file_debug['error'] = error_msg
                        file_debug['end_time'] = datetime.datetime.now().isoformat()
                        debug_info.append(file_debug)
                        continue
                    
                    if not os.access(file_path, os.R_OK):
                        error_msg = f"无文件读取权限: {file_path}"
                        self.progress_updated.emit(int((index + 1) / total_files * 100), f"错误: {error_msg}")
                        results[file_name] = {
                            'path': file_path,
                            'text': '',
                            'error': error_msg
                        }
                        file_debug['status'] = 'error'
                        file_debug['error'] = error_msg
                        file_debug['end_time'] = datetime.datetime.now().isoformat()
                        debug_info.append(file_debug)
                        continue
                    
                    # 检查文件大小
                    file_size = os.path.getsize(file_path)
                    file_debug['file_size'] = file_size
                    
                    if file_size == 0:
                        error_msg = f"空文件: {file_path}"
                        self.progress_updated.emit(int((index + 1) / total_files * 100), f"错误: {error_msg}")
                        results[file_name] = {
                            'path': file_path,
                            'text': '',
                            'error': error_msg
                        }
                        file_debug['status'] = 'error'
                        file_debug['error'] = error_msg
                        file_debug['end_time'] = datetime.datetime.now().isoformat()
                        debug_info.append(file_debug)
                        continue
                    
                    # 执行OCR处理，带超时控制
                    ocr_start_time = datetime.datetime.now()
                    result = self.ocr_processor.ocr_file(file_path)
                    ocr_end_time = datetime.datetime.now()
                    file_debug['ocr_duration_seconds'] = (ocr_end_time - ocr_start_time).total_seconds()
                    
                    if result is not None:
                        # 详细记录OCR结果
                        file_debug['raw_result_type'] = str(type(result))
                        
                        # 提取文本
                        try:
                            text = self.ocr_processor.extract_text_from_result(result)
                            file_debug['extracted_text_length'] = len(text) if isinstance(text, str) else 0
                            
                            results[file_name] = {
                                'path': file_path,
                                'text': text,
                                'file_size': file_size,
                                'processing_time': f"{file_debug['ocr_duration_seconds']:.2f}秒"
                            }
                            file_debug['status'] = 'success'
                            self.progress_updated.emit(int((index + 1) / total_files * 100), f"已完成: {file_name} (成功)")
                        except Exception as extract_err:
                            error_msg = f"文本提取失败: {str(extract_err)}"
                            results[file_name] = {
                                'path': file_path,
                                'text': '',
                                'error': error_msg,
                                'raw_result': str(result)[:500]  # 保存部分原始结果用于调试
                            }
                            file_debug['status'] = 'error'
                            file_debug['error'] = error_msg
                            file_debug['extract_exception'] = str(extract_err)
                            self.progress_updated.emit(int((index + 1) / total_files * 100), f"已完成: {file_name} (文本提取失败)")
                    else:
                        # 处理None结果情况
                        error_msg = 'OCR处理失败：返回空结果'
                        results[file_name] = {
                            'path': file_path,
                            'text': '',
                            'error': error_msg,
                            'file_size': file_size
                        }
                        file_debug['status'] = 'error'
                        file_debug['error'] = error_msg
                        self.progress_updated.emit(int((index + 1) / total_files * 100), f"已完成: {file_name} (失败)")
                except Exception as e:
                    # 捕获单个文件处理的所有异常
                    import traceback
                    error_msg = f"处理异常: {str(e)}"
                    results[file_name] = {
                        'path': file_path,
                        'text': '',
                        'error': error_msg,
                        'exception_type': type(e).__name__
                    }
                    file_debug['status'] = 'exception'
                    file_debug['error'] = error_msg
                    file_debug['exception'] = str(e)
                    file_debug['traceback'] = traceback.format_exc()[:1000]  # 限制traceback长度
                    self.progress_updated.emit(int((index + 1) / total_files * 100), f"已完成: {file_name} (异常)")
                finally:
                    file_debug['end_time'] = datetime.datetime.now().isoformat()
                    debug_info.append(file_debug)
            
            # 保存调试信息
            try:
                debug_file = os.path.join(debug_dir, f"ocr_thread_debug_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
                import json
                with open(debug_file, 'w', encoding='utf-8') as f:
                    debug_summary = {
                        'start_time': start_time.isoformat(),
                        'end_time': datetime.datetime.now().isoformat(),
                        'total_files': total_files,
                        'success_count': sum(1 for f in debug_info if f.get('status') == 'success'),
                        'error_count': sum(1 for f in debug_info if f.get('status') in ['error', 'exception']),
                        'files': debug_info
                    }
                    json.dump(debug_summary, f, ensure_ascii=False, indent=2)
            except Exception as debug_err:
                # 调试信息保存失败不影响主流程
                pass
            
            self.finished.emit(results)
        except Exception as e:
            # 捕获线程级别的所有异常
            import traceback
            error_details = traceback.format_exc()
            error_msg = f"OCR线程执行异常: {str(e)}"
            
            # 保存线程异常信息
            try:
                error_log = os.path.join(debug_dir, f"ocr_thread_fatal_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
                with open(error_log, 'w', encoding='utf-8') as f:
                    f.write(f"错误时间: {datetime.datetime.now()}\n")
                    f.write(f"错误信息: {str(e)}\n\n")
                    f.write("详细堆栈:\n")
                    f.write(error_details)
            except:
                pass
            
            self.error.emit(error_msg)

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
        try:
            # 创建debug目录用于保存调试信息
            debug_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug")
            os.makedirs(debug_dir, exist_ok=True)
            
            # 检查OCR服务连接
            config = ConfigManager()
            ocr_base_url = config.get('ocr.base_url', 'http://127.0.0.1:1224')
            
            # 记录配置信息到日志
            debug_log_path = os.path.join(debug_dir, f"ocr_start_debug_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
            debug_info = {
                'timestamp': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'ocr_base_url': ocr_base_url,
                'selected_directory': self.selected_directory,
                'step': 'initialization',
                'status': 'starting'
            }
            
            # 尝试写入初始调试信息
            try:
                import json
                with open(debug_log_path, 'w', encoding='utf-8') as f:
                    json.dump(debug_info, f, ensure_ascii=False, indent=2)
            except Exception as log_error:
                print(f"无法写入调试日志: {str(log_error)}")
            
            # 初始化OCR处理器
            self.result_text.append(f"🔍 正在初始化OCR处理器...")
            self.result_text.append(f"   服务地址: {ocr_base_url}")
            
            ocr_processor = OCRProcessor(base_url=ocr_base_url)
            
            # 详细的连接检查
            self.result_text.append("🔗 正在检查OCR服务连接...")
            
            # 添加额外的连接状态检查
            connection_status = ocr_processor.check_connection()
            
            # 更新调试信息
            debug_info['step'] = 'connection_check'
            debug_info['connection_status'] = connection_status
            
            # 写入更新后的调试信息
            try:
                with open(debug_log_path, 'w', encoding='utf-8') as f:
                    json.dump(debug_info, f, ensure_ascii=False, indent=2)
            except Exception as log_error:
                print(f"无法更新调试日志: {str(log_error)}")
            
            if not connection_status:
                error_msg = "无法连接到Umi-OCR服务，请确保服务已启动并运行在指定地址。"
                self.result_text.append(f"❌ 连接失败: {error_msg}")
                
                # 提供更详细的错误提示
                detailed_error = f"请检查以下几点：\n1. Umi-OCR服务是否已启动\n2. 服务地址是否正确: {ocr_base_url}\n3. 网络连接是否正常\n4. 防火墙是否阻止了连接"
                
                # 更新调试信息
                debug_info['status'] = 'connection_failed'
                debug_info['error_details'] = detailed_error
                try:
                    with open(debug_log_path, 'w', encoding='utf-8') as f:
                        json.dump(debug_info, f, ensure_ascii=False, indent=2)
                except:
                    pass
                
                QMessageBox.critical(self, "连接失败", detailed_error)
                return
            
            self.result_text.append("✅ OCR服务连接成功")
            
            # 检查选择的目录
            if not hasattr(self, 'selected_directory') or not self.selected_directory:
                QMessageBox.warning(self, "警告", "请先选择要处理的文件夹。")
                return
            
            if not os.path.exists(self.selected_directory) or not os.path.isdir(self.selected_directory):
                QMessageBox.warning(self, "警告", f"所选目录不存在或不是有效目录: {self.selected_directory}")
                return
            
            # 获取文件路径列表
            self.result_text.append(f"📂 正在扫描文件夹: {self.selected_directory}")
            pdf_files = get_pdf_files(self.selected_directory)
            
            # 更新调试信息
            debug_info['step'] = 'file_scanning'
            debug_info['pdf_files_found'] = len(pdf_files)
            debug_info['file_list_sample'] = pdf_files[:5] if pdf_files else []  # 只记录前5个文件
            try:
                with open(debug_log_path, 'w', encoding='utf-8') as f:
                    json.dump(debug_info, f, ensure_ascii=False, indent=2)
            except Exception as log_error:
                print(f"无法更新调试日志: {str(log_error)}")
            
            if not pdf_files:
                QMessageBox.warning(self, "警告", "所选文件夹中没有PDF文件。")
                return
            
            self.result_text.append(f"✅ 找到 {len(pdf_files)} 个PDF文件")
            
            # 禁用按钮
            self.batch_ocr_btn.setEnabled(False)
            self.ai_process_btn.setEnabled(False)
            self.import_btn.setEnabled(False)
            
            # 更新调试信息
            debug_info['step'] = 'thread_creation'
            debug_info['status'] = 'starting_thread'
            try:
                with open(debug_log_path, 'w', encoding='utf-8') as f:
                    json.dump(debug_info, f, ensure_ascii=False, indent=2)
            except Exception as log_error:
                print(f"无法更新调试日志: {str(log_error)}")
            
            # 启动OCR线程
            self.result_text.append("🚀 正在启动OCR处理线程...")
            self.ocr_thread = OCRThread(pdf_files, ocr_processor)
            self.ocr_thread.progress_updated.connect(self.update_progress)
            self.ocr_thread.finished.connect(self.ocr_process_finished)
            self.ocr_thread.error.connect(self.show_error)
            self.ocr_thread.start()
            
            # 更新调试信息
            debug_info['step'] = 'thread_started'
            debug_info['status'] = 'processing'
            try:
                with open(debug_log_path, 'w', encoding='utf-8') as f:
                    json.dump(debug_info, f, ensure_ascii=False, indent=2)
            except Exception as log_error:
                print(f"无法更新调试日志: {str(log_error)}")
                
        except Exception as e:
            # 捕获所有异常并记录详细错误信息
            import traceback
            error_details = traceback.format_exc()
            error_log_path = os.path.join(debug_dir, f"ocr_start_error_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
            
            try:
                with open(error_log_path, 'w', encoding='utf-8') as f:
                    f.write(f"错误时间: {datetime.datetime.now()}\n")
                    f.write(f"错误信息: {str(e)}\n\n")
                    f.write("详细堆栈:\n")
                    f.write(error_details)
            except:
                pass
            
            self.result_text.append(f"❌ 启动OCR处理时发生错误: {str(e)}")
            self.result_text.append(f"   详细错误信息已保存到: {error_log_path}")
            QMessageBox.critical(self, "启动错误", f"启动OCR处理时发生错误: {str(e)}\n\n详细信息请查看错误日志。")
            # 确保按钮状态正确
            self.batch_ocr_btn.setEnabled(True)
            self.ai_process_btn.setEnabled(True)
            self.import_btn.setEnabled(True)
    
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
        """一键入库功能：将AI分析结果导入数据库，并确保UI正确刷新"""
        print("[IMPORT] 开始一键入库操作...")
        self.result_text.append("\n===== 开始一键入库 =====")
        
        # 检查AI结果数据
        if not self.ai_results:
            print("[IMPORT] 错误: 没有可导入的AI分析结果")
            self.result_text.append("❌ 没有可导入的AI分析结果")
            QMessageBox.warning(self, "警告", "没有可导入的AI分析结果。")
            return
        
        # 处理不同格式的AI结果数据
        processed_results = []
        if isinstance(self.ai_results, dict):
            # 格式1: {"文件名1": {"ai_data": {...}}, "文件名2": {"ai_data": {...}}}
            for file_name, data in self.ai_results.items():
                if isinstance(data, dict):
                    if 'ai_data' in data:
                        # 标准格式，包含ai_data字段
                        processed_results.append((file_name, data['ai_data']))
                    else:
                        # 可能是直接的AI数据
                        processed_results.append((file_name, data))
                else:
                    print(f"[IMPORT] 警告: 文件 {file_name} 的数据格式不正确")
                    self.result_text.append(f"⚠️ 文件 {file_name} 的数据格式不正确")
        elif isinstance(self.ai_results, list):
            # 格式2: [ai_data1, ai_data2, ...]
            for idx, ai_data in enumerate(self.ai_results):
                if isinstance(ai_data, dict):
                    file_name = f"案件_{idx + 1}"
                    processed_results.append((file_name, ai_data))
        else:
            print(f"[IMPORT] 错误: AI结果数据格式无效，类型: {type(self.ai_results).__name__}")
            self.result_text.append(f"❌ AI结果数据格式无效")
            QMessageBox.critical(self, "错误", "AI分析结果格式无效。")
            return
        
        print(f"[IMPORT] 成功处理了 {len(processed_results)} 个案件数据")
        self.result_text.append(f"📊 准备处理 {len(processed_results)} 个案件")
        
        try:
            # 使用项目根目录下的数据库文件
            project_root = os.getcwd()
            db_path = os.path.join(project_root, 'case_database.db')
            print(f"[IMPORT] 使用数据库路径: {db_path}")
            self.result_text.append(f"数据库路径: {db_path}")
            
            # 初始化数据库管理器
            db_manager = DatabaseManager(db_path)
            print("[IMPORT] 数据库管理器初始化成功")
            
            imported_count = 0
            
            for file_name, ai_data in processed_results:
                print(f"\n[IMPORT] 处理案件: {file_name}")
                print(f"[IMPORT] 案件数据结构: {list(ai_data.keys())}")
                self.result_text.append(f"\n处理案件: {file_name}")
                
                try:
                    # 生成唯一的案件名称
                    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]
                    file_base_name = get_file_name_without_extension(file_name)
                    
                    # 优先使用AI分析出的案件名称
                    case_name = ai_data.get('case_name')
                    if not case_name:
                        # 如果没有案件名称，尝试从其他字段构建
                        case_name = ai_data.get('title', '') or \
                                  ai_data.get('document_name', '') or \
                                  f"案件-{file_base_name}-{timestamp}"
                    
                    # 添加时间戳确保唯一性
                    unique_case_name = f"[{timestamp}] {case_name}"
                    
                    print(f"[IMPORT] 准备插入案件: {unique_case_name}")
                    self.result_text.append(f"正在导入案件: {unique_case_name}")
                    
                    # 构建完整的案件数据，包含所有AI分析字段
                    case_data = {}
                    
                    # 1. 基本信息字段
                    case_data['case_name'] = unique_case_name
                    case_data['case_type'] = ai_data.get('case_type', '法律文书')
                    case_data['case_number'] = ai_data.get('case_number', '')
                    case_data['jurisdiction_court'] = ai_data.get('jurisdiction_court', '')
                    case_data['trial_procedure'] = ai_data.get('trial_procedure', '')
                    
                    # 2. 诉讼请求和事实理由
                    case_data['litigation_request'] = ai_data.get('litigation_request', '') or \
                                                    ai_data.get('claims', '')
                    case_data['facts_reasons'] = ai_data.get('facts_reasons', '') or \
                                               ai_data.get('facts', '') or \
                                               ai_data.get('background', '')
                    
                    # 3. 案件核心内容
                    case_data['dispute_focus'] = ai_data.get('dispute_focus', '') or \
                                               ai_data.get('focus_points', '')
                    case_data['legal_application'] = ai_data.get('legal_application', '') or \
                                                   ai_data.get('laws_applied', '')
                    case_data['judgment_result'] = ai_data.get('judgment_result', '') or \
                                                 ai_data.get('result', '') or \
                                                 ai_data.get('outcome', '')
                    case_data['case_summary'] = ai_data.get('case_summary', '') or \
                                              f'由文件 {file_name} 导入，包含AI分析数据'
                    
                    # 4. 处理当事人信息 - 支持多种字段名格式
                    # 原告信息处理 - 支持plaintiffs、plaintiff、plaintiff_basic_info等多种格式
                    plaintiff_info = self._extract_party_info(ai_data, ['plaintiffs', 'plaintiff', 'plaintiff_basic_info'])
                    if plaintiff_info:
                        case_data['plaintiff_basic_info'] = plaintiff_info
                    
                    # 被告信息处理
                    defendant_info = self._extract_party_info(ai_data, ['defendants', 'defendant', 'defendant_basic_info'])
                    if defendant_info:
                        case_data['defendant_basic_info'] = defendant_info
                    
                    # 第三人信息处理
                    third_party_info = self._extract_party_info(ai_data, ['third_parties', 'third_party', 'third_party_basic_info'])
                    if third_party_info:
                        case_data['third_party_basic_info'] = third_party_info
                    
                    # 5. 证据信息处理
                    evidence_info = self._extract_evidence_info(ai_data, ['evidences', 'evidence', 'evidence_group'])
                    if evidence_info:
                        case_data['evidence_group'] = evidence_info
                    
                    # 6. 添加所有其他AI分析字段，确保不遗漏任何信息
                    for key, value in ai_data.items():
                        # 跳过已经明确处理过的字段
                        if key in ['case_name', 'plaintiffs', 'defendants', 'third_parties', 'evidences', 'evidence', 'evidence_group',
                                  'ai_data', 'error', 'file_name']:
                            continue
                        
                        # 只处理有效数据
                        if value is not None:
                            if isinstance(value, str):
                                value_str = value.strip()
                                if value_str:  # 只添加非空字符串
                                    case_data[key] = value_str
                                    print(f"[IMPORT] 添加额外字符串字段: {key}")
                            elif isinstance(value, (int, float, bool)):
                                case_data[key] = value
                                print(f"[IMPORT] 添加数字/布尔字段: {key}")
                            else:
                                # 尝试转换为字符串
                                try:
                                    str_value = str(value)
                                    if str_value.strip() and len(str_value) < 1000:  # 限制长度避免过大的字段
                                        case_data[key] = str_value
                                        print(f"[IMPORT] 添加转换的字段: {key}")
                                except:
                                    pass
                    
                    print(f"[IMPORT] 准备插入的字段数量: {len(case_data)}")
                    
                    # 插入案件基本信息
                    case_id = db_manager.insert_case(case_data)
                    
                    if case_id:
                        print(f"[IMPORT] 案件插入成功，ID: {case_id}")
                        self.result_text.append(f"✅ 案件插入成功，ID: {case_id}")
                        
                        # 插入当事人详细信息到parties表 - 支持多个当事人
                        # 原告 - 使用中文类型名
                        plaintiff_data_list = self._get_party_data_list(ai_data, ['plaintiffs', 'plaintiff', 'plaintiff_basic_info'])
                        for i, plaintiff_data in enumerate(plaintiff_data_list):
                            if isinstance(plaintiff_data, dict):
                                # 确保有名称字段
                                if not plaintiff_data.get('name'):
                                    plaintiff_data['name'] = f"原告{i+1}"
                                
                                if hasattr(db_manager, 'insert_party'):
                                    try:
                                        party_id = db_manager.insert_party(case_id, '原告', plaintiff_data)
                                        print(f"[IMPORT] 插入原告{i+1}，ID: {party_id}")
                                    except Exception as e:
                                        print(f"[IMPORT] 插入原告时出错: {str(e)}")
                                else:
                                    print("[IMPORT] 警告: db_manager没有insert_party方法")
                        
                        # 被告 - 使用中文类型名
                        defendant_data_list = self._get_party_data_list(ai_data, ['defendants', 'defendant', 'defendant_basic_info'])
                        for i, defendant_data in enumerate(defendant_data_list):
                            if isinstance(defendant_data, dict):
                                if not defendant_data.get('name'):
                                    defendant_data['name'] = f"被告{i+1}"
                                
                                if hasattr(db_manager, 'insert_party'):
                                    try:
                                        party_id = db_manager.insert_party(case_id, '被告', defendant_data)
                                        print(f"[IMPORT] 插入被告{i+1}，ID: {party_id}")
                                    except Exception as e:
                                        print(f"[IMPORT] 插入被告时出错: {str(e)}")
                        
                        # 第三人 - 使用中文类型名
                        third_party_data_list = self._get_party_data_list(ai_data, ['third_parties', 'third_party', 'third_party_basic_info'])
                        for i, third_party_data in enumerate(third_party_data_list):
                            if isinstance(third_party_data, dict):
                                if not third_party_data.get('name'):
                                    third_party_data['name'] = f"第三人{i+1}"
                                
                                if hasattr(db_manager, 'insert_party'):
                                    try:
                                        party_id = db_manager.insert_party(case_id, '第三人', third_party_data)
                                        print(f"[IMPORT] 插入第三人{i+1}，ID: {party_id}")
                                    except Exception as e:
                                        print(f"[IMPORT] 插入第三人时出错: {str(e)}")
                        
                        # 插入证据信息到evidences表
                        evidence_list = self._get_evidence_list(ai_data, ['evidences', 'evidence', 'evidence_group'])
                        for i, evidence_data in enumerate(evidence_list):
                            try:
                                # 确保evidence_data是字典格式，符合db_manager.insert_evidence的期望
                                if isinstance(evidence_data, dict):
                                    # 确保有证据名称
                                    if not evidence_data.get('evidence_name') and not evidence_data.get('name'):
                                        evidence_data['evidence_name'] = f'证据{i+1}'
                                    elif not evidence_data.get('evidence_name'):
                                        evidence_data['evidence_name'] = evidence_data.get('name', '')
                                    
                                    # 确保路径字段正确映射
                                    if 'path' in evidence_data and not 'evidence_path' in evidence_data:
                                        evidence_data['evidence_path'] = evidence_data['path']
                                    if 'file_path' in evidence_data and not 'evidence_path' in evidence_data:
                                        evidence_data['evidence_path'] = evidence_data['file_path']
                                elif isinstance(evidence_data, str):
                                    # 将字符串转换为字典格式
                                    evidence_data = {'evidence_name': evidence_data.strip()}
                                else:
                                    continue
                                
                                if hasattr(db_manager, 'insert_evidence'):
                                    # 使用三参数版本的insert_evidence
                                    evidence_name = evidence_data.get('evidence_name', '')
                                    evidence_path = evidence_data.get('evidence_path', '')
                                    evidence_id = db_manager.insert_evidence(case_id, evidence_name, evidence_path)
                                    print(f"[IMPORT] 插入证据{i+1}，ID: {evidence_id}")
                            except Exception as e:
                                print(f"[IMPORT] 插入证据时出错: {str(e)}")
                        
                        imported_count += 1
                    else:
                        print(f"[IMPORT] 案件插入失败: {file_name}")
                        self.result_text.append(f"❌ 案件插入失败")
                        
                except Exception as file_err:
                    print(f"[IMPORT] 处理案件 {file_name} 时出错: {file_err}")
                    import traceback
                    error_detail = traceback.format_exc()
                    print(f"[IMPORT] 错误详情: {error_detail}")
                    self.result_text.append(f"⚠️  处理时出错: {str(file_err)}")
                    
            # 关闭数据库连接
            if hasattr(db_manager, 'close'):
                db_manager.close()
            print("[IMPORT] 数据库连接已关闭")
            
            if imported_count > 0:
                # 强制刷新案件管理标签页
                print("[IMPORT] 尝试刷新案件管理UI界面...")
                self.result_text.append("\n🔄 正在刷新案件管理列表...")
                
                # 确保在主线程中执行UI更新
                from PyQt5.QtCore import QCoreApplication
                QCoreApplication.processEvents()
                
                # 直接调用父窗口的crud_tab来刷新数据
                if hasattr(self.parent, 'crud_tab'):
                    try:
                        # 1. 确保表格先清空
                        if hasattr(self.parent.crud_tab, 'cases_table'):
                            self.parent.crud_tab.cases_table.setRowCount(0)
                            print("[IMPORT] 表格已清空")
                        elif hasattr(self.parent.crud_tab, 'case_table'):
                            # 兼容旧的表名
                            self.parent.crud_tab.case_table.setRowCount(0)
                            print("[IMPORT] 表格已清空 (旧表名)")
                        
                        # 2. 重新加载案件数据 - 多次调用确保数据刷新
                        if hasattr(self.parent.crud_tab, 'load_cases'):
                            print("[IMPORT] 执行第一次load_cases")
                            self.parent.crud_tab.load_cases()
                            
                            # 等待一小段时间让数据库操作完成
                            import time
                            time.sleep(0.1)
                            
                            # 再次执行load_cases确保数据已完全写入
                            print("[IMPORT] 执行第二次load_cases")
                            self.parent.crud_tab.load_cases()
                            
                            # 再次强制处理事件
                            QCoreApplication.processEvents(Qt.AllEvents, 1000)
                            
                            # 3. 再次刷新表格显示
                            if hasattr(self.parent.crud_tab, 'cases_table'):
                                table = self.parent.crud_tab.cases_table
                                table.viewport().update()
                                table.update()
                                table.repaint()
                                print("[IMPORT] 刷新表格完成")
                                
                                # 滚动到最后一行显示新案件
                                if table.rowCount() > 0:
                                    table.scrollToBottom()
                                    print(f"[IMPORT] 滚动到表格底部，行数: {table.rowCount()}")
                            elif hasattr(self.parent.crud_tab, 'case_table'):
                                table = self.parent.crud_tab.case_table
                                table.viewport().update()
                                table.update()
                                table.repaint()
                                print("[IMPORT] 刷新表格完成 (旧表名)")
                                
                                if table.rowCount() > 0:
                                    table.scrollToBottom()
                    except Exception as e:
                        print(f"[IMPORT] 刷新UI时出错: {str(e)}")
                    finally:
                        # 4. 强制切换到案件管理标签页
                        if hasattr(self.parent, 'tabWidget'):
                            for i in range(self.parent.tabWidget.count()):
                                if '案件管理' in self.parent.tabWidget.tabText(i):
                                    print(f"[IMPORT] 切换到案件管理标签页（索引{i}）")
                                    self.parent.tabWidget.setCurrentIndex(i)
                                    # 切换后再次刷新
                                    QCoreApplication.processEvents()
                                    if hasattr(self.parent.crud_tab, 'load_cases'):
                                        print("[IMPORT] 切换标签页后再次加载案件")
                                        self.parent.crud_tab.load_cases()
                                    break
                
                self.result_text.append(f"✅ 成功刷新案件管理列表")
            
            # 显示导入结果
            if imported_count > 0:
                QMessageBox.information(self, "导入成功", f"成功导入 {imported_count} 个案件！\n案件已显示在案件管理标签页中。")
            else:
                QMessageBox.warning(self, "导入失败", "没有成功导入任何案件。")
            
            return True
            
        except Exception as e:
            print(f"[IMPORT] 导入数据库时发生错误: {e}")
            import traceback
            error_detail = traceback.format_exc()
            print(f"[IMPORT] 错误详情: {error_detail}")
            self.result_text.append(f"❌ 导入时发生错误: {str(e)}")
            QMessageBox.critical(self, "导入失败", f"导入数据库时发生错误: {str(e)}")
            return False
    
    def _extract_party_info(self, ai_data, possible_keys):
        """从AI数据中提取当事人信息并格式化为文本"""
        for key in possible_keys:
            if key in ai_data and ai_data[key]:
                party_data = ai_data[key]
                
                if isinstance(party_data, list):
                    # 处理多个当事人
                    party_texts = []
                    for i, party in enumerate(party_data):
                        if isinstance(party, dict):
                            # 字典格式，提取信息
                            parts = []
                            if 'name' in party and party['name']:
                                parts.append(party['name'])
                            if 'address' in party and party['address']:
                                parts.append(f"地址：{party['address']}")
                            if 'contact_info' in party and party['contact_info']:
                                parts.append(f"联系方式：{party['contact_info']}")
                            party_text = '; '.join(parts)
                            if party_text:
                                party_texts.append(f"{i+1}. {party_text}")
                        elif isinstance(party, str):
                            party_texts.append(f"{i+1}. {party}")
                    
                    if party_texts:
                        return '\n'.join(party_texts)
                
                elif isinstance(party_data, dict):
                    # 单个当事人字典
                    parts = []
                    if 'name' in party_data and party_data['name']:
                        parts.append(party_data['name'])
                    if 'address' in party_data and party_data['address']:
                        parts.append(f"地址：{party_data['address']}")
                    if 'contact_info' in party_data and party_data['contact_info']:
                        parts.append(f"联系方式：{party_data['contact_info']}")
                    return '; '.join(parts)
                
                elif isinstance(party_data, str):
                    # 字符串格式
                    return party_data
        
        return ""
    
    def _get_party_data_list(self, ai_data, possible_keys):
        """从AI数据中获取当事人数据列表，用于插入到parties表"""
        result = []
        
        print(f"[IMPORT] 尝试从以下字段提取当事人信息: {possible_keys}")
        
        # 收集所有可能的当事人数据键
        all_keys = possible_keys.copy()
        # 添加一些常见的变体
        additional_keys = []
        for key in possible_keys:
            if 'plaintiff' in key:
                additional_keys.extend(['原告信息', '原告', 'plaintiffs', 'plaintiff_data'])
            elif 'defendant' in key:
                additional_keys.extend(['被告信息', '被告', 'defendants', 'defendant_data'])
            elif 'third_party' in key:
                additional_keys.extend(['第三人信息', '第三人', 'third_parties', 'third_party_data'])
        
        # 去重并合并所有键
        all_keys.extend(additional_keys)
        all_keys = list(set(all_keys))
        print(f"[IMPORT] 扩展后的搜索字段: {all_keys}")
        
        for key in all_keys:
            if key in ai_data and ai_data[key]:
                print(f"[IMPORT] 在字段 '{key}' 中找到当事人数据: {type(ai_data[key]).__name__}")
                party_data = ai_data[key]
                
                if isinstance(party_data, list):
                    # 多个当事人列表
                    print(f"[IMPORT] 发现当事人列表，长度: {len(party_data)}")
                    for party in party_data:
                        if isinstance(party, dict):
                            # 转换为标准格式，支持更多字段名
                            standard_party = {
                                'name': party.get('name', '') or party.get('姓名', '') or party.get('名称', ''),
                                'address': party.get('address', '') or party.get('地址', '') or party.get('住址', ''),
                                'contact_info': party.get('contact_info', '') or party.get('联系方式', '') or 
                                              party.get('电话', '') or party.get('phone', '')
                            }
                            # 尝试从其他可能的字段获取信息
                            if not standard_party['name']:
                                # 查找第一个非空字符串字段作为名称
                                for k, v in party.items():
                                    if isinstance(v, str) and v.strip():
                                        standard_party['name'] = v.strip()
                                        break
                            
                            if standard_party['name'] or standard_party['address'] or standard_party['contact_info']:
                                result.append(standard_party)
                                print(f"[IMPORT] 添加当事人: {standard_party['name']}")
                                
                        elif isinstance(party, str) and party.strip():
                            # 字符串格式，创建基本字典
                            party_name = party.strip()
                            result.append({'name': party_name, 'address': '', 'contact_info': ''})
                            print(f"[IMPORT] 添加字符串格式当事人: {party_name}")
                            
                elif isinstance(party_data, dict):
                    # 单个当事人字典
                    standard_party = {
                        'name': party_data.get('name', '') or party_data.get('姓名', '') or party_data.get('名称', ''),
                        'address': party_data.get('address', '') or party_data.get('地址', '') or party_data.get('住址', ''),
                        'contact_info': party_data.get('contact_info', '') or party_data.get('联系方式', '') or 
                                      party_data.get('电话', '') or party_data.get('phone', '')
                    }
                    
                    # 检查是否可能包含多个当事人的嵌套结构
                    for nested_key in ['list', 'items', 'data']:
                        if nested_key in party_data and isinstance(party_data[nested_key], list):
                            print(f"[IMPORT] 在字段 '{key}.{nested_key}' 中发现嵌套当事人列表")
                            for nested_party in party_data[nested_key]:
                                if isinstance(nested_party, dict):
                                    nested_std_party = {
                                        'name': nested_party.get('name', '') or nested_party.get('姓名', ''),
                                        'address': nested_party.get('address', '') or nested_party.get('地址', ''),
                                        'contact_info': nested_party.get('contact_info', '') or 
                                                      nested_party.get('联系方式', '')
                                    }
                                    if nested_std_party['name']:
                                        result.append(nested_std_party)
                                        print(f"[IMPORT] 添加嵌套当事人: {nested_std_party['name']}")
                    
                    # 如果嵌套结构中没有找到，使用顶层字典
                    if standard_party['name'] or standard_party['address'] or standard_party['contact_info']:
                        result.append(standard_party)
                        print(f"[IMPORT] 添加单个当事人字典: {standard_party['name']}")
                        
                elif isinstance(party_data, str) and party_data.strip():
                    # 字符串格式，分割成多个当事人
                    party_text = party_data.strip()
                    print(f"[IMPORT] 处理字符串格式当事人数据: {party_text[:50]}...")
                    # 尝试按常见分隔符分割
                    separators = [';', '；', ',', '，', '\n', '、', '和', '及', '&']
                    for sep in separators:
                        if sep in party_text:
                            parties = party_text.split(sep)
                            for p in parties:
                                cleaned_p = p.strip()
                                if cleaned_p and len(cleaned_p) > 1:  # 过滤掉太短的可能不是当事人名称的文本
                                    result.append({'name': cleaned_p, 'address': '', 'contact_info': ''})
                                    print(f"[IMPORT] 分割添加当事人: {cleaned_p}")
                            break
                    else:
                        # 没有分隔符，作为单个当事人
                        if len(party_text) > 1:  # 过滤掉太短的文本
                            result.append({'name': party_text, 'address': '', 'contact_info': ''})
                            print(f"[IMPORT] 作为单个当事人添加: {party_text}")
        
        print(f"[IMPORT] 最终提取当事人数量: {len(result)}")
        return result
    
    def _extract_evidence_info(self, ai_data, possible_keys):
        """从AI数据中提取证据信息并格式化为文本"""
        print("[IMPORT] 开始提取证据信息，可能的键列表:", possible_keys)
        
        # 扩展搜索字段，添加更多可能的证据字段名
        extended_keys = possible_keys + ['证据', 'evidences', 'proof', 'proofs', 'documents']
        
        for key in extended_keys:
            if key in ai_data and ai_data[key]:
                print(f"[IMPORT] 在键 '{key}' 中找到证据数据")
                evidence_data = ai_data[key]
                
                if isinstance(evidence_data, list):
                    # 证据列表
                    evidence_names = []
                    for i, evidence in enumerate(evidence_data):
                        if isinstance(evidence, dict):
                            # 支持更多字段变体
                            name = evidence.get('name', '') or evidence.get('evidence_name', '') or \
                                  evidence.get('证据名称', '') or evidence.get('文件名称', '')
                            if name:
                                evidence_names.append(f"{i+1}. {name}")
                            else:
                                evidence_names.append(f"{i+1}. 未知证据")
                        elif isinstance(evidence, str) and evidence.strip():
                            evidence_names.append(f"{i+1}. {evidence.strip()}")
                    
                    if evidence_names:
                        result = '; '.join(evidence_names)
                        print(f"[IMPORT] 提取到证据信息: {result}")
                        return result
                
                elif isinstance(evidence_data, dict):
                    # 单个证据字典
                    name = evidence_data.get('name', '') or evidence_data.get('evidence_name', '') or \
                          evidence_data.get('证据名称', '') or evidence_data.get('文件名称', '')
                    if name:
                        print(f"[IMPORT] 提取到单个证据: {name}")
                        return name
                
                elif isinstance(evidence_data, str) and evidence_data.strip():
                    # 字符串格式，尝试分割多个证据
                    evidence_text = evidence_data.strip()
                    print(f"[IMPORT] 提取到证据字符串: {evidence_text[:100]}...")
                    return evidence_text
        
        print("[IMPORT] 未找到有效的证据信息")
        return ""
    
    def _get_evidence_list(self, ai_data, possible_keys):
        """从AI数据中获取证据列表，用于插入到evidences表"""
        print("[IMPORT] 开始获取证据列表，可能的键列表:", possible_keys)
        result = []
        
        # 扩展搜索字段，添加更多可能的证据字段名
        extended_keys = possible_keys + ['证据', 'evidences', 'proof', 'proofs', 'documents', '证据列表', '文档']
        
        for key in extended_keys:
            if key in ai_data and ai_data[key]:
                print(f"[IMPORT] 在键 '{key}' 中找到证据数据")
                evidence_data = ai_data[key]
                
                if isinstance(evidence_data, list):
                    # 证据列表
                    for evidence in evidence_data:
                        if isinstance(evidence, dict):
                            # 转换为标准格式，支持更多字段变体
                            standard_evidence = {
                                'name': evidence.get('name', '') or evidence.get('evidence_name', '') or \
                                       evidence.get('证据名称', '') or evidence.get('文件名称', ''),
                                'path': evidence.get('path', '') or evidence.get('file_path', '') or \
                                       evidence.get('文件路径', '') or evidence.get('路径', '')
                            }
                            # 只添加有效证据
                            if standard_evidence['name'].strip():
                                result.append(standard_evidence)
                                print(f"[IMPORT] 添加证据: {standard_evidence['name']}")
                        elif isinstance(evidence, str) and evidence.strip():
                            clean_evidence = evidence.strip()
                            result.append({'name': clean_evidence, 'path': ''})
                            print(f"[IMPORT] 添加证据字符串: {clean_evidence}")
                
                elif isinstance(evidence_data, dict):
                    # 单个证据字典
                    standard_evidence = {
                        'name': evidence_data.get('name', '') or evidence_data.get('evidence_name', '') or \
                               evidence_data.get('证据名称', '') or evidence_data.get('文件名称', ''),
                        'path': evidence_data.get('path', '') or evidence_data.get('file_path', '') or \
                               evidence_data.get('文件路径', '') or evidence.get('路径', '')
                    }
                    if standard_evidence['name'].strip():
                        result.append(standard_evidence)
                        print(f"[IMPORT] 添加单个证据: {standard_evidence['name']}")
                
                elif isinstance(evidence_data, str) and evidence_data.strip():
                    # 字符串格式，分割多个证据
                    evidence_text = evidence_data.strip()
                    # 更全面的分隔符列表
                    separators = [';', '；', ',', '，', '\n', '。', '\t', '|', '、']
                    evidence_found = False
                    
                    for sep in separators:
                        if sep in evidence_text:
                            evidences = evidence_text.split(sep)
                            for e in evidences:
                                if e.strip():
                                    clean_evidence = e.strip()
                                    # 过滤掉太短的或无意义的字符串
                                    if len(clean_evidence) > 2:
                                        result.append({'name': clean_evidence, 'path': ''})
                                        print(f"[IMPORT] 通过分隔符 '{sep}' 添加证据: {clean_evidence}")
                            evidence_found = True
                            break
                    
                    if not evidence_found:
                        # 单个证据
                        if len(evidence_text) > 2:  # 过滤掉太短的字符串
                            result.append({'name': evidence_text, 'path': ''})
                            print(f"[IMPORT] 添加单个证据字符串: {evidence_text}")
        
        print(f"[IMPORT] 总共提取到 {len(result)} 个证据")
        return result
    
    def update_progress(self, value, status):
        self.progress_bar.setValue(value)
        self.status_label.setText(status)
    
    def ocr_process_finished(self, results):
        try:
            self.ocr_results = results
            
            # 更新结果文本
            self.result_text.clear()
            self.result_text.append("=== OCR处理结果分析 ===\n")
            
            # 创建合并的OCR结果数据
            merged_ocr_data = {}
            success_count = 0
            failed_count = 0
            debug_info = []
            
            # 检查results是否有效
            if not isinstance(results, dict):
                self.result_text.append(f"❌ 错误：OCR结果数据格式无效，预期字典类型，实际类型：{type(results).__name__}")
                self.status_label.setText("OCR处理失败：结果格式错误")
                return
            
            # 记录空结果
            if not results:
                self.result_text.append("⚠️ 警告：OCR结果为空，可能没有处理任何文件")
                self.status_label.setText("OCR处理完成：无文件处理")
                return
            
            self.result_text.append(f"📊 总共处理文件数: {len(results)}\n")
            
            for file_name, data in results.items():
                try:
                    if 'error' in data:
                        # 详细的错误信息分析
                        error_info = data['error']
                        # 检查是否包含HTTP状态码
                        http_status = None
                        if isinstance(error_info, str) and "HTTP" in error_info and '"' in error_info:
                            try:
                                import re
                                status_match = re.search(r"HTTP\/\d+\.\d+ (\d+)", error_info)
                                if status_match:
                                    http_status = status_match.group(1)
                            except:
                                pass
                        
                        error_message = f"文件: {file_name} - ❌ 错误: {error_info}"
                        if http_status:
                            error_message += f" (HTTP状态码: {http_status})"
                        self.result_text.append(error_message)
                        failed_count += 1
                        
                        # 添加到调试信息
                        debug_info.append({
                            'file': file_name,
                            'status': 'error',
                            'error': error_info,
                            'http_status': http_status
                        })
                    else:
                        # 提取文件名（不含扩展名）作为标题
                        title = get_file_name_without_extension(file_name)
                        
                        # 更全面的文本提取尝试
                        text = None
                        # 尝试多种可能的文本字段
                        possible_fields = ['text', 'content', 'results', 'ocr_text']
                        
                        for field in possible_fields:
                            if field in data:
                                field_value = data[field]
                                # 处理不同格式的文本数据
                                if isinstance(field_value, str):
                                    text = field_value
                                    break
                                elif isinstance(field_value, dict) and 'text' in field_value:
                                    text = field_value['text']
                                    break
                                elif isinstance(field_value, list) and field_value:
                                    # 尝试从列表中提取文本
                                    list_texts = []
                                    for item in field_value[:10]:  # 限制处理前10项避免内存问题
                                        if isinstance(item, dict) and 'text' in item:
                                            list_texts.append(item['text'])
                                        elif isinstance(item, str):
                                            list_texts.append(item)
                                    if list_texts:
                                        text = ' '.join(list_texts)
                                        break
                        
                        # 如果没找到，尝试直接获取
                        if text is None:
                            text = str(data.get('text', ''))
                        
                        # 详细的文本有效性检查
                        is_valid_text = False
                        text_analysis = []
                        
                        if not text:
                            text_analysis.append("空文本")
                        elif not isinstance(text, str):
                            text_analysis.append(f"非字符串类型: {type(text).__name__}")
                        elif not text.strip():
                            text_analysis.append("仅包含空白字符")
                        elif len(text.strip()) <= 10:
                            text_analysis.append(f"文本过短: {len(text.strip())} 字符")
                        else:
                            is_valid_text = True
                            text_analysis.append("有效文本")
                        
                        if is_valid_text:
                            # 添加到合并数据
                            merged_ocr_data[title] = text
                            
                            # 显示预览
                            text_preview = text[:200] + "..." if len(text) > 200 else text
                            self.result_text.append(f"文件: {file_name} - ✅ OCR成功")
                            self.result_text.append(f"  预览: {text_preview}")
                            self.result_text.append(f"  文本长度: {len(text)} 字符\n")
                            
                            success_count += 1
                            debug_info.append({
                                'file': file_name,
                                'status': 'success',
                                'text_length': len(text)
                            })
                        else:
                            self.result_text.append(f"文件: {file_name} - ❌ OCR失败：{', '.join(text_analysis)}")
                            failed_count += 1
                            debug_info.append({
                                'file': file_name,
                                'status': 'failed',
                                'analysis': text_analysis,
                                'raw_data_keys': list(data.keys()) if isinstance(data, dict) else str(type(data))
                            })
                except Exception as e:
                    # 单个文件处理异常
                    error_msg = f"处理文件 {file_name} 时发生异常: {str(e)}"
                    self.result_text.append(f"❌ {error_msg}")
                    failed_count += 1
                    debug_info.append({
                        'file': file_name,
                        'status': 'exception',
                        'exception': str(e)
                    })
            
            # 保存调试信息到debug目录
            try:
                debug_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug")
                os.makedirs(debug_dir, exist_ok=True)
                
                # 保存详细的调试信息
                debug_file = os.path.join(debug_dir, f"ocr_debug_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
                import json
                with open(debug_file, 'w', encoding='utf-8') as f:
                    json.dump(debug_info, f, ensure_ascii=False, indent=2)
                
                self.result_text.append(f"\n🔍 调试信息已保存到: {debug_file}")
            except Exception as e:
                self.result_text.append(f"\n⚠️ 保存调试信息失败: {str(e)}")
            
            # 输出处理统计
            self.result_text.append(f"\n=== 处理统计 ===")
            self.result_text.append(f"✅ 成功: {success_count} 个文件")
            self.result_text.append(f"❌ 失败: {failed_count} 个文件")
            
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
                    word_doc.add_paragraph(f'成功文件数: {success_count}')
                    word_doc.add_paragraph(f'失败文件数: {failed_count}')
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
                    import traceback
                    error_details = traceback.format_exc()
                    self.result_text.append(f"\n❌ 保存结果文件时出错: {str(e)}")
                    self.result_text.append(f"详细错误信息已记录到调试日志")
                    
                    # 保存错误详情到debug目录
                    try:
                        error_log = os.path.join(debug_dir, f"ocr_save_error_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
                        with open(error_log, 'w', encoding='utf-8') as f:
                            f.write(f"错误时间: {datetime.datetime.now()}\n")
                            f.write(f"错误信息: {str(e)}\n\n")
                            f.write("详细堆栈:\n")
                            f.write(error_details)
                    except:
                        pass
            else:
                self.result_text.append("\n⚠️ 没有成功的OCR结果可供保存")
            
            # 更新状态标签
            if failed_count == 0:
                self.status_label.setText(f"OCR处理完成：全部 {success_count} 个文件成功")
            elif success_count == 0:
                self.status_label.setText(f"OCR处理失败：全部 {failed_count} 个文件失败")
            else:
                self.status_label.setText(f"OCR处理部分完成：{success_count} 成功，{failed_count} 失败")
                
        except Exception as e:
            # 捕获整个处理过程的异常
            import traceback
            error_details = traceback.format_exc()
            error_msg = f"OCR结果处理过程中发生严重错误: {str(e)}"
            self.result_text.append(f"\n❌ {error_msg}")
            self.result_text.append("详细错误信息已记录")
            
            # 保存错误详情
            try:
                debug_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug")
                os.makedirs(debug_dir, exist_ok=True)
                error_log = os.path.join(debug_dir, f"ocr_process_error_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
                with open(error_log, 'w', encoding='utf-8') as f:
                    f.write(f"错误时间: {datetime.datetime.now()}\n")
                    f.write(f"错误信息: {str(e)}\n\n")
                    f.write("详细堆栈:\n")
                    f.write(error_details)
            except:
                pass
            
            self.status_label.setText("OCR结果处理失败")
        finally:
            # 重新启用按钮
            self.batch_ocr_btn.setEnabled(True)
            self.ai_process_btn.setEnabled(bool(self.ocr_results))
        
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
            'legal_application': '适用法律',  # 保持与数据库字段一致
            'judgment_date': '判决日期',
            'trial_procedure': '审理过程'  # 保持与数据库字段一致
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
                os.makedirs(output_dir, exist_ok=True)
                
                # 保存JSON文件
                ai_json_path = os.path.join(output_dir, "合并AI分析结果.json")
                if save_json(merged_ai_data, ai_json_path):
                    self.result_text.append(f"\n✅ 已保存合并AI分析结果到: {ai_json_path}")
                
                # 生成Word报告
                word_doc = Document()
                word_doc.add_heading('AI分析结果汇总报告', 0)
                word_doc.add_paragraph(f'生成时间: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
                word_doc.add_paragraph()
                
                # 添加每个文件的AI分析内容
                for title, ai_data in merged_ai_data.items():
                    if 'error' in ai_data:
                        # 处理错误情况
                        word_doc.add_heading(f"{title} - 错误", level=1)
                        word_doc.add_paragraph(f"错误信息: {ai_data['error']}")
                    else:
                        # 添加成功分析的内容
                        word_doc.add_heading(title, level=1)
                        
                        # 遍历所有字段并添加到文档
                        for field_key, field_name in database_fields.items():
                            value = ai_data.get(field_key)
                            if value is not None:
                                word_doc.add_heading(field_name, level=2)
                                
                                # 根据字段类型格式化显示
                                if isinstance(value, list):
                                    if len(value) == 0:
                                        word_doc.add_paragraph("无数据")
                                    else:
                                        # 处理列表类型（当事人、证据等）
                                        for item in value:
                                            if isinstance(item, dict):
                                                # 如果是字典，格式化显示每个属性
                                                for k, v in item.items():
                                                    if v is not None and v != "":
                                                        word_doc.add_paragraph(f"{k}: {v}")
                                            else:
                                                word_doc.add_paragraph(str(item))
                                        word_doc.add_paragraph()
                                elif isinstance(value, dict):
                                    # 处理字典类型（将字典转换为字符串显示）
                                    dict_items = []
                                    for k, v in value.items():
                                        if v is not None and v != "":
                                            dict_items.append(f"{k}: {v}")
                                    if dict_items:
                                        word_doc.add_paragraph("; ".join(dict_items))
                                    else:
                                        word_doc.add_paragraph("空")
                                else:
                                    # 处理字符串类型
                                    # 特别处理legal_application和trial_procedure字段
                                    if field_key in ['legal_application', 'trial_procedure']:
                                        # 确保显示为字符串格式
                                        if isinstance(value, str):
                                            word_doc.add_paragraph(value)
                                        else:
                                            word_doc.add_paragraph(str(value) if value is not None else "未提取到")
                                    else:
                                        word_doc.add_paragraph(str(value))
                    
                    word_doc.add_page_break()
                
                # 保存Word文件
                word_path = os.path.join(output_dir, "合并AI分析结果.docx")
                word_doc.save(word_path)
                self.result_text.append(f"✅ 已生成Word报告到: {word_path}")
                
            except Exception as e:
                self.result_text.append(f"\n❌ 保存AI分析结果时出错: {str(e)}")
                import traceback
                traceback.print_exc()
        
        self.result_text.append(f"\n📊 AI分析完成: 成功{success_count}/{len(results)}个文件")
        
        # 启用一键入库按钮
        self.import_btn.setEnabled(success_count > 0)
        self.batch_ocr_btn.setEnabled(True)
        self.ai_process_btn.setEnabled(True)
    
    def show_error(self, error_message):
        try:
            # 创建debug目录用于保存错误信息
            debug_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "debug")
            os.makedirs(debug_dir, exist_ok=True)
            
            # 生成错误日志文件路径
            error_log_path = os.path.join(debug_dir, f"ocr_error_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
            
            # 收集错误上下文信息
            error_context = {
                'timestamp': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'error_message': error_message,
                'selected_directory': getattr(self, 'selected_directory', None),
                'current_step': 'OCR处理',
                'available_results': {
                    'ocr_results_exists': hasattr(self, 'ocr_results') and self.ocr_results is not None,
                    'ai_results_exists': hasattr(self, 'ai_results') and self.ai_results is not None
                }
            }
            
            # 尝试写入错误日志
            try:
                import json
                with open(error_log_path, 'w', encoding='utf-8') as f:
                    json.dump(error_context, f, ensure_ascii=False, indent=2)
            except Exception as log_error:
                print(f"无法写入错误日志: {str(log_error)}")
            
            # 在结果文本区域显示错误信息（带有更友好的格式）
            self.result_text.append("\n" + "="*60)
            self.result_text.append("❌ OCR处理过程中发生错误")
            self.result_text.append("="*60)
            self.result_text.append(f"错误时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            self.result_text.append(f"错误详情: {error_message}")
            self.result_text.append(f"错误日志已保存到: {error_log_path}")
            self.result_text.append("\n请检查以下可能的原因：")
            self.result_text.append("1. OCR服务是否正常运行")
            self.result_text.append("2. PDF文件是否损坏或加密")
            self.result_text.append("3. 文件权限是否正确")
            self.result_text.append("4. 系统内存是否充足")
            self.result_text.append("="*60 + "\n")
            
            # 更新状态标签
            if hasattr(self, 'status_label'):
                self.status_label.setText(f"OCR处理失败: {error_message[:50]}..." if len(error_message) > 50 else f"OCR处理失败: {error_message}")
            
            # 显示更友好的错误对话框
            detailed_error_msg = f"OCR处理过程中发生错误：\n\n{error_message}\n\n详细错误信息已保存到调试日志文件中。\n\n建议检查：\n• OCR服务连接状态\n• PDF文件完整性\n• 文件访问权限\n• 系统资源使用情况"
            
            # 检查错误类型并提供更针对性的建议
            if "connection" in error_message.lower() or "timeout" in error_message.lower():
                detailed_error_msg += "\n\n💡 提示：这看起来是一个连接问题，请确保Umi-OCR服务已启动并且网络连接正常。"
            elif "file" in error_message.lower() or "permission" in error_message.lower():
                detailed_error_msg += "\n\n💡 提示：这看起来是一个文件访问问题，请检查文件权限和文件是否被其他程序占用。"
            elif "memory" in error_message.lower() or "out of" in error_message.lower():
                detailed_error_msg += "\n\n💡 提示：这可能是内存不足问题，请尝试关闭其他程序或减少同时处理的文件数量。"
            
            QMessageBox.critical(self, "OCR处理失败", detailed_error_msg)
            
        except Exception as e:
            # 确保即使在处理错误信息时发生异常也能恢复按钮状态
            print(f"处理错误信息时发生异常: {str(e)}")
        finally:
            # 确保重新启用按钮，无论是否发生异常
            try:
                self.batch_ocr_btn.setEnabled(True)
                if hasattr(self, 'ocr_results') and self.ocr_results:
                    self.ai_process_btn.setEnabled(True)
                if hasattr(self, 'ai_results') and self.ai_results:
                    self.import_btn.setEnabled(True)
            except Exception as btn_error:
                print(f"启用按钮时发生异常: {str(btn_error)}")

class CRUDTab(QWidget):
    """
    案件管理标签页 (CRUD功能)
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
            # 使用与批量入库功能相同的数据库路径
            project_root = os.getcwd()
            db_path = os.path.join(project_root, 'case_database.db')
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
                if isinstance(case, dict):
                    # 使用字段名而不是固定索引访问数据
                    
                    # 1. ID
                    self.cases_table.setItem(row, 0, QTableWidgetItem(str(case.get('id', ''))))
                    
                    # 2. 创建时间
                    self.cases_table.setItem(row, 1, QTableWidgetItem(str(case.get('created_at', '')) if case.get('created_at') else ''))
                    
                    # 3. 案件名称
                    self.cases_table.setItem(row, 2, QTableWidgetItem(case.get('case_name', '')))
                    
                    # 4. 原告信息
                    plaintiff_info = case.get('plaintiff_basic_info', '')
                    plaintiff_text = plaintiff_info[:50] + '...' if plaintiff_info and len(plaintiff_info) > 50 else plaintiff_info
                    self.cases_table.setItem(row, 3, QTableWidgetItem(plaintiff_text))
                    
                    # 5. 被告信息
                    defendant_info = case.get('defendant_basic_info', '')
                    defendant_text = defendant_info[:50] + '...' if defendant_info and len(defendant_info) > 50 else defendant_info
                    self.cases_table.setItem(row, 4, QTableWidgetItem(defendant_text))
                    
                    # 6. 第三人信息
                    third_party_info = case.get('third_party_basic_info', '')
                    third_party_text = third_party_info[:50] + '...' if third_party_info and len(third_party_info) > 50 else third_party_info
                    self.cases_table.setItem(row, 5, QTableWidgetItem(third_party_text))
                    
                    # 7. 案由
                    self.cases_table.setItem(row, 6, QTableWidgetItem(case.get('case_type', '')))
                    
                    # 8. 诉讼请求
                    litigation_request = case.get('litigation_request', '')
                    request_text = litigation_request[:50] + '...' if litigation_request and len(litigation_request) > 50 else litigation_request
                    self.cases_table.setItem(row, 7, QTableWidgetItem(request_text))
                
                    # 9. 事实理由
                    facts_reasons = case.get('facts_reasons', '')
                    facts_text = facts_reasons[:50] + '...' if facts_reasons and len(facts_reasons) > 50 else facts_reasons
                    self.cases_table.setItem(row, 8, QTableWidgetItem(facts_text))
                    
                    # 10. 管辖法院
                    self.cases_table.setItem(row, 9, QTableWidgetItem(case.get('jurisdiction_court', '')))
                    
                    # 11. 证据组 - 优先使用数据库中的evidence_group字段
                    try:
                        # 先检查是否有用户自定义的证据组内容
                        evidence_group = case.get('evidence_group', '')
                        if evidence_group:
                            self.cases_table.setItem(row, 10, QTableWidgetItem(evidence_group))
                        else:
                            # 如果没有自定义内容，再显示从evidences表计算的数量
                            evidences = self.db_manager.get_evidences_by_case_id(case.get('id', 0))
                            if evidences:
                                evidence_summary = f"{len(evidences)}组证据"
                                self.cases_table.setItem(row, 10, QTableWidgetItem(evidence_summary))
                            else:
                                self.cases_table.setItem(row, 10, QTableWidgetItem('无'))
                    except:
                        self.cases_table.setItem(row, 10, QTableWidgetItem(''))
                    
                    # 12. 争议焦点
                    dispute_focus = case.get('dispute_focus', '')
                    focus_text = dispute_focus[:50] + '...' if dispute_focus and len(dispute_focus) > 50 else dispute_focus
                    self.cases_table.setItem(row, 11, QTableWidgetItem(focus_text))
                    
                    # 13. 法律适用 - 同时支持数据库字段名和UI字段名
                    legal_application = case.get('legal_application', case.get('applicable_law', ''))
                    law_text = legal_application[:50] + '...' if legal_application and len(legal_application) > 50 else legal_application
                    self.cases_table.setItem(row, 12, QTableWidgetItem(law_text))
                    
                    # 14. 案号
                    self.cases_table.setItem(row, 13, QTableWidgetItem(case.get('case_number', '')))
                
                    # 15. 开庭情况 - 同时支持数据库字段名和UI字段名
                    trial_procedure = case.get('trial_procedure', case.get('court_session_date', ''))
                    self.cases_table.setItem(row, 14, QTableWidgetItem(trial_procedure))
                    
                    # 16. 判决或调解情况
                    judgment_result = case.get('judgment_result', '')
                    judgment_text = judgment_result[:50] + '...' if judgment_result and len(judgment_result) > 50 else judgment_result
                    self.cases_table.setItem(row, 15, QTableWidgetItem(judgment_text))
                    
                    # 17. 办案小结 - 同时支持数据库字段名和UI字段名
                    case_summary = case.get('case_summary', case.get('trial_process', ''))
                    summary_text = case_summary[:50] + '...' if case_summary and len(case_summary) > 50 else case_summary
                    self.cases_table.setItem(row, 16, QTableWidgetItem(summary_text))
                    
                    # 18. 更新时间
                    self.cases_table.setItem(row, 17, QTableWidgetItem(str(case.get('updated_at', '')) if case.get('updated_at') else ''))
                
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
                if isinstance(case, dict):
                    # 使用字段名而不是固定索引访问数据
                    
                    # 1. ID
                    self.cases_table.setItem(row, 0, QTableWidgetItem(str(case.get('id', ''))))
                    
                    # 2. 创建时间
                    self.cases_table.setItem(row, 1, QTableWidgetItem(str(case.get('created_at', '')) if case.get('created_at') else ''))
                    
                    # 3. 案件名称
                    self.cases_table.setItem(row, 2, QTableWidgetItem(case.get('case_name', '')))
                    
                    # 4. 原告信息
                    plaintiff_info = case.get('plaintiff_basic_info', '')
                    plaintiff_text = plaintiff_info[:50] + '...' if plaintiff_info and len(plaintiff_info) > 50 else plaintiff_info
                    self.cases_table.setItem(row, 3, QTableWidgetItem(plaintiff_text))
                
                # 5. 被告信息
                defendant_info = case.get('defendant_basic_info', '')
                defendant_text = defendant_info[:50] + '...' if defendant_info and len(defendant_info) > 50 else defendant_info
                self.cases_table.setItem(row, 4, QTableWidgetItem(defendant_text))
                
                # 6. 第三人信息
                third_party_info = case.get('third_party_basic_info', '')
                third_party_text = third_party_info[:50] + '...' if third_party_info and len(third_party_info) > 50 else third_party_info
                self.cases_table.setItem(row, 5, QTableWidgetItem(third_party_text))
                
                # 7. 案由
                self.cases_table.setItem(row, 6, QTableWidgetItem(case.get('case_category', '')))
                
                # 8. 诉讼请求
                litigation_request = case.get('litigation_request', '')
                request_text = litigation_request[:50] + '...' if litigation_request and len(litigation_request) > 50 else litigation_request
                self.cases_table.setItem(row, 7, QTableWidgetItem(request_text))
                
                # 9. 事实理由
                facts_reasons = case.get('facts_reasons', '')
                facts_text = facts_reasons[:50] + '...' if facts_reasons and len(facts_reasons) > 50 else facts_reasons
                self.cases_table.setItem(row, 8, QTableWidgetItem(facts_text))
                
                # 10. 管辖法院
                self.cases_table.setItem(row, 9, QTableWidgetItem(case.get('jurisdiction_court', '')))
                
                # 11. 证据组 (需要从evidences表获取)
                try:
                    evidences = self.db_manager.get_evidences_by_case_id(case.get('id', ''))
                    if evidences:
                        evidence_summary = f"{len(evidences)}组证据"
                        self.cases_table.setItem(row, 10, QTableWidgetItem(evidence_summary))
                    else:
                        self.cases_table.setItem(row, 10, QTableWidgetItem('无'))
                except:
                    self.cases_table.setItem(row, 10, QTableWidgetItem(''))
                
                # 12. 争议焦点
                dispute_focus = case.get('dispute_focus', '')
                focus_text = dispute_focus[:50] + '...' if dispute_focus and len(dispute_focus) > 50 else dispute_focus
                self.cases_table.setItem(row, 11, QTableWidgetItem(focus_text))
                
                # 13. 法律适用
                legal_application = case.get('legal_application', '')
                law_text = legal_application[:50] + '...' if legal_application and len(legal_application) > 50 else legal_application
                self.cases_table.setItem(row, 12, QTableWidgetItem(law_text))
                
                # 14. 案号
                self.cases_table.setItem(row, 13, QTableWidgetItem(case.get('case_number', '')))
                
                # 15. 开庭情况
                trial_procedure = case.get('trial_procedure', '')
                self.cases_table.setItem(row, 14, QTableWidgetItem(trial_procedure))
                
                # 16. 判决或调解情况
                judgment_result = case.get('judgment_result', '')
                judgment_text = judgment_result[:50] + '...' if judgment_result and len(judgment_result) > 50 else judgment_result
                self.cases_table.setItem(row, 15, QTableWidgetItem(judgment_text))
                
                # 17. 办案小结
                case_summary = case.get('case_summary', '')
                summary_text = case_summary[:50] + '...' if case_summary and len(case_summary) > 50 else case_summary
                self.cases_table.setItem(row, 16, QTableWidgetItem(summary_text))
                
                # 18. 更新时间
                self.cases_table.setItem(row, 17, QTableWidgetItem(str(case.get('updated_at', '')) if case.get('updated_at') else ''))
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
        print(f"编辑案件 - 获取到的case_id: {case_id}")
        
        if not case_id:
            print("编辑案件 - case_id为空，无法继续")
            return
        
        if not self.db_manager:
            print("编辑案件 - db_manager为空，无法继续")
            return
        
        print("编辑案件 - 创建CaseDetailDialog")
        dialog = CaseDetailDialog(self, case_id=case_id, db_manager=self.db_manager)
        
        print("编辑案件 - 显示对话框")
        if dialog.exec_() == QDialog.Accepted:
            print("编辑案件 - 对话框确认，重新加载案件列表")
            self.load_cases()
        else:
            print("编辑案件 - 对话框被取消或关闭")
    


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
            # 使用字典键访问案件名称，而不是索引
            case_name = case.get('case_name', f"ID: {case_id}") if case else f"ID: {case_id}"
            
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
            print(f"删除案件时发生异常: {str(e)}")  # 添加调试日志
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
        self.evidence_group_edit = QLineEdit()  # 证据组 (可编辑)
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
        self.evidence_group_edit.setMinimumHeight(40)
        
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
        form_layout.addRow("证据组:", self.evidence_group_edit)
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
            if case and isinstance(case, dict):
                # 使用字段名而不是固定索引访问数据
                
                # 1. ID
                self.id_label.setText(str(case.get('id', '')))
                
                # 2. 创建时间
                self.created_at_label.setText(str(case.get('created_at', '')) if case.get('created_at') else '')
                
                # 3. 案件名称
                self.case_name_edit.setText(case.get('case_name', ''))
                
                # 4. 原告信息
                self.plaintiff_basic_info_edit.setText(case.get('plaintiff_basic_info', ''))
                
                # 5. 被告信息
                self.defendant_basic_info_edit.setText(case.get('defendant_basic_info', ''))
                
                # 6. 第三人信息
                self.third_party_basic_info_edit.setText(case.get('third_party_basic_info', ''))
                
                # 7. 案由
                self.case_type_edit.setText(case.get('case_type', ''))
                
                # 8. 诉讼请求
                self.litigation_request_edit.setText(case.get('litigation_request', ''))
                
                # 9. 事实理由
                self.facts_reasons_edit.setText(case.get('facts_reasons', ''))
                
                # 10. 管辖法院
                self.jurisdiction_court_edit.setText(case.get('jurisdiction_court', ''))
                
                # 11. 证据组
                evidence_group = case.get('evidence_group', '')
                self.evidence_group_edit.setText(evidence_group)
                
                # 12. 争议焦点
                self.dispute_focus_edit.setText(case.get('dispute_focus', ''))
                
                # 13. 法律适用 - 同时支持数据库字段名和UI字段名
                self.applicable_law_edit.setText(case.get('legal_application', case.get('applicable_law', '')))
                
                # 14. 案号
                self.case_number_edit.setText(case.get('case_number', ''))
                
                # 15. 开庭情况 - 同时支持数据库字段名和UI字段名
                self.trial_procedure_edit.setText(case.get('trial_procedure', case.get('court_session_date', '')))
                
                # 16. 判决或调解情况
                self.judgment_result_edit.setText(case.get('judgment_result', ''))
                
                # 17. 办案小结 - 同时支持数据库字段名和UI字段名
                self.case_summary_edit.setText(case.get('case_summary', case.get('trial_process', '')))
                
                # 18. 更新时间
                self.updated_at_label.setText(str(case.get('updated_at', '')) if case.get('updated_at') else '')
        except Exception as e:
            QMessageBox.critical(self, "加载错误", f"加载案件数据时出错: {str(e)}")
    
    def save_case(self):
        # 验证必填字段
        if not self.case_name_edit.text().strip():
            QMessageBox.warning(self, "警告", "案件名称不能为空")
            return
        
        # 验证db_manager是否有效
        if not self.db_manager:
            QMessageBox.critical(self, "错误", "数据库连接无效")
            return
        
        # 收集表单数据 - 使用与数据库匹配的字段名
        case_data = {
            'case_name': self.case_name_edit.text().strip(),
            'plaintiff_basic_info': self.plaintiff_basic_info_edit.toPlainText().strip(),
            'defendant_basic_info': self.defendant_basic_info_edit.toPlainText().strip(),
            'third_party_basic_info': self.third_party_basic_info_edit.toPlainText().strip(),
            'case_type': self.case_type_edit.text().strip(),
            'litigation_request': self.litigation_request_edit.toPlainText().strip(),
            'facts_reasons': self.facts_reasons_edit.toPlainText().strip(),
            'jurisdiction_court': self.jurisdiction_court_edit.text().strip(),
            'evidence_group': self.evidence_group_edit.text().strip(),
            'dispute_focus': self.dispute_focus_edit.toPlainText().strip(),
            'legal_application': self.applicable_law_edit.toPlainText().strip(),  # 修正字段名
            'case_number': self.case_number_edit.text().strip(),
            'trial_procedure': self.trial_procedure_edit.toPlainText().strip(),  # 修正字段名
            'judgment_result': self.judgment_result_edit.toPlainText().strip(),
            'case_summary': self.case_summary_edit.toPlainText().strip(),  # 修正字段名
            'updated_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')  # 添加更新时间
        }
        
        try:
            if self.case_id:
                # 确保case_id是整数
                try:
                    case_id_int = int(self.case_id)
                except (ValueError, TypeError):
                    QMessageBox.critical(self, "错误", "案件ID格式错误")
                    return
                
                # 更新案件
                result = self.db_manager.update_case(case_id_int, case_data)
                
                if result:
                    QMessageBox.information(self, "成功", "案件更新成功")
                    self.accept()
                else:
                    QMessageBox.critical(self, "错误", "案件更新失败，请检查案件是否存在")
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