"""Cancelable jobs: staged DataSession writes, stale-result rejection, serialized workers."""
import copy
import gc
import queue
import threading
import time


class TaskCancelled(Exception):
    pass


class BackgroundJobs:
    @property
    def session(self):
        return getattr(self._job_local, 'session', self._session)

    @session.setter
    def session(self, value):
        self._session = value

    def _init_jobs(self):
        self._job_local = threading.local()
        self._worker_lock = threading.Lock()
        self._job_sequence = 0
        self._active_job = None
        self._job_timer = None
        self._retired_jobs = []

    def run_job(self, label, work, on_success, on_error=None):
        if self.busy or self.closed: return
        gc.collect()
        self._job_sequence += 1
        ticket = {'id':self._job_sequence,'cancel':threading.Event(),'started':time.monotonic(),
                  'phase':'等待后台计算','label':label,'on_error':on_error}
        self._active_job = ticket
        base = self._session
        snapshot = copy.copy(base)
        for key, value in vars(base).items():
            if isinstance(value, (list,dict)): setattr(snapshot,key,copy.copy(value))
        initial_current = snapshot.current
        initial_history = list(snapshot.history)
        self.busy = True
        self.status_var.set(label + '，请稍候…')
        self._sync_controls()
        # A gentle animation leaves Tk's event queue available for input/heartbeats.
        self.spinner.grid(); self.spinner.start(70)
        if hasattr(self,'show_task_loading'):self.show_task_loading(True,label)
        self.cancel_task_button.grid(); self.cancel_task_button.configure(state='normal')
        self._tick_job()

        def worker():
            payload = None
            try:
                with self._worker_lock:
                    if ticket['cancel'].is_set(): raise TaskCancelled()
                    ticket['phase'] = '后台计算中'
                    self._job_local.session = snapshot
                    self._job_local.ticket = ticket
                    payload = work()
                    ticket['phase'] = '准备呈现结果'
                    if ticket['cancel'].is_set(): raise TaskCancelled()
                    dirty = snapshot.current is not initial_current or snapshot.history != initial_history
                    self.results.put((ticket, True, payload, on_success, snapshot if dirty else None))
            except Exception as exc:
                self.results.put((ticket, False, (exc,payload), on_success, None))
            finally:
                if hasattr(self._job_local,'session'): del self._job_local.session
                if hasattr(self._job_local,'ticket'): del self._job_local.ticket
        thread = threading.Thread(target=worker,daemon=True,name=f'DataOmni-job-{ticket["id"]}')
        ticket['thread'] = thread
        # Present the loading state before computation starts. This drains only
        # geometry/repaint work, never user commands or timer callbacks.
        self.root.update_idletasks()
        thread.start()

    def job_cancelled(self):
        ticket = getattr(self._job_local, 'ticket', None)
        return ticket is not None and ticket['cancel'].is_set()

    def job_progress(self, done, total, name):
        ticket = getattr(self._job_local, 'ticket', None)
        if ticket is not None:
            ticket['phase'] = f'{done}/{total}（{done/total:.0%}）· {name}'

    def _tick_job(self):
        self._job_timer = None
        job = self._active_job
        if self.closed or job is None: return
        elapsed = int(time.monotonic()-job['started'])
        self.task_progress_var.set(f'{job["phase"]} · {elapsed} 秒')
        self._job_timer = self.root.after(250,self._tick_job)

    def _end_job_ui(self):
        self.busy = False
        if hasattr(self,'show_task_loading'):self.show_task_loading(False)
        self.spinner.stop(); self.spinner.grid_remove(); self.cancel_task_button.grid_remove()
        self.task_progress_var.set('')
        if self._job_timer is not None: self.root.after_cancel(self._job_timer); self._job_timer=None

    def cancel_task(self):
        job = self._active_job
        if job is None: return
        job['cancel'].set(); self._retired_jobs.append(job); self._active_job=None
        self._end_job_ui()
        # Error hooks only restore a dialog's controls; no error popup on cancel.
        if job['on_error'] is not None:
            try: job['on_error'](TaskCancelled('任务已取消，当前数据保留。'))
            except Exception: pass
        self._sync_controls()
        self.status_var.set('取消中 · 已停止提交结果；当前阶段不可中断，等待后台释放。当前数据保留。')
        if hasattr(self,'_task_status_changed'): self._task_status_changed()

    def _poll(self):
        if self.closed: return
        try: ticket, ok, payload, callback, staged = self.results.get_nowait()
        except queue.Empty: pass
        else:
            if ticket is self._active_job and not ticket['cancel'].is_set():
                self._active_job = None; self._end_job_ui()
                try:
                    if not ok: raise payload[0]
                    if staged is not None: self._session.__dict__.update(staged.__dict__)
                    previous_status = self.status_var.get()
                    completion = callback(payload)
                    if self.closed:return
                    if not self.busy:
                        if isinstance(completion,str) and completion: self.status_var.set(completion)
                        elif self.status_var.get() == previous_status:
                            self.status_var.set(self._preview_status(ticket['label']+'完成'))
                except Exception as exc:
                    if self.closed:return
                    if ticket['on_error'] is not None: ticket['on_error'](exc)
                    self.error(exc)
                self._sync_controls()
            # Retire payloads on the Tk thread; never clear a Figure attached to a
            # live canvas. Unpresented worker results have Agg-only figures.
            was_cancelled = ticket['cancel'].is_set()
            self._retired_jobs = [j for j in self._retired_jobs if j is not ticket]
            if was_cancelled and self._active_job is None and not self._retired_jobs:
                self.status_var.set('已取消 · 后台资源已释放，当前数据保留。')
                if hasattr(self,'_task_status_changed'): self._task_status_changed()
                if hasattr(self,'sync_shell_commands'): self.sync_shell_commands()
        self.poll_id = self.root.after(80,self._poll)
