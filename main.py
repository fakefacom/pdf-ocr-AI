import sys
import os
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt

# 设置高DPI支持（对于现代显示器）- 必须在创建QApplication之前设置
if hasattr(Qt, "AA_EnableHighDpiScaling"):
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)

if hasattr(Qt, "AA_UseHighDpiPixmaps"):
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 导入主窗口类
from src.ui.main_window import MainWindow

def main():
    # 创建应用程序实例
    app = QApplication(sys.argv)
    
    # 设置应用程序信息
    app.setApplicationName("法律文件PDF-OCR-AI入库系统")
    app.setOrganizationName("LegalTech")
    
    # 捕获未处理的异常
    def handle_exception(exctype, value, traceback):
        # 避免循环导入
        import traceback as tb
        error_info = ''.join(tb.format_exception(exctype, value, traceback))
        QMessageBox.critical(None, "应用程序错误", f"发生未处理的异常:\n{error_info}")
        sys.__excepthook__(exctype, value, traceback)  # 调用原始的异常处理函数
    
    # 设置全局异常处理器
    sys.excepthook = handle_exception
    
    try:
        # 创建并显示主窗口
        window = MainWindow()
        window.show()
        
        # 运行应用程序的主循环
        sys.exit(app.exec_())
    except Exception as e:
        QMessageBox.critical(None, "启动失败", f"应用程序启动失败:\n{str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
