import sys
import json
import os
import webbrowser
from datetime import datetime, timedelta

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QButtonGroup, QRadioButton, QMessageBox,
    QSizePolicy, QAbstractItemView, QToolButton, QSpacerItem,
    QProgressBar, QStackedWidget, QCheckBox
)
from PySide6.QtCore import (
    Qt, QThread, Signal, QSettings, QTimer, QPoint, QSize
)
from PySide6.QtGui import (
    QColor, QFont, QCursor, QPalette, QIcon, QDesktopServices
)
from PySide6.QtCore import QUrl

JIRA_URL = "https://avrora-develop.atlassian.net"
DEVELOPER_FIELD = "customfield_10120"
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".jira_tracker_creds.json")

STATUSES_IN_PROGRESS = {"В роботі", "In Progress", "In Review", "Розробка", "До виконання", "Готово до розробки", "Аналіз", "Готово до деплою", "Пауза"}
STATUSES_TESTING_CLIENT = {"Тестування", "На замовнику"}
STATUSES_DONE = {"Done", "Closed", "Resolved", "Виконано", "Закрито"}

STYLESHEET = """
QMainWindow, QWidget#root {
    background: #0f1117;
    color: #e2e8f0;
}
QWidget {
    background: #1a202c;
    border-bottom: 1px solid #2d3748;
    color: #e2e8f0;
    font-family: 'JetBrains Mono', 'Consolas', 'Courier New', monospace;
    font-size: 12px;
}

QFrame#topbar {
    background: #1a202c;
    border-bottom: 1px solid #2d3748;
}
QLabel#app_title {
    font-size: 15px;
    font-weight: bold;
    color: #63b3ed;
    letter-spacing: 1px;
}
QLabel#hint_label {
    color: #718096;
    font-size: 11px;
}
QLineEdit#cred_input {
    background: #1a202c;
    border: 1px solid #2d3748;
    border-radius: 5px;
    padding: 5px 10px;
    color: #e2e8f0;
    min-width: 200px;
}
QLineEdit#cred_input:focus {
    border-color: #63b3ed;
}

QPushButton#btn_primary {
    background: #2b6cb0;
    color: #fff;
    border: none;
    border-radius: 5px;
    padding: 6px 16px;
    font-weight: bold;
}
QPushButton#btn_primary:hover { background: #3182ce; }
QPushButton#btn_primary:pressed { background: #2c5282; }
QPushButton#btn_primary:disabled { background: #2d3748; color: #4a5568; }

QPushButton#btn_danger {
    background: transparent;
    color: #fc8181;
    border: 1px solid #fc8181;
    border-radius: 5px;
    padding: 5px 12px;
    font-size: 11px;
}
QPushButton#btn_danger:hover { background: #742a2a33; }

QPushButton#btn_refresh {
    background: #1a202c;
    color: #63b3ed;
    border: 1px solid #2d3748;
    border-radius: 5px;
    padding: 6px 14px;
    font-weight: bold;
}
QPushButton#btn_refresh:hover { background: #2d3748; }
QPushButton#btn_refresh:disabled { color: #4a5568; }

QPushButton#mode_btn {
    background: #1a202c;
    color: #a0aec0;
    border: 1px solid #2d3748;
    border-radius: 4px;
    padding: 5px 12px;
    font-size: 11px;
}
QPushButton#mode_btn:hover { background: #2d3748; color: #e2e8f0; }
QPushButton#mode_btn[active="true"] {
    background: #2b6cb0;
    color: #fff;
    border-color: #3182ce;
}

QPushButton#date_btn {
    background: #1a202c;
    color: #a0aec0;
    border: 1px solid #2d3748;
    border-radius: 4px;
    padding: 4px 10px;
    font-size: 11px;
}
QPushButton#date_btn:hover { background: #2d3748; color: #e2e8f0; }
QPushButton#date_btn[active="true"] {
    background: #285e61;
    color: #81e6d9;
    border-color: #38b2ac;
}

QTableWidget {
    background: #111827;
    border: none;
    gridline-color: #1f2937;
    color: #e2e8f0;
    selection-background-color: #1e3a5f;
    alternate-background-color: #0f1117;
}
QTableWidget::item {
    padding: 4px 8px;
    border: none;
}
QTableWidget::item:selected {
    background: #1e3a5f;
    color: #e2e8f0;
}
QHeaderView::section {
    background: #161b27;
    color: #718096;
    border: none;
    border-bottom: 1px solid #2d3748;
    padding: 6px 8px;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 0.5px;
}

QProgressBar {
    background: #1a202c;
    border: none;
    border-radius: 2px;
    height: 3px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: #63b3ed;
    border-radius: 2px;
}

QLabel#status_bar {
    color: #718096;
    font-size: 11px;
    padding: 2px 0;
}

QScrollBar:vertical {
    background: #1a202c;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #4a5568;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover { background: #718096; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QScrollBar:horizontal {
    background: #1a202c;
    height: 8px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #4a5568;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover { background: #718096; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
"""


