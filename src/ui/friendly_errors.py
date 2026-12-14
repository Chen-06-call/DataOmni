"""Plain-language errors, with traceback retained only in the user-local log."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import traceback

def friendly_error(exc):
    text=str(exc)
    if isinstance(exc,PermissionError):return '文件被占用，或此目录不能写入。请关闭 Excel/Word 后重试，或另选保存位置。'
    if isinstance(exc,FileNotFoundError):return '找不到这个文件。它可能已被移动或删除，请重新选择文件。'
    if isinstance(exc,KeyError):return f'当前数据找不到字段 {text}。请检查表头，或重新选择分析字段。'
    if isinstance(exc,(ConnectionError,TimeoutError)) or any(t in text.lower() for t in ('connectionerror','timed out','connection refused','sslerror')):
        return '连接没有成功。请检查网络、代理或数据库地址，再点击重试。'
    if isinstance(exc,MemoryError):return '可用内存不足。请减少数据量或图表数量，关闭其他程序后重试。'
    if any('\u4e00'<=c<='\u9fff' for c in text):
        return text if any(word in text for word in ('请','重试','重新','先','选择','保留')) else text+' 请调整参数后重试，当前数据保留。'
    if 'could not convert' in text.lower() or 'dtype' in text.lower():return '字段类型与当前操作不匹配。请在清洗页检查数值/文本类型，再重新选择字段。'
    return '这一步没有完成，当前数据保留。请检查所选字段和参数后重试；技术细节已写入诊断日志。'

def log_exception(exc,directory):
    try:
        directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
        logger=logging.getLogger('DataOmni.diagnostics');logger.setLevel(logging.ERROR)
        handler=RotatingFileHandler(directory/'diagnostics.log',maxBytes=2_000_000,backupCount=2,encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'));logger.addHandler(handler)
        logger.error('Operation failed\n%s',''.join(traceback.format_exception(type(exc),exc,exc.__traceback__)))
        logger.removeHandler(handler);handler.close()
    except OSError:pass
