import csv, queue, threading, time, datetime, sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
from .dsp import Detector, FREQS, ROWS, COLS, generate, save_wav, decode_wav
from . import __version__

BG='#131b22'; PANEL='#1c2831'; FG='#e5eef4'; GREEN='#72e3ac'; MUTED='#a2b2bc'

class App:
    def __init__(self, root):
        self.root=root; root.title(f'ToneScope • DTMF laboratory {__version__}'); root.geometry('960x720'); root.minsize(760,620); root.configure(bg=BG)
        self.stream=None; self.q=queue.Queue(maxsize=64); self.messages=queue.Queue(); self.running=False; self.stop_event=None; self.rows=[]; self.last_event=None; self.device_ids=[]; self.sd=None; self.dropped=0; self.playing=False
        self.seq=tk.StringVar(value='—'); self.status=tk.StringVar(value='Ready • Open a test WAV or select an input.'); self.input=tk.StringVar(); self.threshold=tk.IntVar(value=-42); self.code=tk.StringVar(value='123A456B789C*0#D'); self.tone_ms=tk.StringVar(value='100'); self.gap_ms=tk.StringVar(value='70'); self.source=''; self.level=tk.StringVar(value='−120 dBFS'); self.peak=-120.; self.powers=np.full(8,-120.)
        s=ttk.Style(root); s.theme_use('clam'); s.configure('.',background=BG,foreground=FG,fieldbackground=PANEL,selectbackground='#335746',selectforeground=FG,font=('TkDefaultFont',11)); s.configure('TButton',background=PANEL,padding=7); s.map('TButton',background=[('active','#345248')]); s.configure('TNotebook',background=BG,borderwidth=0); s.configure('TNotebook.Tab',padding=(16,9)); s.map('TNotebook.Tab',background=[('selected',PANEL)]); s.configure('Treeview',background=PANEL,fieldbackground=PANEL,rowheight=26); s.configure('Treeview.Heading',background='#263540',foreground=FG); s.configure('TCombobox',fieldbackground=PANEL,foreground=FG); s.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)]); s.configure('TEntry',insertcolor=FG)
        top=ttk.Frame(root,padding=(18,12)); top.pack(fill='x'); ttk.Label(top,text='T O N E S C O P E',font=('TkDefaultFont',22,'bold'),foreground=GREEN).pack(side='left'); ttk.Label(top,text='DTMF LAB  /  '+__version__,foreground=MUTED).pack(side='right')
        tabs=ttk.Notebook(root); tabs.pack(fill='both',expand=True,padx=16,pady=(0,8)); live=ttk.Frame(tabs,padding=12); gen=ttk.Frame(tabs,padding=18); tabs.add(live,text='Live decoder / WAV'); tabs.add(gen,text='Tone generator')
        bar=ttk.Frame(live); bar.pack(fill='x'); ttk.Label(bar,text='Audio input').pack(side='left'); self.devices=ttk.Combobox(bar,textvariable=self.input,state='readonly',width=40); self.devices.pack(side='left',fill='x',expand=True,padx=8); ttk.Button(bar,text='Refresh',command=self.refresh).pack(side='left'); self.start_btn=ttk.Button(bar,text='Start',command=self.start); self.start_btn.pack(side='left',padx=(8,0)); self.stop_btn=ttk.Button(bar,text='Stop',command=self.stop,state='disabled'); self.stop_btn.pack(side='left',padx=(4,0))
        options=ttk.Frame(live); options.pack(fill='x',pady=8); ttk.Label(options,text='Threshold (dBFS)').pack(side='left'); ttk.Spinbox(options,from_=-75,to=-12,textvariable=self.threshold,width=6).pack(side='left',padx=6); ttk.Label(options,text='Input level:').pack(side='left',padx=(14,4)); ttk.Label(options,textvariable=self.level,foreground=GREEN).pack(side='left'); ttk.Button(options,text='Open WAV…',command=self.open_wav).pack(side='right')
        display=tk.Frame(live,bg=PANEL,padx=15,pady=8); display.pack(fill='x'); tk.Label(display,text='DECODED SEQUENCE',bg=PANEL,fg=MUTED,anchor='w').pack(fill='x'); tk.Label(display,textvariable=self.seq,bg=PANEL,fg=GREEN,font=('Courier',28,'bold'),anchor='w').pack(fill='x'); self.canvas=tk.Canvas(display,height=125,bg=PANEL,highlightthickness=0); self.canvas.pack(fill='x'); self.canvas.bind('<Configure>',lambda e:self.draw())
        tools=ttk.Frame(live); tools.pack(fill='x',pady=7); ttk.Label(tools,text='EVENT LOG  •  approximate timing',foreground=MUTED).pack(side='left'); ttk.Button(tools,text='Export CSV…',command=self.export).pack(side='right'); ttk.Button(tools,text='Clear',command=self.clear).pack(side='right',padx=5)
        frame=ttk.Frame(live); frame.pack(fill='both',expand=True); cols=('time','key','duration','source'); self.tree=ttk.Treeview(frame,columns=cols,show='headings'); scroll=ttk.Scrollbar(frame,command=self.tree.yview); self.tree.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); self.tree.pack(fill='both',expand=True)
        for col,txt,w in zip(cols,('Time / offset','Symbol','Duration (ms)','Source'),(180,90,130,320)): self.tree.heading(col,text=txt); self.tree.column(col,width=w,anchor='w')
        ttk.Label(gen,text='DTMF generator',font=('TkDefaultFont',20,'bold'),foreground=GREEN).pack(anchor='w'); ttk.Label(gen,text='Enter a sequence or use the keypad. Audio is generated locally.').pack(anchor='w',pady=(6,14)); ttk.Entry(gen,textvariable=self.code,font=('Courier',19)).pack(fill='x',pady=(0,8)); keypad=ttk.Frame(gen); keypad.pack(anchor='w');
        for i,row in enumerate(('123A','456B','789C','*0#D')):
            for j,k in enumerate(row): ttk.Button(keypad,text=k,width=6,command=lambda k=k:self.code.set(self.code.get()+k)).grid(row=i,column=j,padx=4,pady=4)
        settings=ttk.Frame(gen); settings.pack(fill='x',pady=16); ttk.Label(settings,text='Tone (ms)').pack(side='left'); ttk.Entry(settings,textvariable=self.tone_ms,width=6).pack(side='left',padx=6); ttk.Label(settings,text='Gap (ms)').pack(side='left',padx=(12,0)); ttk.Entry(settings,textvariable=self.gap_ms,width=6).pack(side='left',padx=6)
        actions=ttk.Frame(gen); actions.pack(anchor='w'); ttk.Button(actions,text='Play',command=self.play).pack(side='left'); ttk.Button(actions,text='Save WAV…',command=self.save).pack(side='left',padx=6); ttk.Button(actions,text='Self-test / decode',command=self.self_test).pack(side='left'); ttk.Button(actions,text='Clear sequence',command=lambda:self.code.set('')).pack(side='left',padx=6)
        ttk.Label(gen,text='Test your own equipment and locally generated tones. No network connection or transmission control.',wraplength=640,foreground=MUTED).pack(anchor='w',pady=18)
        ttk.Label(root,textvariable=self.status,padding=(18,6),foreground=MUTED,wraplength=900).pack(fill='x'); root.protocol('WM_DELETE_WINDOW',self.close); self.refresh(); self.root.after(70,self.tick)
    def audio(self):
        if self.sd is None:
            import sounddevice as sd
            self.sd=sd
        return self.sd
    def refresh(self):
        if self.running: return
        try:
            sd=self.audio(); devices=sd.query_devices(); self.device_ids=[i for i,d in enumerate(devices) if d['max_input_channels']>0]; names=[f'{i}: {devices[i]["name"]}' for i in self.device_ids]; self.devices['values']=names
            if names:
                default=sd.default.device[0]; self.devices.current(self.device_ids.index(default) if default in self.device_ids else 0); self.status.set('Ready • Select an audio input or open a WAV.')
            else: self.status.set('No audio input found. WAV mode remains available.')
        except Exception as e: self.status.set(f'Audio unavailable: {e}. WAV mode remains available.')
    def start(self):
        if self.running: return
        if getattr(self,'file_busy',False):
            messagebox.showinfo('ToneScope','Wait for WAV decoding to finish.'); return
        try:
            sd=self.audio(); i=self.devices.current()
            if i<0: raise ValueError('Select an input device first.')
            dev=self.device_ids[i]; rate=int(sd.query_devices(dev)['default_samplerate']); d=Detector(rate,self.threshold.get()); self.q=queue.Queue(maxsize=64); self.stop_event=threading.Event(); self.dropped=0; self.source=self.input.get(); epoch=time.time(); self.seq.set('—'); self.last_event=None
            def cb(indata,frames,timing,status):
                if status: self.dropped+=1
                try: self.q.put_nowait(indata[:,0].copy())
                except queue.Full: self.dropped+=1
            self.stream=sd.InputStream(device=dev,channels=1,samplerate=rate,dtype='float32',blocksize=max(1,round(rate*.02)),callback=cb); self.stream.start(); self.running=True; self.start_btn.config(state='disabled'); self.stop_btn.config(state='normal'); self.devices.config(state='disabled'); self.status.set(f'Listening • {rate} Hz • mono')
            self.worker=threading.Thread(target=self.listen,args=(d,epoch,self.source,self.stop_event,self.q),daemon=True); self.worker.start()
        except Exception as e:
            if self.stream:
                try:self.stream.close()
                except Exception:pass
                self.stream=None
            self.running=False; messagebox.showerror('Audio input',str(e))
    def listen(self,d,epoch,source,stop,q):
        last_level=0
        try:
            while not stop.is_set() or not q.empty():
                try:x=q.get(timeout=.1)
                except queue.Empty:continue
                for event in d.feed(x): self.messages.put(('event',event,source,epoch))
                if time.monotonic()-last_level>.09:
                    self.messages.put(('level',d.level,d.powers.copy())); last_level=time.monotonic()
            for event in d.finish():self.messages.put(('event',event,source,epoch))
        except Exception as e:self.messages.put(('error',str(e)))
    def stop(self):
        if not self.running:return
        try:self.stream.stop(); self.stream.close()
        except Exception as e:self.status.set(str(e))
        self.stream=None; self.stop_event.set(); self.worker.join(timeout=2); self.running=False; self.start_btn.config(state='normal'); self.stop_btn.config(state='disabled'); self.devices.config(state='readonly'); self.status.set(f'Stopped • audio discontinuities: {self.dropped}')
    def tick(self):
        try:
            for _ in range(300):
                m=self.messages.get_nowait()
                if m[0]=='event':self.add_event(*m[1:])
                elif m[0]=='level':self.peak=m[1]; self.powers=m[2]; self.level.set(f'{self.peak:.1f} dBFS'); self.draw()
                elif m[0]=='wav':
                    events,source=m[1:]; self.seq.set('—'); self.last_event=None
                    for e in events:self.add_event(e,source,None)
                    self.status.set(f'WAV decoded • {len(events)} symbols'); self.file_busy=False
                elif m[0]=='error':self.status.set(m[1]); self.file_busy=False; messagebox.showerror('ToneScope',m[1])
                elif m[0]=='played':self.playing=False; self.status.set('Playback finished')
        except queue.Empty:pass
        self.root.after(70,self.tick)
    def add_event(self,e,source,epoch):
        timestamp=datetime.datetime.fromtimestamp(epoch+e.start).isoformat(timespec='milliseconds') if epoch is not None else f'+{e.start:.3f} s'
        row=(timestamp,e.key,round(e.duration*1000),source); self.rows.append(row); iid=self.tree.insert('','end',values=row); self.tree.see(iid)
        if self.last_event is None or self.last_event[0]!=source or e.start-self.last_event[1]>.7 or e.start<self.last_event[1]-.2:self.seq.set(e.key)
        else:self.seq.set((self.seq.get()+e.key)[-48:])
        self.last_event=(source,e.start+e.duration)
    def draw(self):
        c=self.canvas; c.delete('all'); w=c.winfo_width(); h=c.winfo_height();
        if w<20:return
        for i,(f,p) in enumerate(zip(ROWS+COLS,self.powers)):
            step=w/8; x=i*step; bh=max(0,min(1,(p+75)/75))*(h-28); c.create_rectangle(x+step*.22,h-22-bh,x+step*.78,h-22,fill=GREEN if i<4 else '#5fb3e8',outline=''); c.create_text(x+step/2,h-11,text=str(f),fill=MUTED,font=('TkDefaultFont',9))
        c.create_text(8,8,text='DTMF frequency bins (Hz)',fill=MUTED,anchor='nw',font=('TkDefaultFont',9))
    def open_wav(self):
        if self.running or getattr(self,'file_busy',False):messagebox.showinfo('ToneScope','Stop live input or wait for the current WAV.');return
        path=filedialog.askopenfilename(filetypes=[('PCM WAV','*.wav'),('All files','*')]);
        if not path:return
        self.file_busy=True; self.status.set('Decoding WAV…'); th=self.threshold.get()
        def task():
            try:self.messages.put(('wav',decode_wav(path,th),Path(path).name))
            except Exception as e:self.messages.put(('error',str(e)))
        threading.Thread(target=task,daemon=True).start()
    def export(self):
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]);
        if path:
            with open(path,'w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(['time_or_offset','symbol','duration_ms_estimate','source']);w.writerows(self.rows)
            self.status.set(f'Exported {len(self.rows)} events')
    def clear(self):
        self.rows.clear();self.tree.delete(*self.tree.get_children()); self.seq.set('—');self.last_event=None
    def signal(self):return generate(self.code.get().strip().upper(),48000,int(self.tone_ms.get()),int(self.gap_ms.get()))
    def save(self):
        try:
            x=self.signal(); p=filedialog.asksaveasfilename(defaultextension='.wav',filetypes=[('WAV','*.wav')]);
            if p:save_wav(p,x,48000);self.status.set('Test WAV saved')
        except Exception as e:messagebox.showerror('Generator',str(e))
    def play(self):
        if self.playing:return
        try:
            x=self.signal();sd=self.audio(); self.playing=True;self.status.set('Playing generated sequence…')
            def task():
                try:sd.play(x,48000,blocking=True)
                except Exception as e:self.messages.put(('error',str(e)))
                finally:self.messages.put(('played',))
            threading.Thread(target=task,daemon=True).start()
        except Exception as e:messagebox.showerror('Playback',str(e))
    def self_test(self):
        if self.running or getattr(self,'file_busy',False):messagebox.showinfo('ToneScope','Stop live input first.');return
        try:
            d=Detector(48000,self.threshold.get()); x=self.signal(); events=d.feed(x)+d.finish(); self.messages.put(('wav',events,'Internal generator')); expected=self.code.get().strip().upper(); got=''.join(e.key for e in events); messagebox.showinfo('Self-test',f'Expected: {expected}\nDecoded: {got}\n'+('PASS' if got==expected else 'MISMATCH — adjust duration or threshold.'))
        except Exception as e:messagebox.showerror('Self-test',str(e))
    def close(self):self.stop();self.root.destroy()

def main():
    root=tk.Tk(); App(root);root.mainloop()
