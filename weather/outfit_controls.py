"""Outfit settings and replay controls for the existing Desk Controls window."""
from __future__ import annotations
from pathlib import Path
import threading
import requests
import panel_gate
from .outfit_settings import OutfitSettings, FILENAME, load, save

COMFORT_LABELS = {"I get cold easily":"cool", "Typical":"normal", "I get warm easily":"warm"}
PACE_LABELS = {"Relaxed (4 seconds)":"relaxed", "Normal (3 seconds)":"normal", "Quick (2 seconds)":"quick"}


def replay(session, base_url, data_dir, timeout=4):
    """Show the cached full outfit as a time-limited, queued notification."""
    import firmware_compat
    from . import outfit_cache, outfit_cards
    root=base_url.rstrip("/")
    advice=outfit_cache.load(Path(data_dir)/outfit_cache.FILENAME)
    preferences=load(Path(data_dir)/FILENAME)
    device=session.get(root+"/api/v1/device",timeout=timeout)
    device.raise_for_status()
    firmware_compat.observe_device(root,device.json())
    payload,_=outfit_cards.payload_for_panel(advice,preferences,session,root,timeout)
    # Lifetime is for pushed apps only; expiry was checked immediately above.
    payload.pop("lifetimeMs",None); payload.pop("lifetimeExpiry",None)
    payload["name"]="outfitdetail"
    payload["stack"]=True
    body=firmware_compat.prepare_payload(root,payload)
    with panel_gate.mutation("outfit_controls","other","outfitdetail",body=body) as gate:
        result=session.post(root+"/api/v1/notifications",json=body,timeout=timeout)
        gate.observe(result)
    result.raise_for_status()


def build_tab(parent, root, model, *, demo=False):
    import tkinter as tk
    from tkinter import ttk
    path=Path(model.data_dir)/FILENAME
    options=load(path)
    wrap=ttk.Frame(parent,padding=24); wrap.pack(fill="both",expand=True)
    ttk.Label(wrap,text="Tomorrow's outfit",style="Title.TLabel").pack(anchor="w")
    ttk.Label(wrap,text="Choose when you will be outside and how quickly the cards change.",
              style="Muted.TLabel",wraplength=590).pack(anchor="w",pady=(5,20))
    form=ttk.LabelFrame(wrap,text="  Your preferences  ",padding=18); form.pack(fill="x")
    start=tk.StringVar(value=str(options.start_hour)); end=tk.StringVar(value=str(options.end_hour))
    comfort=tk.StringVar(value=next(k for k,v in COMFORT_LABELS.items() if v==options.comfort))
    pace=tk.StringVar(value=next(k for k,v in PACE_LABELS.items() if v==options.pace))
    ttk.Label(form,text="Outdoor hours (24-hour time)").grid(row=0,column=0,columnspan=3,sticky="w",pady=(0,5))
    ttk.Spinbox(form,from_=0,to=23,textvariable=start,width=5).grid(row=1,column=0,sticky="w")
    ttk.Label(form,text="to").grid(row=1,column=1,padx=10)
    ttk.Spinbox(form,from_=0,to=23,textvariable=end,width=5).grid(row=1,column=2,sticky="w")
    ttk.Label(form,text="Temperature comfort").grid(row=2,column=0,columnspan=3,sticky="w",pady=(16,5))
    ttk.Combobox(form,textvariable=comfort,values=list(COMFORT_LABELS),state="readonly",width=26).grid(row=3,column=0,columnspan=3,sticky="w")
    ttk.Label(form,text="Card reading pace").grid(row=4,column=0,columnspan=3,sticky="w",pady=(16,5))
    ttk.Combobox(form,textvariable=pace,values=list(PACE_LABELS),state="readonly",width=26).grid(row=5,column=0,columnspan=3,sticky="w")
    message=tk.StringVar(value="Settings apply at the next weather refresh, usually within five minutes.")
    def save_settings():
        try:
            settings=OutfitSettings(int(start.get()),int(end.get()),COMFORT_LABELS[comfort.get()],PACE_LABELS[pace.get()])
            save(path,settings)
        except (ValueError,KeyError,OSError) as error:
            message.set(str(error)); return
        message.set("Saved. New advice appears at the next weather refresh, usually within five minutes.")
    ttk.Button(form,text="Save preferences",style="Accent.TButton",command=save_settings).grid(row=6,column=0,columnspan=3,sticky="w",pady=(18,0))
    controls=ttk.Frame(wrap); controls.pack(fill="x",pady=(18,0))
    def replay_clicked():
        if demo:
            message.set("Demo: replay is available when the real clock is connected."); return
        if model.config is None:
            message.set("Clock settings are unavailable. Reopen Desk Controls."); return
        message.set("Queuing the full outfit for the clock…")
        replay_button.state(["disabled"])
        def work():
            try:
                config=model.current_config()
                with requests.Session() as session: replay(session,config.panel.url,model.data_dir)
                result="Full outfit queued for the clock."
            except (ValueError,OSError,requests.RequestException) as error:
                result=f"Could not show the outfit: {error}"
            def done():
                message.set(result); replay_button.state(["!disabled"])
            try: root.after(0,done)
            except RuntimeError: pass
        threading.Thread(target=work,daemon=True).start()
    replay_button=ttk.Button(controls,text="Show full outfit on clock",command=replay_clicked)
    replay_button.pack(anchor="w")
    ttk.Label(wrap,textvariable=message,wraplength=590,style="Muted.TLabel").pack(anchor="w",pady=(12,0))
    return {"start":start,"end":end,"comfort":comfort,"pace":pace,"message":message,
            "save":save_settings,"replay":replay_clicked}
