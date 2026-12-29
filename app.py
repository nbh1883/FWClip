import os
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinterdnd2 import DND_FILES, TkinterDnD
from engine import process

root = TkinterDnD.Tk()
root.title('FWClip  /  Final Weapon')
if '--self-test' in sys.argv:
    root.withdraw()
    from test_engine import smoke
    try:
        smoke()
    except Exception:
        sys.exit(1)
    sys.exit(0)

bg, panel, red = '#12151b', '#242932', '#ed4056'
root.configure(bg=bg, padx=28, pady=24)
root.option_add('*Font', '{Segoe UI} 11')
root.option_add('*Background', bg)
root.option_add('*Foreground', '#fafafa')
root.minsize(570, 510)
paths = []
presets = {'Anime Review':(1,4), 'Game Review':(15,30), 'YouTube Shorts':(1,3),
           'General B-Roll':(3,10), 'Scene Detection Only':(0,0), 'Custom':(1,4)}
continuous = tk.BooleanVar()
low, high = tk.StringVar(value='1'), tk.StringVar(value='4')
audio, dedup = tk.BooleanVar(), tk.BooleanVar()
status = tk.StringVar(value='Ready  /  All processing stays on this computer')


def add(files):
    for file in files:
        p = Path(file)
        if p.is_file() and p not in paths:
            paths.append(p)
            queue.insert('end', p.name)


def pick():
    add(filedialog.askopenfilenames(filetypes=[('Video','*.mp4 *.mkv *.mov *.webm *.avi *.m4v'),('All','*')]))


def set_limits(event):
    a, b = presets[menu.get()]
    continuous.set(menu.get() == 'Game Review')
    low.set(a)
    high.set(b)


def finish(msg, failed):
    generate.config(state='normal')
    bar.stop()
    status.set(msg if not failed else 'Export stopped')
    if failed:
        messagebox.showerror('Export stopped', msg)


def start():
    if not paths:
        return pick()
    try:
        a, b = float(low.get()), float(high.get())
        if not (0 <= a <= b <= 3600 and (b >= .1 or b == 0)):
            raise ValueError
    except ValueError:
        return messagebox.showerror('Check duration','Use 0 to 3600 seconds. Maximum must be at least 0.1 or use 0 and 0 for whole shots.')
    dest = filedialog.askdirectory(title='Choose where to create a new clips folder')
    if not dest:
        return
    try:
        out = Path(tempfile.mkdtemp(prefix='FWClip-',dir=dest))
    except OSError as error:
        return messagebox.showerror('Cannot create folder',str(error))
    options = paths.copy(), out, a, b, audio.get(), dedup.get()
    timed = continuous.get()
    generate.config(state='disabled')
    reveal.config(state='normal', command=lambda: os.startfile(out))
    bar.start()

    def work():
        try:
            count = process(*options, lambda msg: root.after(0,status.set,msg), continuous=timed)
            root.after(0,finish,f'Finished  /  {count} clips exported',False)
        except Exception as error:
            root.after(0,finish,str(error),True)
    threading.Thread(target=work,daemon=True).start()


def button(parent, title, action):
    return tk.Button(parent,text=title,command=action,bg=panel,relief='flat',padx=14,pady=6)


tk.Label(root,text='FINAL WEAPON    /    FWClip',fg=red,font=('Segoe UI',17,'bold')).pack(anchor='w')
row = tk.Frame(root)
row.pack(fill='x',pady=12)
button(row,'Add trailers',pick).pack(side='left')
button(row,'Clear',lambda: (paths.clear(), queue.delete(0,'end'))).pack(side='right')
tk.Label(row,text='or drop files below',fg='#abb6ca').pack(side='left',padx=10)
queue = tk.Listbox(root,height=5,bg=panel,relief='flat',highlightthickness=0)
queue.pack(fill='both',expand=True)
queue.drop_target_register(DND_FILES)
queue.dnd_bind('<<Drop>>',lambda event: add(root.tk.splitlist(event.data)))
row = tk.Frame(root)
row.pack(fill='x',pady=16)
menu = ttk.Combobox(row,values=list(presets),state='readonly',width=22,foreground='black')
menu.current(0)
menu.pack(side='left')
menu.bind('<<ComboboxSelected>>',set_limits)
for label, var in [('Min (s)',low),('Max (s)',high)]:
    tk.Label(row,text=label).pack(side='left',padx=9)
    tk.Entry(row,textvariable=var,width=6,bg=panel,insertbackground='white').pack(side='left')
for label, var in [('Continuous footage (ignore scene changes)',continuous), ('Keep original audio',audio),('Skip near-duplicates',dedup)]:
    tk.Checkbutton(root,text=label,variable=var,selectcolor=panel,activebackground=bg,
                   activeforeground='white').pack(anchor='w')
bar = ttk.Progressbar(root,mode='indeterminate')
bar.pack(fill='x',pady=(16,6))
tk.Label(root,textvariable=status,wraplength=510).pack(anchor='w')
row = tk.Frame(root)
row.pack(fill='x',pady=14)
generate = button(row,'Generate clips',start)
generate.config(bg=red)
generate.pack(side='left')
reveal = button(row,'Open output folder',None)
reveal.config(state='disabled')
reveal.pack(side='right')
root.mainloop()
