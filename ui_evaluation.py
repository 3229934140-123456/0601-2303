import sys
import csv
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QFormLayout, QLineEdit, QComboBox, QDateEdit, QPushButton, QLabel,
    QDialog, QDialogButtonBox, QMessageBox, QHeaderView, QGroupBox,
    QTextEdit, QSpinBox, QFileDialog, QSplitter, QFrame
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont, QColor, QBrush
from database import get_connection


def get_rating_stars(rating):
    return '★' * rating + '☆' * (5 - rating)


class AddEvaluationDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('新增评价')
        self.resize(500, 450)
        self.init_ui()
        self.load_completed_schedules()

    def init_ui(self):
        layout = QFormLayout()

        self.schedule_combo = QComboBox()
        layout.addRow('选择已完成排班：', self.schedule_combo)

        self.schedule_info_label = QLabel('-')
        self.schedule_info_label.setWordWrap(True)
        self.schedule_info_label.setStyleSheet('color: #666; padding: 5px; background: #f5f5f5; border-radius: 4px;')
        layout.addRow('排班详情：', self.schedule_info_label)

        rating_layout = QHBoxLayout()
        self.rating_spin = QSpinBox()
        self.rating_spin.setRange(1, 5)
        self.rating_spin.setValue(5)
        self.rating_spin.valueChanged.connect(self.update_rating_stars)
        rating_layout.addWidget(self.rating_spin)
        self.rating_stars_label = QLabel(get_rating_stars(5))
        self.rating_stars_label.setFont(QFont('Arial', 14))
        self.rating_stars_label.setStyleSheet('color: #FFD700;')
        rating_layout.addWidget(self.rating_stars_label)
        rating_layout.addStretch()
        layout.addRow('评分（1-5星）：', rating_layout)

        self.feedback_edit = QTextEdit()
        self.feedback_edit.setPlaceholderText('请输入评价反馈内容...')
        self.feedback_edit.setFixedHeight(120)
        layout.addRow('评价反馈：', self.feedback_edit)

        self.evaluator_name_edit = QLineEdit()
        self.evaluator_name_edit.setPlaceholderText('请输入评价人姓名')
        layout.addRow('评价人：', self.evaluator_name_edit)

        self.evaluator_contact_edit = QLineEdit()
        self.evaluator_contact_edit.setPlaceholderText('请输入评价人联系方式（选填）')
        layout.addRow('联系方式：', self.evaluator_contact_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

        self.schedule_combo.currentIndexChanged.connect(self.on_schedule_changed)
        if self.schedule_combo.count() > 0:
            self.on_schedule_changed(0)

    def update_rating_stars(self, value):
        self.rating_stars_label.setText(get_rating_stars(value))

    def load_completed_schedules(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT s.id, s.schedule_date, s.start_time, s.end_time,
                   v.name as volunteer_name, p.name as position_name
            FROM schedules s
            JOIN volunteers v ON s.volunteer_id = v.id
            JOIN positions p ON s.position_id = p.id
            LEFT JOIN evaluations e ON s.id = e.schedule_id
            WHERE s.status = 'completed' AND e.id IS NULL
            ORDER BY s.schedule_date DESC, s.start_time
        ''')
        schedules = cursor.fetchall()
        conn.close()

        if not schedules:
            QMessageBox.information(self, '提示', '暂无可评价的已完成排班')
            self.reject()
            return

        for sched in schedules:
            display_text = f"{sched['schedule_date']} {sched['start_time']}-{sched['end_time']} | {sched['volunteer_name']} - {sched['position_name']}"
            self.schedule_combo.addItem(display_text, sched['id'])

    def on_schedule_changed(self, index):
        if index < 0:
            return
        schedule_id = self.schedule_combo.itemData(index)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT s.*, v.name as volunteer_name, v.phone as volunteer_phone,
                   p.name as position_name, p.type as position_type
            FROM schedules s
            JOIN volunteers v ON s.volunteer_id = v.id
            JOIN positions p ON s.position_id = p.id
            WHERE s.id = ?
        ''', (schedule_id,))
        sched = cursor.fetchone()
        conn.close()

        if sched:
            info_text = (
                f"志愿者：{sched['volunteer_name']}（{sched['volunteer_phone']}）\n"
                f"岗位：{sched['position_name']}（{sched['position_type']}）\n"
                f"时间：{sched['schedule_date']} {sched['start_time']} - {sched['end_time']}"
            )
            self.schedule_info_label.setText(info_text)

    def get_data(self):
        return {
            'schedule_id': self.schedule_combo.currentData(),
            'rating': self.rating_spin.value(),
            'feedback': self.feedback_edit.toPlainText().strip(),
            'evaluator_name': self.evaluator_name_edit.text().strip(),
            'evaluator_contact': self.evaluator_contact_edit.text().strip()
        }

    def accept(self):
        data = self.get_data()
        if not data['schedule_id']:
            QMessageBox.warning(self, '提示', '请选择排班')
            return
        if not data['evaluator_name']:
            QMessageBox.warning(self, '提示', '请输入评价人姓名')
            return
        super().accept()


class EvaluationWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.load_volunteers()
        self.load_evaluations()

    def init_ui(self):
        self.setWindowTitle('服务评价管理')
        self.resize(1200, 750)

        main_layout = QVBoxLayout(self)

        filter_group = QGroupBox('筛选条件')
        filter_layout = QHBoxLayout()

        filter_layout.addWidget(QLabel('志愿者：'))
        self.volunteer_filter = QComboBox()
        self.volunteer_filter.addItem('全部志愿者', None)
        self.volunteer_filter.currentIndexChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.volunteer_filter)

        filter_layout.addWidget(QLabel('日期范围：'))
        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDisplayFormat('yyyy-MM-dd')
        self.start_date_edit.setDate(QDate.currentDate().addMonths(-1))
        self.start_date_edit.dateChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.start_date_edit)

        filter_layout.addWidget(QLabel('至'))
        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDisplayFormat('yyyy-MM-dd')
        self.end_date_edit.setDate(QDate.currentDate())
        self.end_date_edit.dateChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.end_date_edit)

        filter_layout.addWidget(QLabel('评分：'))
        self.rating_filter = QComboBox()
        self.rating_filter.addItem('全部评分', 'all')
        self.rating_filter.addItem('高分（4-5星）', 'high')
        self.rating_filter.addItem('低分（1-2星）', 'low')
        self.rating_filter.currentIndexChanged.connect(self.apply_filters)
        filter_layout.addWidget(self.rating_filter)

        self.reset_filter_btn = QPushButton('重置筛选')
        self.reset_filter_btn.clicked.connect(self.reset_filters)
        filter_layout.addWidget(self.reset_filter_btn)

        filter_layout.addStretch()
        filter_group.setLayout(filter_layout)
        main_layout.addWidget(filter_group)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton('新增评价')
        self.add_btn.clicked.connect(self.add_evaluation)
        self.add_btn.setStyleSheet('background: #4CAF50; color: white; padding: 8px 20px;')
        btn_layout.addWidget(self.add_btn)

        self.refresh_btn = QPushButton('刷新')
        self.refresh_btn.clicked.connect(self.load_evaluations)
        btn_layout.addWidget(self.refresh_btn)

        self.export_btn = QPushButton('导出记录')
        self.export_btn.clicked.connect(self.export_evaluations)
        btn_layout.addWidget(self.export_btn)

        self.delete_btn = QPushButton('删除评价')
        self.delete_btn.clicked.connect(self.delete_evaluation)
        btn_layout.addWidget(self.delete_btn)

        btn_layout.addStretch()
        main_layout.addLayout(btn_layout)

        splitter = QSplitter(Qt.Vertical)

        self.evaluation_table = QTableWidget(0, 7)
        self.evaluation_table.setHorizontalHeaderLabels([
            'ID', '志愿者', '岗位', '日期', '评分', '反馈', '评价人'
        ])
        self.evaluation_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.evaluation_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.evaluation_table.verticalHeader().setVisible(False)
        self.evaluation_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.evaluation_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.evaluation_table.setSelectionMode(QTableWidget.SingleSelection)
        self.evaluation_table.itemSelectionChanged.connect(self.on_evaluation_selected)
        splitter.addWidget(self.evaluation_table)

        stats_group = QGroupBox('评价统计')
        stats_layout = QHBoxLayout()

        self.avg_rating_label = QLabel('平均评分：-')
        self.avg_rating_label.setFont(QFont('Microsoft YaHei', 12, QFont.Bold))
        self.avg_rating_label.setStyleSheet('padding: 10px; background: #e8f5e9; border-radius: 8px;')
        stats_layout.addWidget(self.avg_rating_label)

        self.total_count_label = QLabel('评价总数：-')
        self.total_count_label.setFont(QFont('Microsoft YaHei', 12, QFont.Bold))
        self.total_count_label.setStyleSheet('padding: 10px; background: #e3f2fd; border-radius: 8px;')
        stats_layout.addWidget(self.total_count_label)

        self.rating_distribution_layout = QHBoxLayout()
        self.rating_labels = {}
        for i in range(5, 0, -1):
            label_frame = QFrame()
            label_layout = QVBoxLayout(label_frame)
            label_layout.setContentsMargins(8, 8, 8, 8)
            star_label = QLabel(f'{i}星 {get_rating_stars(i)}')
            star_label.setAlignment(Qt.AlignCenter)
            count_label = QLabel('0')
            count_label.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
            count_label.setAlignment(Qt.AlignCenter)
            label_layout.addWidget(star_label)
            label_layout.addWidget(count_label)
            label_frame.setStyleSheet('background: #fff3e0; border-radius: 8px;')
            self.rating_labels[i] = count_label
            self.rating_distribution_layout.addWidget(label_frame)

        stats_layout.addLayout(self.rating_distribution_layout)
        stats_group.setLayout(stats_layout)
        splitter.addWidget(stats_group)

        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)
        main_layout.addWidget(splitter)

        detail_group = QGroupBox('评价详情')
        detail_layout = QFormLayout()

        self.detail_volunteer = QLabel('-')
        self.detail_position = QLabel('-')
        self.detail_date = QLabel('-')
        self.detail_rating = QLabel('-')
        self.detail_evaluator = QLabel('-')
        self.detail_contact = QLabel('-')
        self.detail_feedback = QTextEdit()
        self.detail_feedback.setReadOnly(True)
        self.detail_feedback.setFixedHeight(80)

        detail_layout.addRow('志愿者：', self.detail_volunteer)
        detail_layout.addRow('岗位：', self.detail_position)
        detail_layout.addRow('日期：', self.detail_date)
        detail_layout.addRow('评分：', self.detail_rating)
        detail_layout.addRow('评价人：', self.detail_evaluator)
        detail_layout.addRow('联系方式：', self.detail_contact)
        detail_layout.addRow('反馈内容：', self.detail_feedback)

        detail_group.setLayout(detail_layout)
        main_layout.addWidget(detail_group)

    def load_volunteers(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, name FROM volunteers WHERE status = "active" ORDER BY name')
        volunteers = cursor.fetchall()
        conn.close()

        for vol in volunteers:
            self.volunteer_filter.addItem(vol['name'], vol['id'])

    def load_evaluations(self):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT e.id, e.schedule_id, e.rating, e.feedback, e.evaluator_name,
                   e.evaluator_contact, e.created_at,
                   v.name as volunteer_name, p.name as position_name,
                   s.schedule_date
            FROM evaluations e
            JOIN schedules s ON e.schedule_id = s.id
            JOIN volunteers v ON s.volunteer_id = v.id
            JOIN positions p ON s.position_id = p.id
            ORDER BY e.created_at DESC
        ''')
        self.all_evaluations = cursor.fetchall()
        conn.close()

        self.apply_filters()

    def apply_filters(self):
        volunteer_id = self.volunteer_filter.currentData()
        start_date = self.start_date_edit.date().toString('yyyy-MM-dd')
        end_date = self.end_date_edit.date().toString('yyyy-MM-dd')
        rating_filter = self.rating_filter.currentData()

        filtered = []
        for eval_item in self.all_evaluations:
            if volunteer_id is not None:
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute('SELECT volunteer_id FROM schedules WHERE id = ?', (eval_item['schedule_id'],))
                sched = cursor.fetchone()
                conn.close()
                if sched and sched['volunteer_id'] != volunteer_id:
                    continue

            if eval_item['schedule_date'] < start_date or eval_item['schedule_date'] > end_date:
                continue

            if rating_filter == 'high' and eval_item['rating'] < 4:
                continue
            if rating_filter == 'low' and eval_item['rating'] > 2:
                continue

            filtered.append(eval_item)

        self.display_evaluations(filtered)
        self.update_statistics(filtered)

    def display_evaluations(self, evaluations):
        self.evaluation_table.setRowCount(0)

        for eval_item in evaluations:
            row = self.evaluation_table.rowCount()
            self.evaluation_table.insertRow(row)

            id_item = QTableWidgetItem(str(eval_item['id']))
            id_item.setData(Qt.UserRole, eval_item['id'])
            self.evaluation_table.setItem(row, 0, id_item)

            self.evaluation_table.setItem(row, 1, QTableWidgetItem(eval_item['volunteer_name']))
            self.evaluation_table.setItem(row, 2, QTableWidgetItem(eval_item['position_name']))
            self.evaluation_table.setItem(row, 3, QTableWidgetItem(eval_item['schedule_date']))

            rating_item = QTableWidgetItem(f"{get_rating_stars(eval_item['rating'])} ({eval_item['rating']})")
            rating_item.setFont(QFont('Arial', 10))
            if eval_item['rating'] >= 4:
                rating_item.setForeground(QBrush(QColor('#4CAF50')))
            elif eval_item['rating'] <= 2:
                rating_item.setForeground(QBrush(QColor('#f44336')))
            else:
                rating_item.setForeground(QBrush(QColor('#FF9800')))
            self.evaluation_table.setItem(row, 4, rating_item)

            feedback_text = eval_item['feedback'] or '（无反馈）'
            if len(feedback_text) > 30:
                feedback_text = feedback_text[:30] + '...'
            self.evaluation_table.setItem(row, 5, QTableWidgetItem(feedback_text))

            evaluator_text = eval_item['evaluator_name'] or '-'
            if eval_item['evaluator_contact']:
                evaluator_text += f'（{eval_item["evaluator_contact"]}）'
            self.evaluation_table.setItem(row, 6, QTableWidgetItem(evaluator_text))

        self.current_evaluations = evaluations

    def update_statistics(self, evaluations):
        total_count = len(evaluations)
        self.total_count_label.setText(f'评价总数：{total_count}')

        if total_count > 0:
            avg_rating = sum(e['rating'] for e in evaluations) / total_count
            self.avg_rating_label.setText(f'平均评分：{avg_rating:.1f} {get_rating_stars(round(avg_rating))}')
        else:
            self.avg_rating_label.setText('平均评分：-')

        rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for e in evaluations:
            rating_counts[e['rating']] += 1

        for i in range(5, 0, -1):
            self.rating_labels[i].setText(str(rating_counts[i]))

    def reset_filters(self):
        self.volunteer_filter.setCurrentIndex(0)
        self.start_date_edit.setDate(QDate.currentDate().addMonths(-1))
        self.end_date_edit.setDate(QDate.currentDate())
        self.rating_filter.setCurrentIndex(0)

    def on_evaluation_selected(self):
        current_row = self.evaluation_table.currentRow()
        if current_row < 0:
            self.clear_detail()
            return

        item = self.evaluation_table.item(current_row, 0)
        if not item:
            return

        eval_id = item.data(Qt.UserRole)
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT e.*, v.name as volunteer_name, p.name as position_name,
                   s.schedule_date, s.start_time, s.end_time
            FROM evaluations e
            JOIN schedules s ON e.schedule_id = s.id
            JOIN volunteers v ON s.volunteer_id = v.id
            JOIN positions p ON s.position_id = p.id
            WHERE e.id = ?
        ''', (eval_id,))
        eval_item = cursor.fetchone()
        conn.close()

        if eval_item:
            self.detail_volunteer.setText(eval_item['volunteer_name'])
            self.detail_position.setText(eval_item['position_name'])
            self.detail_date.setText(
                f"{eval_item['schedule_date']} {eval_item['start_time']}-{eval_item['end_time']}"
            )
            self.detail_rating.setText(
                f"{get_rating_stars(eval_item['rating'])} ({eval_item['rating']}星)"
            )
            self.detail_evaluator.setText(eval_item['evaluator_name'] or '-')
            self.detail_contact.setText(eval_item['evaluator_contact'] or '-')
            self.detail_feedback.setPlainText(eval_item['feedback'] or '（无反馈内容）')

    def clear_detail(self):
        self.detail_volunteer.setText('-')
        self.detail_position.setText('-')
        self.detail_date.setText('-')
        self.detail_rating.setText('-')
        self.detail_evaluator.setText('-')
        self.detail_contact.setText('-')
        self.detail_feedback.setPlainText('')

    def add_evaluation(self):
        dialog = AddEvaluationDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO evaluations (schedule_id, rating, feedback, evaluator_name, evaluator_contact)
                    VALUES (?, ?, ?, ?, ?)
                ''', (data['schedule_id'], data['rating'], data['feedback'],
                      data['evaluator_name'], data['evaluator_contact']))
                conn.commit()
                QMessageBox.information(self, '成功', '评价添加成功')
                self.load_evaluations()
            except Exception as e:
                QMessageBox.critical(self, '错误', f'添加失败：{str(e)}')
            finally:
                conn.close()

    def delete_evaluation(self):
        current_row = self.evaluation_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, '提示', '请选择要删除的评价记录')
            return

        item = self.evaluation_table.item(current_row, 0)
        eval_id = item.data(Qt.UserRole)

        reply = QMessageBox.question(self, '确认', '确定要删除该评价记录吗？\n删除后无法恢复。')
        if reply == QMessageBox.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute('DELETE FROM evaluations WHERE id = ?', (eval_id,))
                conn.commit()
                QMessageBox.information(self, '成功', '评价删除成功')
                self.load_evaluations()
                self.clear_detail()
            except Exception as e:
                QMessageBox.critical(self, '错误', f'删除失败：{str(e)}')
            finally:
                conn.close()

    def export_evaluations(self):
        if not hasattr(self, 'current_evaluations') or len(self.current_evaluations) == 0:
            QMessageBox.warning(self, '提示', '暂无可导出的评价记录')
            return

        default_filename = f"评价记录_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        file_path, _ = QFileDialog.getSaveFileName(
            self, '导出评价记录', default_filename, 'CSV文件 (*.csv)'
        )

        if not file_path:
            return

        try:
            with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'ID', '志愿者', '岗位', '日期', '时间段',
                    '评分', '星级显示', '反馈内容', '评价人', '联系方式', '评价时间'
                ])

                for eval_item in self.current_evaluations:
                    conn = get_connection()
                    cursor = conn.cursor()
                    cursor.execute(
                        'SELECT start_time, end_time FROM schedules WHERE id = ?',
                        (eval_item['schedule_id'],)
                    )
                    sched = cursor.fetchone()
                    conn.close()

                    writer.writerow([
                        eval_item['id'],
                        eval_item['volunteer_name'],
                        eval_item['position_name'],
                        eval_item['schedule_date'],
                        f"{sched['start_time']}-{sched['end_time']}" if sched else '',
                        eval_item['rating'],
                        get_rating_stars(eval_item['rating']),
                        eval_item['feedback'] or '',
                        eval_item['evaluator_name'] or '',
                        eval_item['evaluator_contact'] or '',
                        eval_item['created_at']
                    ])

            QMessageBox.information(self, '成功', f'评价记录已导出至：\n{file_path}')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'导出失败：{str(e)}')


if __name__ == '__main__':
    from PyQt5.QtWidgets import QApplication
    from database import init_database

    init_database()
    app = QApplication(sys.argv)
    window = EvaluationWindow()
    window.show()
    sys.exit(app.exec_())
