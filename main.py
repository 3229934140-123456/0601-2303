# -*- coding: utf-8 -*-
"""
数字文化馆志愿者排班管理系统
主程序入口
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import init_database

def check_dependencies():
    missing = []
    required = ['PyQt5']
    for pkg in required:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    return missing

def main():
    missing = check_dependencies()
    if missing:
        print(f"缺少依赖库: {', '.join(missing)}")
        print("请运行: pip install PyQt5")
        return
    
    try:
        init_database()
    except Exception as e:
        print(f"数据库初始化错误: {e}")
        return
    
    try:
        from PyQt5.QtWidgets import QApplication
        from main_window import MainWindow
        
        app = QApplication(sys.argv)
        app.setStyle('Fusion')
        
        window = MainWindow()
        window.show()
        
        sys.exit(app.exec_())
    except Exception as e:
        print(f"启动错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()
