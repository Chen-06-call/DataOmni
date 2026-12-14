"""Named cleaning and chart-style templates. JSON contains only whitelisted data."""
from copy import deepcopy
from pathlib import Path
import json,os,tempfile
from src.core import data_cleaner as cleaner


class TemplateStore:
    def __init__(self,directory):self.path=Path(directory)/'templates.json'
    def read(self):
        if not self.path.exists():return {'schema':1,'cleaning':{},'styles':{}}
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if data.get('schema')!=1 or not all(isinstance(data.get(k),dict) for k in ('cleaning','styles')):raise ValueError()
            return data
        except (ValueError,AttributeError) as exc:raise ValueError('模板文件无法读取。请在用户配置目录备份 templates.json 后重试。') from exc
    def names(self,kind):return list(self.read()[kind])
    def get(self,kind,name):
        try:return deepcopy(self.read()[kind][name])
        except KeyError as exc:raise ValueError('模板不存在，请重新选择。') from exc
    def save(self,kind,name,value,overwrite=False):
        if kind not in ('cleaning','styles'):raise ValueError('模板类型无效。')
        if not isinstance(name,str) or not name.strip() or len(name)>80:raise ValueError('请填写 1–80 个字符的模板名称。')
        name=name.strip();data=self.read()
        if name in data[kind] and not overwrite:raise ValueError('同名模板已存在，请确认覆盖或换一个名称。')
        if kind=='cleaning':validate_steps(value)
        else:value=validate_style(value)
        data[kind][name]=deepcopy(value);atomic_json(self.path,data);return name
    def delete(self,kind,name):
        data=self.read();data[kind].pop(name,None);atomic_json(self.path,data)


def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:json.dump(data,stream,ensure_ascii=False,indent=2,allow_nan=False)
        os.replace(name,path)
    finally:
        if Path(name).exists():Path(name).unlink()


SUPPORTED={'重复值去重','缺失值处理','异常值处理','多值字段拆分','特征工程/连续值分箱','特征工程/特征交叉','数据脱敏','数据标准化/编码','智能缺失清洗','自定义表头','恢复原文表头'}

def recipe(operation_type,fields,parameters):
    return dict(operation=operation_type,fields=list(fields),parameters=deepcopy(parameters or {}))

def validate_steps(steps):
    if not isinstance(steps,list) or not 1<=len(steps)<=100:raise ValueError('清洗模板需要 1–100 个步骤，请先执行清洗。')
    for step in steps:
        if not isinstance(step,dict) or step.get('operation') not in SUPPORTED:
            raise ValueError('当前步骤包含无法重放的操作。请恢复导入数据后，仅执行支持的清洗步骤再保存。')
        if not isinstance(step.get('fields'),list) or not isinstance(step.get('parameters'),dict):raise ValueError('模板步骤参数格式无效。')


def execute_step(frame,step):
    kind,fields,p=step['operation'],step['fields'],step['parameters']
    missing=[c for c in fields if c not in frame]
    if missing:raise ValueError('模板需要字段：'+ '、'.join(map(str,fields))+'；当前缺少：'+'、'.join(map(str,missing))+'。请检查表头或先自定义改名。')
    if kind=='重复值去重':return cleaner.remove_duplicates(frame,fields or None)
    if kind=='缺失值处理':return cleaner.handle_missing(frame,p['策略'],fields,p.get('自定义值'))
    if kind=='异常值处理':return cleaner.handle_outliers(frame,fields,p['方法'],p['操作'])
    if kind=='多值字段拆分':return cleaner.explode_multivalue_column(frame,fields[0],p.get('分隔符',','),p.get('去除括号/引号',True))
    if kind=='特征工程/连续值分箱':return cleaner.bin_numeric_column(frame,fields[0],p['分箱数量'],p.get('区间标签',True),p.get('新列') or None)
    if kind=='特征工程/特征交叉':return cleaner.cross_categorical_columns(frame,*fields,output_column=p.get('新列') or None)
    if kind=='数据脱敏':return cleaner.mask_columns(frame,fields,p.get('保留前',0),p.get('保留后',0))
    if kind=='智能缺失清洗':return cleaner.apply_missing_recommendations(frame)
    if kind in ('自定义表头','恢复原文表头'):
        result=frame.rename(columns=p['映射'])
        if not result.columns.is_unique:raise ValueError('模板改名后字段重复，请修改模板或数据表头。')
        return result
    if kind=='数据标准化/编码':
        mode=p['方式']
        if mode=='标签编码':return cleaner.label_encode(frame,fields)[0]
        return (cleaner.normalize_data if mode.startswith('归一化') else cleaner.one_hot_encode)(frame,fields)
    raise ValueError('不支持的清洗步骤。')


