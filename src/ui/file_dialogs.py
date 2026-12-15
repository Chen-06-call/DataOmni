"""OS-owned file dialogs with per-user directory memory and unchanged call options."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import tempfile

KINDS = {'askopenfilename': 'open', 'askopenfilenames': 'open',
         'asksaveasfilename': 'save', 'askdirectory': 'directory'}


def _existing_directory(value):
    try:
        if value is None or (isinstance(value,str) and not value.strip()):return None
        path = Path(value).expanduser()
        return str(path.resolve()) if path.is_dir() else None
    except (TypeError, ValueError, OSError):
        return None


class FileDialogHistory:
    """Store directory paths only. A missing path makes this an in-memory instance."""
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else None
        self.last = {}
        self.recent = []
        if self.path is not None:
            try:
                data = json.loads(self.path.read_text(encoding='utf-8'))
                if not isinstance(data, dict): return
                last = data.get('last_directories', {})
                recent = data.get('recent_directories', [])
                if isinstance(last, dict):
                    self.last = {k: v for k, v in last.items()
                                 if k in set(KINDS.values()) and isinstance(v, str)}
                if isinstance(recent, list):
                    self.recent = list(dict.fromkeys(v for v in recent if isinstance(v, str)))[:10]
            except (OSError, ValueError):
                pass

    def initial_directory(self, kind, explicit=None):
        for candidate in (explicit, self.last.get(KINDS[kind]), *self.recent, Path.home()):
            if candidate is not None and (directory := _existing_directory(candidate)):
                return directory
        return None

    def remember(self, kind, result):
        if not result: return
        selected = result[0] if isinstance(result, (tuple, list)) else result
        directory = _existing_directory(selected if kind == 'askdirectory' else Path(selected).parent)
        if directory is None: return
        self.last[KINDS[kind]] = directory
        self.recent = [directory] + [p for p in self.recent if os.path.normcase(p) != os.path.normcase(directory)]
        self.recent = self.recent[:10]
        if self.path is None: return
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent,
                                             prefix='file-dialogs-', suffix='.tmp', delete=False) as stream:
                temporary = Path(stream.name)
                json.dump({'last_directories': self.last, 'recent_directories': self.recent},
                          stream, ensure_ascii=False, indent=2)
                stream.write('\n')
            os.replace(temporary, self.path)
        except OSError:
            # A directory-history write failure must never turn a valid selection into an error.
            logging.getLogger(__name__).warning('Cannot persist file dialog directory history', exc_info=True)
        finally:
            if temporary is not None:
                try: temporary.unlink(missing_ok=True)
                except OSError: pass


def native_file_dialog(app, kind, original, **options):
    """Delegate directly to tkinter's original native Open/SaveAs/Directory implementation."""
    if kind not in KINDS:
        raise ValueError(f'Unknown file dialog kind: {kind}')
    history = getattr(app, '_file_dialog_history', None)
    if history is None:
        target = Path(app.user_directory) / 'file_dialogs.json' if getattr(app, 'persistent', False) else None
        history = app._file_dialog_history = FileDialogHistory(target)
    options = dict(options)
    options.setdefault('parent', app.root)
    directory = history.initial_directory(kind, options.get('initialdir'))
    if directory:
        options['initialdir'] = directory
    if kind == 'askdirectory':
        options.setdefault('mustexist', True)
    result = original(**options)
    if kind == 'askopenfilenames':
        if isinstance(result, str):
            result = tuple((options.get('parent') or app.root).tk.splitlist(result)) if result else ()
        else:
            result = tuple(result or ())
    else:
        result = str(result) if result else ''
    history.remember(kind, result)
    return result
