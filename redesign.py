import tkinter as tk
from tkinter import ttk

def apply(app):
 dark=app.cfg['theme']=='Dark'; bg='#10131c' if dark else '#edf0f5'; panel='#1b2230' if dark else '#ffffff'; field='#111722' if dark else '#f5f7fb'; fg='#e9edf7' if dark else '#182238'; muted='#9ba9c0' if dark else '#52637a'; edge='#344057' if dark else '#cbd5e1'; a=app.cfg['accent']; font=('Segoe UI',app.cfg['font']); s=app.style
 # Choose readable text on user-selected accent.
 rgb=[int(a[i:i+2],16) for i in (1,3,5)]; ink='#10131c' if sum(x*y for x,y in zip(rgb,(.299,.587,.114)))>160 else '#ffffff'
 app.root.configure(bg=bg); s.configure('.',background=bg,foreground=fg,font=font,bordercolor=edge,lightcolor=edge,darkcolor=edge,troughcolor=field)
 s.configure('Header.TFrame',background=panel); s.configure('Brand.TLabel',background=panel,foreground=fg,font=('Segoe UI',17,'bold')); s.configure('Subtitle.TLabel',background=panel,foreground=muted,font=('Segoe UI',10)); s.configure('Status.TLabel',background=panel,foreground=fg,padding=10)
 s.configure('TNotebook',background=bg,borderwidth=0,tabmargins=(0,8,0,8)); s.configure('TNotebook.Tab',background=panel,foreground=muted,padding=(10,5),borderwidth=0); s.map('TNotebook.Tab',background=[('selected',a),('active',edge)],foreground=[('selected',ink),('active',fg)])
 s.configure('TLabelframe',background=panel,borderwidth=1,relief='solid',padding=5); s.configure('TLabelframe.Label',background=panel,foreground=fg,font=('Segoe UI',11,'bold')); s.configure('Panel.TFrame',background=panel); s.configure('Panel.TLabel',background=panel,foreground=fg)
 s.configure('TButton',background=panel,foreground=fg,padding=(7,4),borderwidth=1,relief='flat'); s.map('TButton',background=[('active',edge),('pressed',a)],foreground=[('pressed',ink)]); s.configure('Accent.TButton',background=a,foreground=ink,padding=(8,4),borderwidth=0); s.map('Accent.TButton',background=[('active',edge)],foreground=[('active',fg)])
 for style in ('TEntry','TCombobox'): s.configure(style,fieldbackground=field,foreground=fg,insertcolor=fg,padding=5); s.map(style,fieldbackground=[('readonly',field)],foreground=[('readonly',fg)],selectbackground=[('readonly',field)],selectforeground=[('readonly',fg)])
 s.configure('Treeview',background=panel,fieldbackground=panel,foreground=fg,rowheight=max(32,app.cfg['font']*2+12),borderwidth=0); s.configure('Treeview.Heading',background=edge,foreground=fg,padding=8,relief='flat'); s.map('Treeview',background=[('selected',a)],foreground=[('selected',ink)]); s.configure('TPanedwindow',background=bg); s.configure('Sash',sashthickness=7); s.configure('Horizontal.TProgressbar',background=a,troughcolor=field,borderwidth=0)
 def walk(w):
  for child in w.winfo_children():
   if isinstance(child,(tk.Text,tk.Listbox)): child.configure(bg=field,fg=fg,selectbackground=a,selectforeground=ink,highlightthickness=1,highlightbackground=edge,highlightcolor=a,relief='flat',borderwidth=0,font=font); 
   if isinstance(child,tk.Text): child.configure(insertbackground=fg,padx=10,pady=8)
   walk(child)
 walk(app.root)
 app.root.option_add('*TCombobox*Listbox.background',field); app.root.option_add('*TCombobox*Listbox.foreground',fg)
