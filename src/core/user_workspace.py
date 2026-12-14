"""User-local recent files and authenticated session checkpoint (no external import)."""
from pathlib import Path
from copy import copy,deepcopy
from datetime import datetime
import gzip,hashlib,hmac,os,pickle,secrets,tempfile,threading
from src.core.workflow_templates import atomic_json
import json

_lock=threading.RLock()
class UserWorkspace:
    def __init__(self,directory):self.directory=Path(directory);self.enabled=True
    @property
    def recovery_path(self):return self.directory/'session.recovery'
    def recent(self):
        try:
            data=json.loads((self.directory/'recent.json').read_text(encoding='utf-8'))
            return [r for r in data if isinstance(r,dict) and isinstance(r.get('path'),str) and isinstance(r.get('time'),str)][:15]
        except (OSError,ValueError,TypeError):return []
    def add_recent(self,path,sheet=0):
        path=Path(path).resolve()
        if not path.is_file():return
        records=[r for r in self.recent() if r['path']!=str(path)]
        records.insert(0,dict(path=str(path),time=datetime.now().astimezone().isoformat(timespec='seconds'),sheet=sheet))
        atomic_json(self.directory/'recent.json',records[:15])
    def clear_recent(self):atomic_json(self.directory/'recent.json',[])
    def snapshot(self,session,config):
        result=copy(session)
        for name,value in vars(session).items():
            if isinstance(value,(list,dict)):setattr(result,name,deepcopy(value))
        # DataFrames are immutable snapshots in DataSession: writes always copy.
        return dict(schema=1,session=result,config=deepcopy(config),time=datetime.now().astimezone().isoformat())
    def _key(self,create=False):
        path=self.directory/'recovery.key'
        if create and not path.exists():
            self.directory.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f:f.write(secrets.token_bytes(32))
        return path.read_bytes()
    def save(self,snapshot):
        with _lock:
            if not self.enabled:return None
            key=self._key(True);payload=gzip.compress(pickle.dumps(snapshot,protocol=5),compresslevel=3)
            data=b'DOMNI1\n'+hmac.digest(key,payload,'sha256')+payload
            fd,name=tempfile.mkstemp(dir=self.directory,prefix='recovery-',suffix='.tmp')
            try:
                with os.fdopen(fd,'wb') as f:f.write(data)
                if self.enabled:os.replace(name,self.recovery_path)
            finally:
                if Path(name).exists():Path(name).unlink()
        return self.recovery_path
    def load(self):
        with _lock:
            try:
                data=self.recovery_path.read_bytes();signature,payload=data[7:39],data[39:]
                if data[:7]!=b'DOMNI1\n' or not hmac.compare_digest(signature,hmac.digest(self._key(),payload,'sha256')):raise ValueError()
                snapshot=pickle.loads(gzip.decompress(payload))
                from src.core.data_session import DataSession
                if snapshot.get('schema')!=1 or not isinstance(snapshot.get('session'),DataSession):raise ValueError()
                return snapshot
            except Exception as exc:raise ValueError('恢复文件损坏或校验未通过。请丢弃此临时会话，重新导入数据。') from exc
    def discard(self):
        with _lock:self.recovery_path.unlink(missing_ok=True)
