"""Batch chart snapshots and general grid composition, independent of Tk."""
from dataclasses import dataclass, field
from io import BytesIO
import math
import numpy as np
from matplotlib.figure import Figure
from matplotlib import rc_context
from PIL import Image

MAX_BATCH_VIEWS = 8
LAYOUTS = ('自动', '1x2', '2x2', '1xN')


class ViewGenerationCancelled(Exception):
    pass


@dataclass
class ViewResult:
    name: str
    figure: Figure
    config: dict = field(default_factory=dict)
    report: bool = False


def render_view(frame, config, *, cancelled=lambda:False, progress=lambda *a:None):
    from src.core.chart_generator import generate_chart, perform_pca_and_plot
    kind = config['kind']; params = dict(config.get('params', {}))
    style=params.pop('style',None)
    if kind == 'pca':
        figure, _ = perform_pca_and_plot(frame, params['feature_cols'], params.get('n_components', 2), params.get('color_col'))
    else:
        if kind in {"multi_box","multi_hist","multi_y","kmeans_eval"}:
            params.update(cancelled=cancelled,progress=progress)
        figure = generate_chart(frame, kind, **params)
    if style:
        from src.core.workflow_templates import apply_figure_style
        apply_figure_style(figure,style)
    figure.dataomni_report_name = config['name']
    return ViewResult(config['name'], figure, config)


def grid_shape(count, layout):
    if not 1 <= count <= MAX_BATCH_VIEWS: raise ValueError(f'每批请配置 1–{MAX_BATCH_VIEWS} 个视图。')
    if layout not in LAYOUTS: raise ValueError('请选择有效的拼图布局。')
    if layout == '1x2':
        if count > 2: raise ValueError('1x2 布局最多容纳 2 个视图，请选自动、2x2 或 1xN。')
        return 1, 2
    if layout == '2x2':
        if count > 4: raise ValueError('2x2 布局最多容纳 4 个视图，请选自动或 1xN。')
        return 2, 2
    if layout == '1xN': return 1, count
    columns = math.ceil(math.sqrt(count))
    return math.ceil(count/columns), columns


def compose_views(views, layout='自动', *, title='多视图综合拼图'):
    """Render complex original figures into independent high-resolution grid tiles.

    Composition does not move or clear source axes. SVG composition embeds PNGs;
    the independently cached source figures retain their original vector export.
    """
    from src.core.chart_generator import _font
    rows, cols = grid_shape(len(views), layout)
    with rc_context({'font.family':_font(), 'axes.unicode_minus':False}):
        figure = Figure(figsize=(min(18, 6*cols), min(18, 4.3*rows)), layout='constrained')
        for i, view in enumerate(views):
            # At most 1800 px on either side, independent of previous display DPI.
            source = view.figure
            dpi = min(240, 1800/max(source.get_size_inches()))
            with BytesIO() as buffer:
                source.savefig(buffer, format='png', dpi=dpi, facecolor=source.get_facecolor())
                buffer.seek(0)
                with Image.open(buffer) as image: pixels=np.asarray(image.convert('RGB')).copy()
            axis=figure.add_subplot(rows, cols, i+1)
            axis.imshow(pixels, aspect='auto');axis.set_axis_off();axis.set_title(view.name, fontsize=10, pad=8)
        figure.suptitle(title, fontsize=15)
    figure.dataomni_multi_grid={'rows':rows,'columns':cols,'views':[v.name for v in views], 'raster_tiles':True}
    figure.dataomni_report_name=title
    return ViewResult(title, figure, {'kind':'grid','layout':layout})


def generate_views(frame, configs, *, compose=False, layout='自动', cancelled=lambda:False, progress=lambda *a:None, prepare_figure=lambda figure:None):
    if not 1 <= len(configs) <= MAX_BATCH_VIEWS: raise ValueError(f'每批请勾选 1–{MAX_BATCH_VIEWS} 个图表配置。')
    if compose: grid_shape(len(configs), layout)
    results=[]
    try:
        total=len(configs)+int(compose)
        for i, config in enumerate(configs):
            if cancelled(): raise ViewGenerationCancelled('批量视图生成已取消。')
            progress(i,total,config['name'])
            results.append(render_view(frame,config,cancelled=cancelled))
            prepare_figure(results[-1].figure)
        if cancelled(): raise ViewGenerationCancelled('批量视图生成已取消。')
        if compose:
            progress(len(configs),total,'综合拼图')
            results.append(compose_views(results,layout))
        if cancelled(): raise ViewGenerationCancelled('批量视图生成已取消。')
        progress(total,total,'完成')
        return results
    except BaseException:
        for view in results: view.figure.clear()
        raise
