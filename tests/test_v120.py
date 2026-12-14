"""预览交互：真实 Tk 事件、剪贴板和 CSV/XLSX，不使用标签索引反推原行。"""
import gc
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from pandas.testing import assert_frame_equal
from src.ui.main_gui import DataOmniApp
from src.ui.ui_theme import THEMES


class PreviewInteractionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        self.preferences = patch("src.ui.ui_theme.preference_path", return_value=self.path/"preferences.json")
        self.preferences.start()
        self.root = tk.Tk()
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(str(args))
        self.app = DataOmniApp(self.root, ui_scale=1)
        self.root.state("normal")
        self.root.geometry("1440x900")
        self.data = pd.DataFrame({"id":[10,20,30,40], "name":["甲","  乙  ","丙","丁"],
                                  "detail":["完整长文本"*70,None,"a\tb","d"],
                                  "value":[1.25,2.5,3.75,4.]}, index=[7,7,8,7])
        self.app._loaded(self.data, "preview interaction fixture")
        self.root.update()
        self.tree = self.app.data_tree
        self.ui = self.app.preview_interactions

    def wait(self):
        deadline = time.monotonic()+45
        while self.app.busy:
            self.root.update()
            self.assertLess(time.monotonic(),deadline)
            time.sleep(.005)
        self.root.update()

    def tearDown(self):
        self.wait()
        self.app.close()
        gc.collect()
        self.preferences.stop()
        self.temp.cleanup()
        self.assertFalse(self.errors,self.errors)

    def cell_point(self, item, column="c1"):
        self.tree.see(item)
        self.root.update()
        box = self.tree.bbox(item,column)
        self.assertTrue(box)
        return box[0]+min(15,box[2]//2),box[1]+box[3]//2

    def right_click(self, item, column="c1", post=False):
        x,y=self.cell_point(item,column)
        if post:
            self.tree.event_generate("<Button-3>",x=x,y=y)
        else:
            with patch.object(self.ui.menu, "tk_popup") as popup:
                self.tree.event_generate("<Button-3>",x=x,y=y)
                popup.assert_called_once()
        self.root.update()

    def boundary(self, column="c0"):
        item=self.tree.get_children()[0]
        x,y,w,h=self.tree.bbox(item,column)
        edge=x+w
        for yy in range(y):
            for xx in range(edge-2,edge+3):
                if self.ui.boundary_at(xx,yy)==column:
                    return xx,yy
        self.fail("No visible header boundary")

    def drag(self,column,delta):
        x,y=self.boundary(column)
        before=self.tree.column(column,"width")
        self.tree.event_generate("<Motion>",x=x,y=y)
        self.assertEqual(str(self.tree.cget("cursor")),"sb_h_double_arrow")
        self.tree.event_generate("<ButtonPress-1>",x=x,y=y)
        self.tree.event_generate("<B1-Motion>",x=x+delta,y=y)
        self.tree.event_generate("<ButtonRelease-1>",x=x+delta,y=y)
        self.root.update()
        return before,self.tree.column(column,"width")

    def test_drag_changes_only_target_and_preserves_across_preview(self):
        next_width=self.tree.column("c1","width")
        before,after=self.drag("c0",160)
        self.assertEqual(after,before+160)
        self.assertEqual(self.tree.column("c1","width"),next_width)
        self.assertIsNone(self.ui.drag)
        self.app.preview_range_var.set("前50行")
        self.root.update()
        self.assertEqual(self.tree.column("c0","width"),after)
        self.assertFalse(self.tree.column("c0","stretch"))
        assert_frame_equal(self.app.session.current,self.data)

    def test_scrolled_drag_minimum_width_and_body_untouched(self):
        for ident in self.tree["columns"]:
            self.tree.column(ident,width=500,stretch=False)
        self.root.update()
        self.tree.xview_moveto(.3)
        self.root.update()
        self.assertGreater(self.tree.xview()[0],0)
        # 第二列的右界仍在视口内，坐标必须包含 xview 偏移。
        before,after=self.drag("c1",45)
        self.assertEqual(after,before+45)
        self.drag("c1",-900)
        self.assertEqual(self.tree.column("c1","width"),self.tree.column("c1","minwidth"))
        item=self.tree.get_children()[0]
        x,y=self.cell_point(item,"c2")
        self.assertIsNone(self.ui.boundary_at(x,y))
        self.tree.event_generate("<Motion>",x=x,y=y)
        self.assertNotEqual(str(self.tree.cget("cursor")),"sb_h_double_arrow")

    def test_copy_raw_long_cell_without_display_padding(self):
        item=self.tree.get_children()[0]
        self.right_click(item,"c2")
        self.ui.menu.invoke(0)
        self.assertEqual(self.root.clipboard_get(),self.data.iloc[0,2])
        self.assertGreater(len(self.root.clipboard_get()),200)
        self.assertIn("已复制到剪贴板",self.app.status_var.get())

    def test_copy_row_tabs_whitespace_and_missing(self):
        item=self.tree.get_children()[1]
        self.right_click(item)
        self.ui.menu.invoke(1)
        self.assertEqual(self.root.clipboard_get(),"20\t  乙  \t\t2.5")
        self.right_click(item,"c2")
        self.ui.menu.invoke(0)
        # Windows 空剪贴板可表现为没有 STRING selection。
        try: value=self.root.clipboard_get()
        except tk.TclError: value=""
        self.assertEqual(value,"")

    def test_context_preserves_multi_selection_or_selects_new_row(self):
        items=self.tree.get_children()
        self.assertEqual(str(self.tree.cget("selectmode")),"extended")
        self.tree.selection_set(items[0],items[2])
        self.right_click(items[2])
        self.assertEqual(set(self.tree.selection()),{items[0],items[2]})
        self.right_click(items[1])
        self.assertEqual(self.tree.selection(),(items[1],))
        self.assertEqual(self.tree.focus(),items[1])

    def test_native_ctrl_selection_and_menu_open(self):
        items=self.tree.get_children()
        for item,sequence in ((items[0],"<ButtonPress-1>"),(items[2],"<Control-ButtonPress-1>")):
            x,y=self.cell_point(item)
            self.tree.event_generate(sequence,x=x,y=y)
            self.tree.event_generate("<ButtonRelease-1>",x=x,y=y)
            self.root.update()
        self.assertEqual(set(self.tree.selection()),{items[0],items[2]})
        self.right_click(items[0])
        self.assertEqual(self.ui.menu.entrycget(0,"label"),"复制单元格")
        self.ui.menu.unpost()

    def test_export_duplicate_index_selected_positions_csv_xlsx(self):
        items=self.tree.get_children()
        self.tree.selection_set(items[1],items[3])
        self.right_click(items[3])
        for suffix in ("csv","xlsx"):
            output=self.path/f"subset.{suffix}"
            with patch("src.ui.data_preview.filedialog.asksaveasfilename",return_value=str(output)):
                self.ui.menu.invoke(2)
                self.assertTrue(self.app.busy)
                self.wait()
            frame=(pd.read_csv if suffix=="csv" else pd.read_excel)(output)
            expected=self.data.iloc[[1,3]].reset_index(drop=True)
            assert_frame_equal(frame,expected,check_dtype=False)
            self.assertIn("2 行",self.app.status_var.get())
        assert_frame_equal(self.app.session.current,self.data)

    def test_search_window_export_uses_original_position(self):
        data=pd.DataFrame({"id":range(2500),"text":["x"]*1201+["needle"]+["x"]*1298},index=[5]*2500)
        self.app._loaded(data,"duplicate indices")
        self.app.search_var.set("needle")
        self.app.search_global();self.wait()
        self.assertEqual(self.app._preview_window[0],1200)
        item=self.tree.selection()[0]
        self.right_click(item,"c0")
        self.ui.copy_cell()
        self.assertEqual(self.root.clipboard_get(),"1201")
        output=self.path/"search.csv"
        with patch("src.ui.data_preview.filedialog.asksaveasfilename",return_value=str(output)):
            self.ui.export_selected();self.wait()
        self.assertEqual(pd.read_csv(output).id.tolist(),[1201])
        self.assertLessEqual(len(self.ui.row_positions),1000)

    def test_no_selection_cancel_invalid_context_and_busy(self):
        self.tree.selection_remove(*self.tree.selection())
        with self.assertRaisesRegex(ValueError,"先选择"):
            self.ui.export_selected()
        self.right_click(self.tree.get_children()[0])
        with patch("src.ui.data_preview.filedialog.asksaveasfilename",return_value=""):
            self.ui.export_selected()
        self.assertFalse(self.app.busy)
        with patch.object(self.ui.menu,"tk_popup") as popup:
            self.tree.event_generate("<Button-3>",x=30,y=600)
            popup.assert_not_called()
        self.assertIsNone(self.ui.cell)
        self.app.busy=True
        self.tree.event_generate("<Button-3>",x=50,y=70)
        self.app.busy=False
        self.assertIn("处理中",self.app.status_var.get())

    def test_export_error_restores_state(self):
        self.tree.selection_set(self.tree.get_children()[0])
        with patch("src.ui.data_preview.filedialog.asksaveasfilename",return_value=str(self.path/"bad.csv")), \
             patch("src.ui.data_preview.export_data",side_effect=OSError("readonly")), \
             patch.object(self.app,"error") as error:
            self.ui.export_selected();self.wait();error.assert_called_once()
        self.assertFalse(self.app.busy)
        assert_frame_equal(self.app.session.current,self.data)

    def test_refresh_discards_stale_context_and_new_source_widths(self):
        self.right_click(self.tree.get_children()[0])
        self.drag("c0",100)
        self.app.preview_range_var.set("前50行")
        self.assertIsNone(self.ui.cell)
        with self.assertRaises(ValueError): self.ui.copy_cell()
        self.app._loaded(pd.DataFrame({"other":[1]}),"new")
        self.root.update()
        self.assertFalse(self.ui.widths)
        self.assertEqual(len(self.ui.row_positions),1)

    def test_four_themes_menu_and_scale_boundary(self):
        for theme in THEMES:
            self.app.set_theme(theme)
            self.assertEqual(str(self.ui.menu.cget("background")),self.app.colors["surface"])
        self.app.set_theme("ibm_light")
        self.app.ui_scale=1.5
        x,y=self.boundary()
        self.assertEqual(self.ui.boundary_at(x+3,y),"c0")

if __name__=="__main__": unittest.main()