class FetchThread(QThread):
    progress = Signal(str)
    finished = Signal(object)
    error = Signal(str)

    def __init__(self, email, token):
        super().__init__()
        self.email = email
        self.token = token

    def run(self):
        try:
            from atlassian import Jira
            import pandas as pd

            self.progress.emit("Підключення до Jira…")
            jira = Jira(JIRA_URL, username=self.email, password=self.token, cloud=True)

            jql = """
                assignee = currentUser()
                OR reporter = currentUser()
                OR "Developer[User Picker (single user)]" = currentUser()
            """

            all_issues = []
            is_last = False
            next_page_token = None

            while not is_last:
                response = jira.enhanced_jql(
                    jql,
                    fields="summary,status,assignee,reporter,priority,issuetype,project,"
                           "created,updated,resolutiondate,statuscategorychangedate,"
                           f"{DEVELOPER_FIELD},customfield_10031,duedate",
                    nextPageToken=next_page_token
                )
                all_issues.extend(response.get("issues", []))
                self.progress.emit(f"Завантажено: {len(all_issues)} задач…")
                is_last = response.get("isLast", True)
                if not is_last:
                    next_page_token = response.get("nextPageToken")

            self.progress.emit("Обробка даних…")
            me = jira.myself()
            my_display = me.get("displayName", "")

            df = pd.DataFrame([
                {
                    "key": issue["key"],
                    "summary": issue["fields"]["summary"],
                    "status": issue["fields"]["status"]["name"],
                    "assignee": (issue["fields"]["assignee"] or {}).get("displayName"),
                    "author": issue["fields"]["reporter"]["displayName"],
                    "developer": (issue["fields"].get(DEVELOPER_FIELD) or {}).get("displayName"),
                    "priority": (issue["fields"].get("priority") or {}).get("name"),
                    "type": issue["fields"]["issuetype"]["name"],
                    "project": issue["fields"]["project"]["name"],
                    "created": issue["fields"]["created"],
                    "updated": issue["fields"]["updated"],
                    "closed_at": issue["fields"].get("resolutiondate"),
                    "status_changed_at": issue["fields"].get("statuscategorychangedate"),
                    "crm_link": issue["fields"].get("customfield_10031"),
                    "due_date": issue["fields"].get("duedate"),
                }
                for issue in all_issues
            ])

            df["link"] = JIRA_URL + "/browse/" + df["key"]
            for col in ["created", "updated", "closed_at", "status_changed_at"]:
                df[col] = pd.to_datetime(df[col], utc=True, errors="coerce").dt.tz_convert(None).dt.floor("s")
            df["due_date"] = pd.to_datetime(df["due_date"], errors="coerce").dt.normalize()
            df["_my_display"] = my_display

            self.finished.emit(df)
        except Exception as e:
            self.error.emit(str(e))


class LinkItem(QTableWidgetItem):
    def __init__(self, text, url=""):
        super().__init__(text)
        self.url = url
        if url:
            self.setForeground(QColor("#63b3ed"))
            font = self.font()
            font.setUnderline(True)
            self.setFont(font)
            self.setToolTip(url)


