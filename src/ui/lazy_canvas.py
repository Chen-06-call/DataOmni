"""Defer expensive rasterization until a canvas is visible; reuse the same Figure."""
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import re
import tkinter as tk


def _binding_ids(widget, sequence):
    # Tk's public bind() returns the Tcl binding script, including callback ids.
    return set(re.findall(r'\[([^\s\[\]]+)\s+%#', widget.bind(sequence) or ''))


class LazyFigureCanvasTkAgg(FigureCanvasTkAgg):
    def __init__(self,*args,**kwargs):
        self.pending_draw=False;self.render_count=0
        master=kwargs.get('master')
        root=master.winfo_toplevel() if master is not None else None
        before={seq:_binding_ids(root,seq) for seq in ('<MouseWheel>','<Destroy>')} if root is not None else {}
        super().__init__(*args,**kwargs)
        self._root_bindings={seq:_binding_ids(root,seq)-ids for seq,ids in before.items()}
        self._binding_root=root
        self.get_tk_widget().bind('<Map>',self._mapped,add=True)
        self.get_tk_widget().bind('<Destroy>',self._destroyed,add=True)

    def draw_idle(self):
        if self._idle_draw_id:
            if not self.render_count:return
            self._tkcanvas.after_cancel(self._idle_draw_id)
        def draw():
            try:self.draw()
            finally:self._idle_draw_id=None
        # Existing charts can receive two Configure events while table controls
        # collapse. Coalesce them over one display frame before rasterizing.
        self._idle_draw_id=(self._tkcanvas.after(50,draw) if self.render_count
                            else self._tkcanvas.after_idle(draw))

    def draw(self):
        if not self.get_tk_widget().winfo_exists():return
        if not self.get_tk_widget().winfo_ismapped():
            self.pending_draw=True;return
        # Mapping an unchanged cached chart can reuse its Agg buffer. Notebook
        # layout may subsequently resize it; only that final size needs a draw.
        size=tuple(self.get_width_height())
        if self.render_count and not self.figure.stale and getattr(self,'_rendered_size',None)==size:
            self.pending_draw=False;self.blit();return
        self.pending_draw=False;self.render_count+=1
        super().draw()
        self._rendered_size=size

    def _mapped(self,event):
        if self.pending_draw:self.draw_idle()

    def _destroyed(self,event):
        if event.widget is not self.get_tk_widget():return
        if self._idle_draw_id is not None:
            try:self._tkcanvas.after_cancel(self._idle_draw_id)
            except tk.TclError:pass
            self._idle_draw_id=None
        root=self._binding_root
        if root is None:return
        bindings=self._root_bindings;self._root_bindings={};self._binding_root=None
        def release():
            for sequence,identifiers in bindings.items():
                for ident in identifiers:
                    try:root.unbind(sequence,ident)
                    except tk.TclError:pass
        # Root-level Destroy handlers for this event must run before removing
        # their Tcl commands. No callback keeps the evicted canvas alive.
        try:root.after_idle(release)
        except tk.TclError:pass
