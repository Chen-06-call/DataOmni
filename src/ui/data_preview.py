"""预览/查找纯数据计算，以及只在主线程运行的表格交互控制器。"""
import tkinter as tk
from tkinter import filedialog

import numpy as np
import pandas as pd
from src.core.file_converter import summarize_data, export_data

MAX_PREVIEW_ROWS = 1000


def preview_limit(choice, custom="200"):
    if choice == "全部":
        return MAX_PREVIEW_ROWS
    if choice == "自定义":
        try:
            count = int(custom)
        except (ValueError, TypeError) as exc:
            raise ValueError("自定义预览行数必须是正整数。") from exc
        if count < 1:
            raise ValueError("自定义预览行数必须是正整数。")
        return min(count, MAX_PREVIEW_ROWS)
    return {"前10行": 10, "前50行": 50, "前100行": 100}.get(choice, 10)


def prepare_summary(frame):
    stats = summarize_data(frame)
    stats["缺失率"] = stats["缺失率"].map(lambda value: f"{value:.1%}")
    missing = frame.isna()
    return stats, int(missing.sum().sum()), int(missing.any(axis=1).sum())


def find_rows(frame, keyword):
    """字面量、不区分大小写搜索全部单元格，不复制整张字符串表。"""
    if not keyword.strip():
        raise ValueError("请输入查找关键词。")
    matches = np.zeros(len(frame), dtype=bool)
    for column in frame:
        matches |= frame[column].astype("string").str.contains(keyword, case=False, regex=False, na=False).to_numpy(dtype=bool)
    return np.flatnonzero(matches)