def replay_pipeline(session,steps,name,cancelled=lambda:False,progress=lambda *a:None):
    """All steps validate/compute locally; a single undoable commit on success."""
    validate_steps(steps)
    if session.current is None:raise ValueError('请先导入新数据，再选择模板重放。')
    result=session.current.copy(deep=True);origins=dict(session.column_origins)
    for index,step in enumerate(steps):
        if cancelled():raise ValueError('已取消重放，当前数据未改变。')
        progress(index,len(steps),step['operation'])
        try:result=execute_step(result,step)
        except Exception as exc:raise ValueError(f"第 {index+1} 步「{step['operation']}」未完成：{exc} 当前数据未改变。") from exc
        if step['operation'] in ('自定义表头','恢复原文表头'):
            origins={step['parameters']['映射'].get(c,c):o for c,o in origins.items()}
    if cancelled():raise ValueError('已取消重放，当前数据未改变。')
    session.commit(result,f'重放清洗模板「{name}」：{len(steps)} 步',operation_type='清洗模板重放',parameters={'模板':name,'步骤':steps})
    session.column_origins={c:origins.get(c,c) for c in result}
    session.pipeline_steps=session.pipeline_steps[:-1]+deepcopy(steps)
    for i,step in enumerate(steps):session.history.append(f"模板 {name} · {i+1}/{len(steps)}：{step['operation']} · {step['fields']}")
    progress(len(steps),len(steps),'完成')
    return result


STYLE_DEFAULTS=dict(title='',xlabel='',ylabel='',palette='Blues',color='',colors=[],width=8.,height=4.8,dpi=300)
def validate_style(style):
    from matplotlib.colors import is_color_like
    if not isinstance(style,dict):raise ValueError('样式模板格式无效。')
    value={k:deepcopy(style.get(k,v)) for k,v in STYLE_DEFAULTS.items()}
    if not all(isinstance(value[k],str) for k in ('title','xlabel','ylabel','palette','color')):raise ValueError('样式名称/文本格式不正确。')
    if not isinstance(value['colors'],list) or any(not is_color_like(c) for c in value['colors']) or (value['color'] and not is_color_like(value['color'])):raise ValueError('模板颜色无效，请重新选择颜色。')
    try:
        value['width']=float(value['width']);value['height']=float(value['height']);value['dpi']=int(value['dpi'])
    except (TypeError,ValueError) as exc:raise ValueError('尺寸与 DPI 需要填写数字。') from exc
    if not (3<=value['width']<=24 and 3<=value['height']<=24 and 72<=value['dpi']<=1200):raise ValueError('尺寸需为 3–24 英寸，模板 DPI 为 72–1200。')
    from src.core.chart_generator import _colors
    _colors(value['palette'],2,value['colors'] or None)
    return value


def apply_figure_style(figure,style):
    value=validate_style(style)
    from src.core.chart_generator import _font
    figure.set_size_inches(value['width'],value['height']);figure.dataomni_export_dpi=value['dpi']
    if value['title']:figure.suptitle(value['title'],fontfamily=_font())
    for axis in figure.axes:
        if getattr(axis,'_colorbar',None) is not None:continue
        if value['xlabel']:axis.set_xlabel(value['xlabel'])
        if value['ylabel']:axis.set_ylabel(value['ylabel'])
    figure.dataomni_style=deepcopy(value)
