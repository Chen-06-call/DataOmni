"""Inspect build TOCs, proving inference assets retained and unused bulk removed."""
from pathlib import Path
import ast,json,sys,os
ROOT=Path(__file__).resolve().parents[1]
def inspect(work):
    analysis=ast.literal_eval((work/'work/DataOmni/Analysis-00.toc').read_text(encoding='utf-8'))
    pure=analysis[14];data=analysis[18]
    names=[name.replace('\\','/') for name,*_ in data]
    return dict(python_modules=len(pure),data_files=len(data),data_bytes=sum(Path(p[1]).stat().st_size for p in data if Path(p[1]).is_file()),
                required={key:any(key in name for name in names) for key in ['plotly.min.js','dict.txt','seg.marshal.3','sentiment.marshal.3','NotoSansSC-Regular.ttf','DataOmni.ico','iris.csv']},
                unused={key:any(key in name for name in names) for key in ['labextension','widgetbundle.js','lac_small','seg/data.txt','tag/199801.txt','sentiment/pos.txt','sentiment/neg.txt']},
                python2_model_files=[n for n in names if n.startswith('snownlp/') and n.endswith('.marshal')],
                packaged_project_tests=[name for name,*_ in pure if name.startswith('tests.')])
if __name__=='__main__':
    out=ROOT/'草稿/release-1.11.0'
    latest=max((ROOT/'草稿/build').glob('*/build-result.json'),key=lambda p:p.stat().st_mtime).parent
    result=dict(before=inspect(ROOT/'草稿/build/20261214-220201-508607'),after=inspect(latest),build=str(latest))
    assert all(result['after']['required'].values()) and not any(result['after']['unused'].values()) and not result['after']['python2_model_files']
    (out/'bundle-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
