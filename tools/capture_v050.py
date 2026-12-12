"""实拍中文词云参数、生成结果与词频；文本为人工编写的教学样例。"""
from pathlib import Path
import sys
import json
import time
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import tkinter as tk
from PIL import ImageGrab
from src.ui.main_gui import DataOmniApp
from src.paths import EXAMPLES_DIR


def main():
    out = ROOT/"草稿/release-0.5.0/screenshots"; out.mkdir(parents=True, exist_ok=True)
    root = tk.Tk(); errors = []; images = []
    root.report_callback_exception = lambda *args: errors.append(str(args))
    with patch("src.ui.main_gui.load_theme", return_value="ibm_light"):
        app = DataOmniApp(root, ui_scale=1)
    def wait():
        deadline=time.monotonic()+30
        while app.busy:
            root.update();time.sleep(.01);assert time.monotonic()<deadline
        root.update()
    def capture(name):
        for _ in range(4):root.update();time.sleep(.1)
        image=ImageGrab.grab(window=root.winfo_id());assert image.size==(1440,900),image.size
        image.save(out/name);images.append(str(out/name))
    try:
        root.geometry("1440x900+15+15")
        app.load_path(EXAMPLES_DIR/"text_reviews.csv");wait()
        app.left_notebook.select(app.viz_tab)
        app.kind_var.set("词云图 (Word Cloud)")
        app.text_var.set("评价文本");app.max_words_var.set("80");app.word_background_var.set("#ffffff")
        app.chart_palette_var.set("Blues")
        app.chart_title_var.set("DataOmni 教学文本：中文词云")
        root.update();capture("01_wordcloud_parameters_1440x900.png")
        app.draw_button.invoke();assert app.busy;wait()
        assert app.text_analysis is not None
        capture("02_chinese_wordcloud_1440x900.png")
        app.preview_tabs.select(app.text_tab);root.update()
        capture("03_word_frequencies_1440x900.png")
        app.preview_tabs.select(app.chart_tab)
        app.set_theme("ibm_dark");app.word_background_var.set("#161616");app.chart_palette_var.set("Set2")
        app.draw_chart();wait();capture("04_wordcloud_dark_1440x900.png")
        for geometry in ("1040x700","1120x760","1440x900","1920x1080"):
            root.geometry(geometry);root.update()
            for widget in (app.kind_combo, app.text_combo, app.max_words_spin, app.draw_button, app.tabs):
                assert widget.winfo_ismapped(),(geometry,str(widget))
                assert widget.winfo_rootx()+widget.winfo_width()<=root.winfo_rootx()+root.winfo_width(),(geometry,str(widget))
            assert app.chart_tab.winfo_width()>200
        assert not errors,errors
        evidence={"images":images,"sample":"assets/examples/text_reviews.csv; authored teaching text, not user survey",
                  "valid_rows":app.text_analysis.valid_rows,"unique_words":len(app.text_analysis.frequencies),
                  "top_words":app.text_analysis.table().head(12).to_dict("records"),"callback_errors":errors,
                  "widths_checked":[1040,1120,1440,1920]}
        (out.parent/"screenshots.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf-8")
    finally:app.close()


if __name__=="__main__":main()
