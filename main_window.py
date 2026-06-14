import sys
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QListWidget, QListWidgetItem, QStackedWidget, QLabel,
                             QStatusBar, QMessageBox, QPushButton, QFrame, QScrollArea)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon, QFont, QColor, QPalette

from ui_volunteer import VolunteerWindow
from ui_position import PositionWindow
from ui_schedule import ScheduleWindow
from ui_checkin import CheckinWindow
from ui_training import TrainingWindow
from ui_evaluation import EvaluationWindow
from ui_report import ReportWindow
from database import init_database
from utils import get_upcoming_schedule_warnings


class NavButton(QPushButton):
    def __init__(self, text, icon_text, parent=None):
        super().__init__(text, parent)
        self.icon_text = icon_text
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(60)
        self.setStyleSheet('''
            QPushButton {
                text-align: left;
                padding-left: 20px;
                font-size: 15px;
                border: none;
                background-color: #2c3e50;
                color: #ecf0f1;
                border-left: 4px solid transparent;
            }
            QPushButton:hover {
                background-color: #34495e;
                border-left: 4px solid #3498db;
            }
            QPushButton:checked {
                background-color: #3498db;
                border-left: 4px solid #e74c3c;
                color: white;
                font-weight: bold;
            }
        ''')
        self.setText(f"  {icon_text}  {text}")

    def set_active(self, active):
        self.setChecked(active)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('数字文化馆志愿者排班管理系统')
        self.resize(1400, 900)
        self.setMinimumSize(1200, 700)
        
        self.setup_ui()
        self.setup_connections()
        self.init_windows()
        self.check_warnings()
        
        self.warning_timer = QTimer()
        self.warning_timer.timeout.connect(self.check_warnings)
        self.warning_timer.start(300000)

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        self.setup_navigation(main_layout)
        self.setup_content(main_layout)
        self.setup_statusbar()
        
        self.apply_theme()

    def setup_navigation(self, main_layout):
        nav_container = QFrame()
        nav_container.setFixedWidth(240)
        nav_container.setStyleSheet('background-color: #2c3e50;')
        nav_layout = QVBoxLayout(nav_container)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(0)
        
        header = QFrame()
        header.setStyleSheet('background-color: #1a252f; padding: 20px;')
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        title = QLabel('文化馆志愿者')
        title.setStyleSheet('color: #3498db; font-size: 18px; font-weight: bold; padding: 10px 20px;')
        subtitle = QLabel('排班管理系统')
        subtitle.setStyleSheet('color: #bdc3c7; font-size: 14px; padding: 0 20px 10px;')
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        nav_layout.addWidget(header)
        
        self.nav_buttons = []
        nav_items = [
            ('志愿者档案', '👥'),
            ('岗位需求', '📋'),
            ('排班日历', '📅'),
            ('签到管理', '✍️'),
            ('培训记录', '📚'),
            ('服务评价', '⭐'),
            ('统计报表', '📊'),
        ]
        
        for text, icon in nav_items:
            btn = NavButton(text, icon)
            btn.clicked.connect(lambda checked, b=btn: self.on_nav_clicked(b))
            self.nav_buttons.append(btn)
            nav_layout.addWidget(btn)
        
        nav_layout.addStretch()
        
        footer = QLabel('社教部门 v1.0')
        footer.setStyleSheet('color: #7f8c8d; font-size: 12px; padding: 15px 20px; text-align: center;')
        footer.setAlignment(Qt.AlignCenter)
        nav_layout.addWidget(footer)
        
        main_layout.addWidget(nav_container)

    def setup_content(self, main_layout):
        content_container = QFrame()
        content_container.setStyleSheet('background-color: #f5f6fa;')
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        top_bar = QFrame()
        top_bar.setFixedHeight(60)
        top_bar.setStyleSheet('''
            QFrame {
                background-color: white;
                border-bottom: 1px solid #e0e0e0;
            }
        ''')
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(20, 0, 20, 0)
        
        self.page_title = QLabel('志愿者档案')
        self.page_title.setStyleSheet('font-size: 20px; font-weight: bold; color: #2c3e50;')
        
        self.datetime_label = QLabel()
        self.datetime_label.setStyleSheet('font-size: 13px; color: #7f8c8d;')
        self.update_datetime()
        
        timer = QTimer(self)
        timer.timeout.connect(self.update_datetime)
        timer.start(1000)
        
        top_layout.addWidget(self.page_title)
        top_layout.addStretch()
        top_layout.addWidget(self.datetime_label)
        
        content_layout.addWidget(top_bar)
        
        self.content_stack = QStackedWidget()
        self.content_stack.setStyleSheet('''
            QStackedWidget {
                background-color: #f5f6fa;
            }
        ''')
        content_layout.addWidget(self.content_stack)
        
        main_layout.addWidget(content_container)

    def setup_statusbar(self):
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet('''
            QStatusBar {
                background-color: #1a252f;
                color: #ecf0f1;
                height: 30px;
            }
            QStatusBar QLabel {
                color: #ecf0f1;
                padding: 0 10px;
            }
        ''')
        self.setStatusBar(self.status_bar)
        
        self.warning_label = QLabel('')
        self.warning_label.setStyleSheet('color: #e74c3c; font-weight: bold;')
        self.status_bar.addPermanentWidget(self.warning_label)

    def apply_theme(self):
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(245, 246, 250))
        palette.setColor(QPalette.WindowText, QColor(44, 62, 80))
        palette.setColor(QPalette.Base, QColor(255, 255, 255))
        palette.setColor(QPalette.Text, QColor(44, 62, 80))
        palette.setColor(QPalette.Button, QColor(52, 152, 219))
        palette.setColor(QPalette.ButtonText, QColor(255, 255, 255))
        palette.setColor(QPalette.Highlight, QColor(52, 152, 219))
        palette.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
        self.setPalette(palette)
        
        app_font = QFont('Microsoft YaHei', 10)
        QApplication.setFont(app_font)

    def init_windows(self):
        self.windows = []
        
        volunteer_window = VolunteerWindow()
        position_window = PositionWindow()
        schedule_window = ScheduleWindow()
        checkin_window = CheckinWindow()
        training_window = TrainingWindow()
        evaluation_window = EvaluationWindow()
        report_window = ReportWindow()
        
        for window in [volunteer_window, position_window, schedule_window,
                      checkin_window, training_window, evaluation_window, report_window]:
            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setWidget(window)
            scroll_area.setFrameShape(QFrame.NoFrame)
            self.windows.append(scroll_area)
            self.content_stack.addWidget(scroll_area)
        
        if self.nav_buttons:
            self.nav_buttons[0].set_active(True)
            self.content_stack.setCurrentIndex(0)

    def setup_connections(self):
        pass

    def on_nav_clicked(self, button):
        for btn in self.nav_buttons:
            btn.set_active(btn == button)
        
        index = self.nav_buttons.index(button)
        self.content_stack.setCurrentIndex(index)
        self.page_title.setText(button.text().split('  ')[-1])
        
        if hasattr(self.windows[index].widget(), 'refresh_data'):
            self.windows[index].widget().refresh_data()

    def update_datetime(self):
        now = datetime.now()
        weekday_map = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日']
        weekday = weekday_map[now.weekday()]
        self.datetime_label.setText(f'{now.strftime("%Y年%m月%d日")} {weekday} {now.strftime("%H:%M:%S")}')

    def check_warnings(self):
        try:
            warnings = get_upcoming_schedule_warnings(days_ahead=3)
            if warnings:
                total_missing = sum(w['missing'] for w in warnings)
                self.warning_label.setText(f'⚠️ 缺岗预警：未来3天共缺岗{total_missing}人次')
            else:
                self.warning_label.setText('✅ 排班正常，无缺岗预警')
        except Exception as e:
            self.warning_label.setText('')

    def closeEvent(self, event):
        reply = QMessageBox.question(self, '确认退出',
                                     '确定要退出排班管理系统吗？',
                                     QMessageBox.Yes | QMessageBox.No,
                                     QMessageBox.No)
        if reply == QMessageBox.Yes:
            event.accept()
        else:
            event.ignore()


def main():
    init_database()
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