class PreviewInteractions:
    """隔离预览交互，不用显示文本或 DataFrame 索引反推原数据行。"""

    def __init__(self, app, tree):
        self.app, self.tree = app, tree
        self.source = self.dataset = None
        self.row_positions = {}
        self.column_positions = {}
        self.widths = {}
        self.alignment = "按列类型"
        self.cell = None
        self.drag = None
        self.menu = tk.Menu(tree, tearoff=False)
        for label, action in (("复制单元格", self.copy_cell), ("复制整行", self.copy_row),
                              ("导出选中行", self.export_selected)):
            self.menu.add_command(label=label, command=lambda fn=action: app.guard(fn))
        tree.configure(selectmode="extended")
        # Widget 绑定先于 Treeview 类绑定；拖拽时 break 阻止原生类再次调整列宽。
        for sequence, handler in (("<Motion>", self.motion), ("<Leave>", self.leave),
                                  ("<ButtonPress-1>", self.press), ("<B1-Motion>", self.move),
                                  ("<ButtonRelease-1>", self.release), ("<Button-3>", self.popup)):
            tree.bind(sequence, handler, add=True)
        self.apply_theme()

    def apply_theme(self):
        c = self.app.colors
        self.menu.configure(background=c["surface"], foreground=c["ink"],
                            activebackground=c["brand"], activeforeground=c["selection_fg"],
                            disabledforeground=c["subtle"], relief="flat", borderwidth=1,
                            font=(self.app.font, -self.app.px(14)))

    def begin_render(self):
        """每次重绘废弃右键上下文；新数据集不继承上次数据集的列宽。"""
        self.menu.unpost()
        self.cell = self.drag = None
        self.tree.configure(cursor="")
        self.source = None
        self.row_positions.clear()
        if self.dataset is not self.app.session.original:
            self.dataset = self.app.session.original
            self.widths.clear()

    def finish_render(self, source, start=0):
        self.source = source
        self.row_positions = {item: start + offset for offset, item in enumerate(self.tree.get_children())}
        self.column_positions = {ident: offset for offset, ident in enumerate(self.tree["columns"])}
        for ident, offset in self.column_positions.items():
            name = source.columns[offset]
            if name in self.widths:
                self.tree.column(ident, width=self.widths[name], stretch=False)
        self.apply_alignment()

    def set_alignment(self, value):
        if value not in {"按列类型", "全局居中", "全局靠左", "全局靠右"}:
            raise ValueError("请选择有效的表格对齐方式。")
        self.alignment = value
        self.apply_alignment()

    def apply_alignment(self):
        """只改变显示列的 anchor，不触碰底层 DataFrame 或列宽。"""
        for ident in self.tree["columns"]:
            if self.alignment == "全局居中":
                anchor = "center"
            elif self.alignment == "全局靠左":
                anchor = "w"
            elif self.alignment == "全局靠右":
                anchor = "e"
            elif self.source is not None:
                column = self.source.columns[self.column_positions.get(ident, 0)]
                anchor = "e" if pd.api.types.is_numeric_dtype(self.source[column]) and not pd.api.types.is_bool_dtype(self.source[column]) else "w"
            else:
                anchor = "w"
            self.tree.column(ident, anchor=anchor)

    def _display_columns(self):
        display = self.tree["displaycolumns"]
        return list(self.tree["columns"]) if display == ("#all",) else [self.tree.column(c, "id") for c in display]

    def boundary_at(self, x, y):
        """以表格实际列宽和滚动偏移计算表头分界；不把数据区拖选当作缩放。"""
        if self.tree.identify_region(x, y) not in {"heading", "separator"}:
            return None
        columns = self._display_columns()
        total = sum(int(self.tree.column(c, "width")) for c in columns)
        edge = 1 - round(self.tree.xview()[0] * total)
        nearest = None
        tolerance = max(3, self.app.px(3))
        for ident in columns:
            edge += int(self.tree.column(ident, "width"))
            distance = abs(x - edge)
            if distance <= tolerance and (nearest is None or distance < nearest[0]):
                nearest = distance, ident
        return nearest[1] if nearest else None

    def motion(self, event):
        if self.drag is not None:
            return "break"
        if self.boundary_at(event.x, event.y) is not None:
            self.tree.configure(cursor="sb_h_double_arrow")
            return "break"
        self.tree.configure(cursor="")

    def leave(self, _event):
        if self.drag is None:
            self.tree.configure(cursor="")

    def press(self, event):
        ident = self.boundary_at(event.x, event.y)
        if ident is None:
            return
        # 进入手动调宽后锁住其他列的实际宽度，防止 ttk 为填满容器自动挤窄邻列。
        widths = {column: int(self.tree.column(column, "width")) for column in self.tree["columns"]}
        for column, width in widths.items():
            self.tree.column(column, width=width, stretch=False)
        self.drag = (ident, event.x_root, int(self.tree.column(ident, "width")))
        self.tree.configure(cursor="sb_h_double_arrow")
        return "break"

    def move(self, event):
        if self.drag is None:
            return
        ident, origin, width = self.drag
        minimum = int(self.tree.column(ident, "minwidth"))
        self.tree.column(ident, width=max(minimum, width + event.x_root - origin), stretch=False)
        self.tree.refresh_guides()
        return "break"

    def release(self, event):
        if self.drag is None:
            return
        self.move(event)
        if self.source is not None:
            for ident, position in self.column_positions.items():
                self.widths[self.source.columns[position]] = int(self.tree.column(ident, "width"))
        self.drag = None
        self.tree.configure(cursor="")
        self.tree.refresh_guides()
        return "break"

    def popup(self, event):
        self.menu.unpost()
        self.cell = None
        if self.app.busy:
            self.app.status_var.set("正在处理中，请完成后再操作表格")
            return "break"
        item = self.tree.identify_row(event.y)
        column = self.tree.identify_column(event.x)
        if item not in self.row_positions or not column or column == "#0":
            return "break"
        ident = self.tree.column(column, "id")
        if ident not in self.column_positions:
            return "break"
        # 右键已选行保留 Ctrl/Shift 多选；右键新行明确切换上下文。
        if item not in self.tree.selection():
            self.tree.selection_set(item)
        self.tree.focus(item)
        self.tree.focus_set()
        self.cell = item, ident
        self.apply_theme()
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()
        return "break"

    def _current_source(self):
        if self.source is None or self.source is not self.app.session.current:
            raise ValueError("数据已变化，请重新在预览表格中选择行。")
        return self.source

    @staticmethod
    def _text(value):
        return "" if pd.api.types.is_scalar(value) and pd.isna(value) else str(value)

    def _copy(self, text, label):
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(text)
        self.app.status_var.set(f"{label}已复制到剪贴板")

    def copy_cell(self):
        source = self._current_source()
        if self.cell is None:
            raise ValueError("请先右键点击要复制的单元格。")
        item, ident = self.cell
        value = source.iat[self.row_positions[item], self.column_positions[ident]]
        self._copy(self._text(value), "单元格")

    def copy_row(self):
        source = self._current_source()
        if self.cell is None:
            raise ValueError("请先右键点击要复制的行。")
        position = self.row_positions[self.cell[0]]
        # iat 逐列取值，不让混合整数/浮点数的整行 Series 将整数提升成浮点文本。
        values = [source.iat[position, column] for column in range(len(source.columns))]
        self._copy("\t".join(self._text(value) for value in values), "整行")

    def export_selected(self):
        source = self._current_source()
        chosen = set(self.tree.selection())
        positions = [position for item, position in self.row_positions.items() if item in chosen]
        if not positions:
            raise ValueError("请先选择要导出的数据行（Ctrl/Shift 支持多选）。")
        path = filedialog.asksaveasfilename(
            parent=self.app.root, title=f"导出选中 {len(positions)} 行", defaultextension=".csv",
            initialfile="DataOmni_Selected_Rows.csv", filetypes=[("CSV", "*.csv"), ("Excel XLSX", "*.xlsx")])
        if not path:
            return
        # 保持行位置而非标签索引，重复索引与搜索跳转后的窗口也不会导错行。
        self.app.run_job("导出选中行", lambda: export_data(source.iloc[positions].copy(deep=True), path),
                         lambda output: f"已导出选中 {len(positions)} 行：{output}")

    def dispose(self):
        self.menu.unpost()
        self.menu.destroy()
