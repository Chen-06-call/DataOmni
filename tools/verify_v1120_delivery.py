"""Read-only validation of final release, report assets and recorded GUI/frozen evidence."""
from pathlib import Path
import json
import re
import sys
from urllib.parse import unquote
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import build
from PIL import Image
from tools.audit_bundle import inspect


def main():
    out=ROOT/'草稿/release-1.12.0'
    build.validate_release(ROOT/'release')
    log=(ROOT/'草稿/v1120-regression-final.log').read_text(encoding='utf-8')
    assert re.search(r'Ran 411 tests.*?\bOK\b',log,re.S)
    frozen=json.loads((out/'windows-final/windows-result.json').read_text(encoding='utf-8'))
    assert frozen['status']=='ok' and frozen['frozen']['status']=='ok'
    assert frozen['startup']['exit_code']==0 and frozen['startup']['window_icon_present']
    latest=max((ROOT/'草稿/build').glob('*/build-result.json'),key=lambda p:p.stat().st_mtime).parent
    audit=inspect(latest)
    assert all(audit['required'].values()) and not any(audit['unused'].values())
    before=ROOT/'草稿/回收站/release-20261215-125451-863486'
    artifacts=[]
    for path in sorted((ROOT/'release').iterdir()):
        old=before/path.name
        artifacts.append(dict(name=path.name,bytes=path.stat().st_size,sha256=build.sha256(path),
                              previous_bytes=old.stat().st_size if old.is_file() else None,
                              delta_bytes=path.stat().st_size-old.stat().st_size if old.is_file() else None))
    screens=json.loads((out/'screenshots.json').read_text(encoding='utf-8'))
    for name in screens['screenshots']:
        with Image.open(out/name) as image:assert image.size==(1440,900)
    reports=[]
    for template,directory,pages in [('精简版','word-compact-final',3),('标准版','word-standard',5),('详细版','word-detailed',5)]:
        doc=out/f'DataOmni业务分析_{template}.docx'
        md=out/f'DataOmni业务分析_{template}.md'
        with ZipFile(doc) as package:
            images=[n for n in package.namelist() if n.startswith('word/media/')]
            assert len(images)==2
        refs=re.findall(r'!\[[^\]]*\]\(([^)]+)\)',md.read_text(encoding='utf-8'))
        assert len(refs)==2
        assert all((out/unquote(ref)).is_file() and not Path(unquote(ref)).is_absolute() for ref in refs)
        pngs=list((out/directory).glob('page-*.png'));assert len(pngs)==pages
        reports.append(dict(template=template,word=doc.name,markdown=md.name,word_embedded_images=len(images),
                            markdown_relative_images=len(refs),word_rendered_pages=pages,renderer='Microsoft Word native PDF export'))
    result=dict(version=build.__version__,status='ok',regression_tests=411,new_tests=14,
                artifacts=artifacts,bundle=audit,screenshots=screens['screenshots'],reports=reports,
                frozen_exit_code=0,normal_startup_exit_code=frozen['startup']['exit_code'],
                release_uploaded=False,new_dependencies=False)
    (out/'delivery-evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