class MainWindow(QMainWindow):
    MODES = [
        ("inprogress",   "В роботі"),
        ("closed_today", "Закриті сьогодні"),
        ("all",          "Всі"),
        ("overdue",      "В роботі прострочені"),
        ("test_client",  "Тестування / Замовник"),
    ]
    DATE_OFFSETS = [("yesterday", "Вчора"), ("today", "Сьогодні"), ("tomorrow", "Завтра")]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Jira Tracker")
        self.resize(1300, 750)
        self.df = None
        self.current_mode = "inprogress"
        self.date_offset = 0
        self.fetch_thread = None

        self._build_ui()
        self._load_credentials()
        self.setStyleSheet(STYLESHEET)

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_topbar())

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setFixedHeight(3)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        layout.addWidget(self._build_toolbar())
        layout.addWidget(self._build_table())
        layout.addWidget(self._build_statusbar())

    def _build_topbar(self):
        frame = QFrame()
        frame.setObjectName("topbar")
        frame.setFixedHeight(56)
        h = QHBoxLayout(frame)
        h.setContentsMargins(16, 0, 16, 0)
        h.setSpacing(12)

        title = QLabel("◈ JIRA TRACKER")
        title.setObjectName("app_title")
        h.addWidget(title)

        h.addSpacing(20)

        h.addWidget(self._label("Email:"))
        self.email_input = QLineEdit()
        self.email_input.setObjectName("cred_input")
        self.email_input.setPlaceholderText("user@example.com")
        self.email_input.setFixedWidth(210)
        h.addWidget(self.email_input)

        h.addWidget(self._label("API Токен:"))
        self.token_input = QLineEdit()
        self.token_input.setObjectName("cred_input")
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.setPlaceholderText("••••••••••••••••")
        self.token_input.setFixedWidth(210)
        h.addWidget(self.token_input)

        hint = QLabel('<a href="https://id.atlassian.com/manage-profile/security/api-tokens" '
                      'style="color:#4299e1;text-decoration:none;">Отримати токен ↗</a>')
        hint.setObjectName("hint_label")
        hint.setOpenExternalLinks(True)
        hint.setToolTip("Atlassian → Profile → Security → API tokens → Create")
        h.addWidget(hint)

        h.addStretch()

        self.btn_forget = QPushButton("Забути акаунт")
        self.btn_forget.setObjectName("btn_danger")
        self.btn_forget.clicked.connect(self._forget_account)
        h.addWidget(self.btn_forget)

        self.btn_load = QPushButton("⟳  Завантажити")
        self.btn_load.setObjectName("btn_primary")
        self.btn_load.clicked.connect(self._start_fetch)
        h.addWidget(self.btn_load)

        return frame

    def _build_toolbar(self):
        frame = QFrame()
        frame.setFixedHeight(44)
        h = QHBoxLayout(frame)
        h.setContentsMargins(14, 0, 14, 0)
        h.setSpacing(6)

        self.mode_btns = {}
        for key, label in self.MODES:
            btn = QPushButton(label)
            btn.setObjectName("mode_btn")
            btn.setProperty("active", key == self.current_mode)
            btn.clicked.connect(lambda checked, k=key: self._set_mode(k))
            h.addWidget(btn)
            self.mode_btns[key] = btn

        h.addStretch()

        h.addWidget(self._label("Дата:"))
        self.date_btns = {}
        for key, label in self.DATE_OFFSETS:
            btn = QPushButton(label)
            btn.setObjectName("date_btn")
            btn.setProperty("active", key == "today")
            btn.clicked.connect(lambda checked, k=key: self._set_date(k))
            h.addWidget(btn)
            self.date_btns[key] = btn

        h.addSpacing(12)

        self.btn_refresh = QPushButton("↻")
        self.btn_refresh.setObjectName("btn_refresh")
        self.btn_refresh.setToolTip("Оновити дані")
        self.btn_refresh.setFixedWidth(36)
        self.btn_refresh.clicked.connect(self._start_fetch)
        h.addWidget(self.btn_refresh)

        return frame

    def _build_table(self):
        self.table = QTableWidget()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "Ключ", "Тема", "Статус", "Виконавець", "Автор",
            "Розробник", "Пріоритет", "Проект", "Дедлайн", "CRM"
        ])
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(True)
        self.table.setSortingEnabled(True)
        self.table.setWordWrap(False)
        self.table.doubleClicked.connect(self._on_double_click)
        self.table.cellClicked.connect(self._on_cell_click)

        for i, w in enumerate([90, 0, 140, 130, 110, 130, 90, 130, 90, 60]):
            if w:
                self.table.setColumnWidth(i, w)

        return self.table

    def _build_statusbar(self):
        frame = QFrame()
        frame.setFixedHeight(24)
        h = QHBoxLayout(frame)
        h.setContentsMargins(14, 0, 14, 0)
        self.status_label = QLabel("Немає даних")
        self.status_label.setObjectName("status_bar")
        h.addWidget(self.status_label)
        h.addStretch()
        self.count_label = QLabel("")
        self.count_label.setObjectName("status_bar")
        h.addWidget(self.count_label)
        return frame

    def _label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("hint_label")
        return lbl

    def _load_credentials(self):
        try:
            if os.path.exists(SETTINGS_FILE):
                with open(SETTINGS_FILE, "r") as f:
                    data = json.load(f)
                self.email_input.setText(data.get("email", ""))
                self.token_input.setText(data.get("token", ""))
                if data.get("email") and data.get("token"):
                    QTimer.singleShot(300, self._start_fetch)
        except Exception:
            pass

    def _save_credentials(self):
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump({
                    "email": self.email_input.text().strip(),
                    "token": self.token_input.text().strip()
                }, f)
        except Exception:
            pass

    def _forget_account(self):
        reply = QMessageBox.question(
            self, "Забути акаунт",
            "Видалити збережені email та токен?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.email_input.clear()
            self.token_input.clear()
            self.df = None
            self.table.setRowCount(0)
            self.status_label.setText("Акаунт видалено")
            try:
                os.remove(SETTINGS_FILE)
            except Exception:
                pass

    def _start_fetch(self):
        email = self.email_input.text().strip()
        token = self.token_input.text().strip()
        if not email or not token:
            QMessageBox.warning(self, "Помилка", "Введіть email та API-токен")
            return

        self._save_credentials()
        self.btn_load.setEnabled(False)
        self.btn_refresh.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.status_label.setText("Завантаження…")

        self.fetch_thread = FetchThread(email, token)
        self.fetch_thread.progress.connect(self._on_progress)
        self.fetch_thread.finished.connect(self._on_fetch_done)
        self.fetch_thread.error.connect(self._on_fetch_error)
        self.fetch_thread.start()

    def _on_progress(self, msg):
        self.status_label.setText(msg)

    def _on_fetch_done(self, df):
        self.df = df
        self.progress_bar.setVisible(False)
        self.btn_load.setEnabled(True)
        self.btn_refresh.setEnabled(True)
        self.status_label.setText(f"Завантажено {len(df)} задач · оновлено о {datetime.now().strftime('%H:%M:%S')}")
        self._refresh_table()

    def _on_fetch_error(self, msg):
        self.progress_bar.setVisible(False)
        self.btn_load.setEnabled(True)
        self.btn_refresh.setEnabled(True)
        self.status_label.setText(f"Помилка: {msg[:80]}")
        QMessageBox.critical(self, "Помилка завантаження", msg)

    def _set_mode(self, key):
        self.current_mode = key
        for k, btn in self.mode_btns.items():
            btn.setProperty("active", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._refresh_table()

    def _set_date(self, key):
        self.date_offset = {"yesterday": -1, "today": 0, "tomorrow": 1}[key]
        for k, btn in self.date_btns.items():
            btn.setProperty("active", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._refresh_table()

    def _get_today(self):
        return (datetime.now() + timedelta(days=self.date_offset)).date()

    def _refresh_table(self):
        if self.df is None:
            return
        import pandas as pd

        df = self.df.copy()
        today = self._get_today()
        my_display = df["_my_display"].iloc[0] if len(df) else ""

        if self.current_mode == "closed_today":
            df = df[df["closed_at"].notna() & (df["closed_at"].dt.date == today)]
        elif self.current_mode == "inprogress":
            df = df[df["status"].isin(STATUSES_IN_PROGRESS)]
        elif self.current_mode == "overdue":
            df = df[
                df["status"].isin(STATUSES_IN_PROGRESS) &
                df["due_date"].notna() &
                (df["due_date"].dt.date < today)
            ]
        elif self.current_mode == "test_client":
            df = df[df["status"].isin(STATUSES_TESTING_CLIENT)]

        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        self.table.setRowCount(len(df))

        for row_idx, (_, row) in enumerate(df.iterrows()):
            is_author   = row["author"] == my_display
            is_executor = (row["assignee"] == my_display or row["developer"] == my_display)

            row_color = None
            if row["due_date"] is not None and pd.notna(row["due_date"]):
                due = row["due_date"].date() if hasattr(row["due_date"], "date") else None
                if due:
                    if due < today:
                        if is_executor:
                            row_color = QColor("#3b1515")
                        elif is_author:
                            row_color = QColor("#2d2a10")
                    elif due == today:
                        if is_executor:
                            row_color = QColor("#2d1f0a")

            due_str = ""
            if row["due_date"] is not None and pd.notna(row["due_date"]):
                due_str = row["due_date"].strftime("%d.%m.%Y")

            cells = [
                LinkItem(str(row["key"]), row.get("link", "")),
                QTableWidgetItem(str(row["summary"] or "")),
                QTableWidgetItem(str(row["status"] or "")),
                QTableWidgetItem(str(row["assignee"] or "")),
                QTableWidgetItem(str(row["author"] or "")),
                QTableWidgetItem(str(row["developer"] or "")),
                QTableWidgetItem(str(row["priority"] or "")),
                QTableWidgetItem(str(row["project"] or "")),
                QTableWidgetItem(due_str),
                LinkItem("CRM ↗" if row.get("crm_link") else "", row.get("crm_link") or ""),
            ]

            for col_idx, item in enumerate(cells):
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
                if row_color:
                    item.setBackground(row_color)
                self.table.setItem(row_idx, col_idx, item)

            self.table.setRowHeight(row_idx, 26)

        self.table.setSortingEnabled(True)
        self.count_label.setText(f"{len(df)} задач")

    def _on_cell_click(self, row, col):
        item = self.table.item(row, col)
        if isinstance(item, LinkItem) and item.url:
            QDesktopServices.openUrl(QUrl(item.url))

    def _on_double_click(self, index):
        row = index.row()
        key_item = self.table.item(row, 0)
        if isinstance(key_item, LinkItem) and key_item.url:
            QDesktopServices.openUrl(QUrl(key_item.url))


try:
    import pandas as pd
except ImportError:
    print("Встановіть залежності: pip install atlassian-python-api pandas PySide6")
    sys.exit(1)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())