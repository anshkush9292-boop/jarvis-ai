import os
import sys
import json
import time
import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
from tkinter import ttk
import tkinter.scrolledtext as st
import threading
import speech_recognition as sr
import google.generativeai as genai

# Import decoupled components
from core.engine import JarvisCore
from core.tts import TTSEngine
from core.stt import STTEngine
from core.error_handler import get_last_error, handle_error
from memory.manager import (
    clear_short_term_history, 
    load_short_term_history,
    load_long_term_memory,
    save_long_term_memory,
    update_long_term_fact,
    get_active_pending,
    clear_active_pending,
    promote_active_pending
)

class JarvisGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Jarvis - AI Voice Assistant")
        self.root.geometry("650x550")
        self.root.configure(bg="#1e1e24")

        # Centralized GUI Error Catching Setup
        self.root.report_callback_exception = self.handle_gui_exception

        # Initialize engines using saved configurations
        try:
            pref_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "personality", "preferences.json")
            voice_rate = 155
            voice_volume = 1.0
            voice_id = None
            
            if os.path.exists(pref_path):
                try:
                    with open(pref_path, "r", encoding="utf-8") as f:
                        pref = json.load(f)
                        voice_rate = pref.get("voice_rate", 155)
                        voice_volume = pref.get("voice_volume", 1.0)
                        voice_id = pref.get("voice_id", None)
                except Exception:
                    pass

            self.core = JarvisCore()
            self.tts = TTSEngine(rate=voice_rate, volume=voice_volume, voice_id=voice_id)
            self.stt = STTEngine()
        except Exception as e:
            err_msg = handle_error(e, "JarvisGUI initialization engines failed")
            messagebox.showerror("Initialization Error", f"{err_msg}\nCheck diagnostics or error.log for details.")
            sys.exit(1)
        
        self.listening_active = False
        self.listening_thread = None

        # Build UI Elements
        self.setup_styles()
        self.setup_menu()
        self.create_widgets()
        self.load_past_history()

    def handle_gui_exception(self, exc, val, tb):
        """GUI level uncaught exception handler - logs details and avoids console tracebacks."""
        handle_error(val, "Uncaught Tkinter GUI exception")

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure overall style
        style.configure('TFrame', background='#1e1e24')
        style.configure('TLabel', background='#1e1e24', foreground='#e0e0e0', font=('Segoe UI', 10))
        style.configure('TButton', background='#2a2a35', foreground='#ffffff', font=('Segoe UI', 9, 'bold'), borderwidth=1)
        style.map('TButton',
                  background=[('active', '#3f3f52'), ('disabled', '#1a1a20')],
                  foreground=[('active', '#ffffff'), ('disabled', '#777777')])
        
        # Primary Action Buttons
        style.configure('Listen.TButton', background='#1f8455', foreground='#ffffff')
        style.map('Listen.TButton', background=[('active', '#28a745')])
        
        style.configure('Stop.TButton', background='#b32424', foreground='#ffffff')
        style.map('Stop.TButton', background=[('active', '#dc3545')])

    def setup_menu(self):
        menubar = tk.Menu(self.root)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Diagnostics", command=self.open_diagnostics)
        menubar.add_cascade(label="Help", menu=help_menu)
        
        self.root.config(menu=menubar)

    def create_widgets(self):
        # Setup Resizable weights for grid layout
        self.root.rowconfigure(0, weight=0)  # Status Bar
        self.root.rowconfigure(1, weight=1)  # Chat Window (expands)
        self.root.rowconfigure(2, weight=0)  # Input Frame
        self.root.rowconfigure(3, weight=0)  # Controls Frame
        self.root.columnconfigure(0, weight=1)

        # 1. Status Bar
        self.status_var = tk.StringVar(value="Status: Ready")
        self.status_label = ttk.Label(self.root, textvariable=self.status_var, font=('Segoe UI', 11, 'bold'), anchor="w")
        self.status_label.grid(row=0, column=0, sticky="ew", padx=15, pady=10)
        self.status_label.configure(foreground="#00ffcc")

        # 2. Scrolled Text Chat Window
        self.chat_display = st.ScrolledText(
            self.root, 
            wrap=tk.WORD, 
            bg="#121216", 
            fg="#e0e0e0", 
            insertbackground="white",
            font=('Segoe UI', 10),
            state="disabled",
            relief="flat"
        )
        self.chat_display.grid(row=1, column=0, sticky="nsew", padx=15, pady=5)
        
        self.chat_display.tag_configure("user", foreground="#00e5ff", font=('Segoe UI', 10, 'bold'))
        self.chat_display.tag_configure("jarvis", foreground="#f8f8f2", font=('Segoe UI', 10))

        # 3. Text Input area (Text box + Send button)
        input_frame = ttk.Frame(self.root)
        input_frame.grid(row=2, column=0, sticky="ew", padx=15, pady=8)
        input_frame.columnconfigure(0, weight=1)
        input_frame.columnconfigure(1, weight=0)

        self.input_entry = ttk.Entry(input_frame, font=('Segoe UI', 10))
        self.input_entry.grid(row=0, column=0, sticky="ew", pady=2)
        self.input_entry.bind("<Return>", lambda e: self.send_text_query())

        self.send_button = ttk.Button(input_frame, text="Send", command=self.send_text_query)
        self.send_button.grid(row=0, column=1, padx=(8, 0), sticky="e")

        # 4. Control Action Buttons Frame
        control_frame = ttk.Frame(self.root)
        control_frame.grid(row=3, column=0, sticky="ew", padx=15, pady=(5, 15))
        control_frame.rowconfigure(0, weight=0)
        
        for col in range(5):
            control_frame.columnconfigure(col, weight=1)

        self.start_btn = ttk.Button(control_frame, text="🎤 Start Listening", style="Listen.TButton", command=self.start_listening)
        self.start_btn.grid(row=0, column=0, sticky="ew", padx=2)

        self.stop_btn = ttk.Button(control_frame, text="🛑 Stop Listening", style="Stop.TButton", command=self.stop_listening, state="disabled")
        self.stop_btn.grid(row=0, column=1, sticky="ew", padx=2)

        self.memory_btn = ttk.Button(control_frame, text="🧠 Memory", command=self.open_memory_dashboard)
        self.memory_btn.grid(row=0, column=2, sticky="ew", padx=2)

        self.clear_btn = ttk.Button(control_frame, text="🧹 Clear Chat", command=self.clear_chat)
        self.clear_btn.grid(row=0, column=3, sticky="ew", padx=2)

        self.save_btn = ttk.Button(control_frame, text="💾 Save Chat", command=self.save_chat)
        self.save_btn.grid(row=0, column=4, sticky="ew", padx=2)

    def update_status(self, text, color=None):
        def _update():
            self.status_var.set(f"Status: {text}")
            if color:
                self.status_label.configure(foreground=color)
        self.root.after(0, _update)

    def write_to_chat(self, text, tag="jarvis"):
        if tag not in ["user", "jarvis"]:
            # Suppress all system logs, debug separators, and restorations from the Chat Log UI
            return
        def _write():
            self.chat_display.configure(state="normal")
            if tag == "user":
                self.chat_display.insert(tk.END, "Aap: ", "user")
                self.chat_display.insert(tk.END, f"{text}\n")
            elif tag == "jarvis":
                self.chat_display.insert(tk.END, "Jarvis: ", "user")
                self.chat_display.insert(tk.END, f"{text}\n")
            self.chat_display.configure(state="disabled")
            self.chat_display.see(tk.END)
        self.root.after(0, _write)

    def load_past_history(self):
        # Load conversation history silently
        history = load_short_term_history()
        if history:
            for h in history:
                role = "user" if h["role"] == "user" else "jarvis"
                self.write_to_chat(h["message"], role)

    # =====================================================================
    # ACTIONS
    # =====================================================================
    def send_text_query(self):
        query = self.input_entry.get().strip()
        if not query:
            return
        
        self.input_entry.delete(0, tk.END)
        self.update_status("Thinking...", "#ffcc00")
        
        threading.Thread(
            target=self._process_query_thread,
            args=(query,),
            daemon=True
        ).start()

    def _process_query_thread(self, query):
        try:
            self.core.process_query(
                query=query,
                tts_engine=self.tts,
                ui_callback=self.write_to_chat
            )
        except Exception as e:
            handle_error(e, "Query execution threading fail")
        finally:
            self.update_status("Ready", "#00ffcc")

    def start_listening(self):
        self.listening_active = True
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.update_status("Calibrating / Listening...", "#00ffcc")

        self.listening_thread = threading.Thread(target=self._voice_loop, daemon=True)
        self.listening_thread.start()

    def stop_listening(self):
        self.listening_active = False
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.update_status("Ready", "#00ffcc")

    def _voice_loop(self):
        try:
            with sr.Microphone() as source:
                self.stt.calibrate(source, duration=1.5)
                
                while self.listening_active:
                    self.update_status("Suno, bolo abhi...", "#ff3399")
                    text = self.stt.listen_and_transcribe(source, phrase_time_limit=10, timeout=7)
                    
                    if not self.listening_active:
                        break

                    if text:
                        self.update_status("Thinking...", "#ffcc00")
                        self.core.process_query(
                            query=text,
                            tts_engine=self.tts,
                            ui_callback=self.write_to_chat
                        )
                    else:
                        self.update_status("Listening again...", "#00ffcc")
                        time.sleep(0.5)
        except Exception as e:
            handle_error(e, "Microphone recording failed")
        finally:
            self.root.after(0, lambda: self.stop_listening())

    def clear_chat(self):
        if messagebox.askyesno("Clear Chat", "Kya aap sach mein chat history clear karna chahte hain?"):
            clear_short_term_history()
            self.chat_display.configure(state="normal")
            self.chat_display.delete('1.0', tk.END)
            self.chat_display.configure(state="disabled")

    def save_chat(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
            title="Save Chat Transcript"
        )
        if file_path:
            try:
                content = self.chat_display.get('1.0', tk.END)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
                messagebox.showinfo("Success", "Chat transcript successfully saved!")
            except Exception as e:
                err_msg = handle_error(e, "Saving transcript failed")
                messagebox.showerror("Error", f"{err_msg}")

    # =====================================================================
    # HELP -> DIAGNOSTICS MODE
    # =====================================================================
    def open_diagnostics(self):
        diag_win = tk.Toplevel(self.root)
        diag_win.title("Diagnostics Information")
        diag_win.geometry("550x450")
        diag_win.configure(bg="#1a1a20")
        diag_win.grab_set()

        lbl_title = ttk.Label(diag_win, text="System Diagnostics Mode", font=('Segoe UI', 12, 'bold'))
        lbl_title.pack(anchor="w", padx=15, pady=10)

        txt_diag = st.ScrolledText(diag_win, bg="#121216", fg="#e0e0e0", font=('Consolas', 9), wrap=tk.WORD)
        txt_diag.pack(fill="both", expand=True, padx=15, pady=5)

        sdk_version = getattr(genai, "__version__", "Unknown SDK Version")
        active_model = getattr(self.core, "model_name", "None Initialized")
        conn_status = "Connected" if self.core.chat else "Not Connected"
        
        history_msgs = len(load_short_term_history())
        lt_mem = load_long_term_memory()
        goals_cnt = len(lt_mem.get("goals", []))
        proj_cnt = len(lt_mem.get("projects", []))
        facts_cnt = len(lt_mem.get("user_facts", {}))
        
        cmd_modules = []
        cmd_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "commands")
        if os.path.exists(cmd_dir) and os.path.isdir(cmd_dir):
            cmd_modules = [f.replace(".py", "") for f in os.listdir(cmd_dir) if f.endswith(".py") and not f.startswith("__")]

        last_err = get_last_error()

        diag_content = (
            f"==================================================\n"
            f"          JARVIS DIAGNOSTIC REPORT\n"
            f"==================================================\n"
            f"Gemini SDK Version:    {sdk_version}\n"
            f"Active Gemini Model:   {active_model}\n"
            f"API Connection Status: {conn_status}\n"
            f"\n"
            f"--- Memory Statistics ---\n"
            f"Short-Term Messages:   {history_msgs}\n"
            f"Long-Term User Facts:  {facts_cnt}\n"
            f"Saved Goals:           {goals_cnt}\n"
            f"Saved Projects:        {proj_cnt}\n"
            f"\n"
            f"--- Command Module Drivers ---\n"
            f"Loaded Drivers:        {', '.join(cmd_modules)}\n"
            f"\n"
            f"--- Last Technical Error Logged ---\n"
            f"{last_err}\n"
            f"==================================================\n"
        )
        
        txt_diag.insert(tk.END, diag_content)
        txt_diag.configure(state="disabled")

        ttk.Button(diag_win, text="Close Diagnostics", command=diag_win.destroy).pack(pady=10)

    # =====================================================================
    # MEMORY DASHBOARD
    # =====================================================================
    def open_memory_dashboard(self):
        db_win = tk.Toplevel(self.root)
        db_win.title("Jarvis Memory Dashboard")
        db_win.geometry("600x500")
        db_win.configure(bg="#1a1a20")
        db_win.grab_set()
        
        notebook = ttk.Notebook(db_win)
        notebook.pack(expand=True, fill="both", padx=10, pady=10)

        # Tab Frames
        tab_profile = ttk.Frame(notebook)
        tab_goals = ttk.Frame(notebook)
        tab_pref = ttk.Frame(notebook)
        tab_pending = ttk.Frame(notebook)

        notebook.add(tab_profile, text="Profile Facts")
        notebook.add(tab_goals, text="Goals & Projects")
        notebook.add(tab_pref, text="Preferences & Style")
        notebook.add(tab_pending, text="Pending Approvals")

        # ----------------------------------------------------
        # TAB 1: Profile Facts
        # ----------------------------------------------------
        lbl_p = ttk.Label(tab_profile, text="Saved Profile Facts:", font=('Segoe UI', 10, 'bold'))
        lbl_p.pack(anchor="w", padx=10, pady=5)

        tree_p = ttk.Treeview(tab_profile, columns=("Key", "Value"), show="headings", height=12)
        tree_p.heading("Key", text="Fact Name / Key")
        tree_p.heading("Value", text="Information")
        tree_p.column("Key", width=150)
        tree_p.column("Value", width=380)
        tree_p.pack(expand=True, fill="both", padx=10, pady=5)

        def refresh_profile_tab():
            tree_p.delete(*tree_p.get_children())
            
            # Load exclusively from long_term_memory.json
            lt_mem = load_long_term_memory()
            facts = lt_mem.get("user_facts", {})
            for k, v in facts.items():
                tree_p.insert("", tk.END, values=(k, v))

        refresh_profile_tab()

        def add_fact():
            key = simpledialog.askstring("Add Fact", "Fact Key Name (e.g. age, favorite_game):", parent=db_win)
            if not key: return
            val = simpledialog.askstring("Add Fact", f"Value for '{key}':", parent=db_win)
            if not val: return
            update_long_term_fact("user_facts", key.strip(), val.strip())
            refresh_profile_tab()
            self.core.build_system_instructions()
            self.core.initialize_gemini()
            messagebox.showinfo("Success", "Fact saved successfully!")

        def edit_fact():
            selected = tree_p.focus()
            if not selected:
                messagebox.showwarning("Select Fact", "Please select a fact to edit.")
                return
            values = tree_p.item(selected, "values")
            key, old_val = values[0], values[1]
            new_val = simpledialog.askstring("Edit Fact", f"New value for '{key}':", initialvalue=old_val, parent=db_win)
            if new_val is not None:
                update_long_term_fact("user_facts", key, new_val.strip())
                refresh_profile_tab()
                self.core.build_system_instructions()
                self.core.initialize_gemini()

        def delete_fact():
            selected = tree_p.focus()
            if not selected:
                messagebox.showwarning("Select Fact", "Please select a fact to delete.")
                return
            values = tree_p.item(selected, "values")
            key = values[0]
            if messagebox.askyesno("Delete Fact", f"Are you sure you want to delete fact '{key}'?", parent=db_win):
                lt_mem = load_long_term_memory()
                if "user_facts" in lt_mem and key in lt_mem["user_facts"]:
                    del lt_mem["user_facts"][key]
                    save_long_term_memory(lt_mem)
                    refresh_profile_tab()
                    self.core.build_system_instructions()
                    self.core.initialize_gemini()

        btn_frame_p = ttk.Frame(tab_profile)
        btn_frame_p.pack(fill="x", padx=10, pady=5)
        ttk.Button(btn_frame_p, text="Add Fact", command=add_fact).pack(side="left", padx=5)
        ttk.Button(btn_frame_p, text="Edit Fact", command=edit_fact).pack(side="left", padx=5)
        ttk.Button(btn_frame_p, text="Delete Fact", command=delete_fact).pack(side="left", padx=5)

        # ----------------------------------------------------
        # TAB 2: Goals & Projects
        # ----------------------------------------------------
        lbl_g = ttk.Label(tab_goals, text="Saved Goals & Projects:", font=('Segoe UI', 10, 'bold'))
        lbl_g.pack(anchor="w", padx=10, pady=5)

        tree_g = ttk.Treeview(tab_goals, columns=("Type", "Content"), show="headings", height=12)
        tree_g.heading("Type", text="Category")
        tree_g.heading("Content", text="Goal / Project description")
        tree_g.column("Type", width=120)
        tree_g.column("Content", width=410)
        tree_g.pack(expand=True, fill="both", padx=10, pady=5)

        def refresh_goals_tab():
            tree_g.delete(*tree_g.get_children())
            lt_mem = load_long_term_memory()
            
            for idx, g in enumerate(lt_mem.get("goals", [])):
                tree_g.insert("", tk.END, values=("Goal", g), iid=f"goals_{idx}")
            for idx, p in enumerate(lt_mem.get("projects", [])):
                tree_g.insert("", tk.END, values=("Project", p), iid=f"projects_{idx}")

        refresh_goals_tab()

        def add_goal_project():
            c_type = messagebox.askyesno("Goal or Project?", "Press Yes for 'Goal', No for 'Project'", parent=db_win)
            cat = "goals" if c_type else "projects"
            name = "Goal" if c_type else "Project"
            desc = simpledialog.askstring(f"Add {name}", f"Enter {name} description:", parent=db_win)
            if desc:
                lt_mem = load_long_term_memory()
                if cat not in lt_mem:
                    lt_mem[cat] = []
                lt_mem[cat].append(desc.strip())
                save_long_term_memory(lt_mem)
                refresh_goals_tab()
                self.core.build_system_instructions()
                self.core.initialize_gemini()

        def edit_goal_project():
            selected = tree_g.focus()
            if not selected:
                messagebox.showwarning("Select Entry", "Please select a Goal/Project to edit.")
                return
            cat_type = "goals" if "goals_" in selected else "projects"
            idx = int(selected.split("_")[-1])
            
            values = tree_g.item(selected, "values")
            old_desc = values[1]
            
            new_desc = simpledialog.askstring("Edit Entry", f"Edit details:", initialvalue=old_desc, parent=db_win)
            if new_desc:
                lt_mem = load_long_term_memory()
                lt_mem[cat_type][idx] = new_desc.strip()
                save_long_term_memory(lt_mem)
                refresh_goals_tab()
                self.core.build_system_instructions()
                self.core.initialize_gemini()

        def delete_goal_project():
            selected = tree_g.focus()
            if not selected:
                messagebox.showwarning("Select Entry", "Please select a Goal/Project to delete.")
                return
            cat_type = "goals" if "goals_" in selected else "projects"
            idx = int(selected.split("_")[-1])
            
            if messagebox.askyesno("Delete Entry", "Are you sure you want to delete this memory?", parent=db_win):
                lt_mem = load_long_term_memory()
                lt_mem[cat_type].pop(idx)
                save_long_term_memory(lt_mem)
                refresh_goals_tab()
                self.core.build_system_instructions()
                self.core.initialize_gemini()

        btn_frame_g = ttk.Frame(tab_goals)
        btn_frame_g.pack(fill="x", padx=10, pady=5)
        ttk.Button(btn_frame_g, text="Add Item", command=add_goal_project).pack(side="left", padx=5)
        ttk.Button(btn_frame_g, text="Edit Item", command=edit_goal_project).pack(side="left", padx=5)
        ttk.Button(btn_frame_g, text="Delete Item", command=delete_goal_project).pack(side="left", padx=5)

        # ----------------------------------------------------
        # TAB 3: Preferences & Style (Voice Selection Menu & Controls)
        # ----------------------------------------------------
        lbl_pr = ttk.Label(tab_pref, text="Settings & Style Editor:", font=('Segoe UI', 10, 'bold'))
        lbl_pr.pack(anchor="w", padx=10, pady=5)

        # Model field
        model_frame = ttk.Frame(tab_pref)
        model_frame.pack(fill="x", padx=10, pady=3)
        ttk.Label(model_frame, text="Gemini Model:", width=15).pack(side="left")
        ent_model = ttk.Entry(model_frame, font=('Segoe UI', 9))
        ent_model.pack(side="left", fill="x", expand=True)
        ent_model.insert(0, os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite"))

        # Voice selection field
        voice_frame = ttk.Frame(tab_pref)
        voice_frame.pack(fill="x", padx=10, pady=3)
        ttk.Label(voice_frame, text="TTS Voice Name:", width=15).pack(side="left")
        
        voices_list = self.tts.get_available_voices()
        voice_names = [v["name"] for v in voices_list]
        voice_id_map = {v["name"]: v["id"] for v in voices_list}
        
        cb_voice = ttk.Combobox(voice_frame, values=voice_names, state="readonly", font=('Segoe UI', 9))
        cb_voice.pack(side="left", fill="x", expand=True)
        
        active_voice_id = self.tts.voice_id
        for v in voices_list:
            if v["id"] == active_voice_id:
                cb_voice.set(v["name"])
                break

        # Speech rate field (slider scale)
        rate_frame = ttk.Frame(tab_pref)
        rate_frame.pack(fill="x", padx=10, pady=3)
        ttk.Label(rate_frame, text="TTS Voice Rate:", width=15).pack(side="left")
        scale_rate = ttk.Scale(rate_frame, from_=100, to=250, orient="horizontal")
        scale_rate.set(self.tts.rate)
        scale_rate.pack(side="left", fill="x", expand=True)

        # Speech volume field (slider scale)
        vol_frame = ttk.Frame(tab_pref)
        vol_frame.pack(fill="x", padx=10, pady=3)
        ttk.Label(vol_frame, text="TTS Volume:", width=15).pack(side="left")
        scale_vol = ttk.Scale(vol_frame, from_=0.1, to=1.0, orient="horizontal")
        scale_vol.set(self.tts.volume)
        scale_vol.pack(side="left", fill="x", expand=True)

        # Communication Style Rules
        lbl_rules = ttk.Label(tab_pref, text="Communication Style Rules (One per line):")
        lbl_rules.pack(anchor="w", padx=10, pady=(10, 2))
        
        txt_rules = st.ScrolledText(tab_pref, height=5, bg="#121216", fg="#e0e0e0", font=('Segoe UI', 9))
        txt_rules.pack(fill="both", expand=True, padx=10, pady=5)

        pref_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "personality", "preferences.json")
        style_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "personality", "communication_style.json")

        if os.path.exists(style_path):
            try:
                with open(style_path, "r", encoding="utf-8") as f:
                    style = json.load(f)
                    rules = style.get("writing_style_rules", [])
                    txt_rules.insert(tk.END, "\n".join(rules))
            except Exception:
                pass

        def save_tab_preferences():
            new_model = ent_model.get().strip()
            os.environ["GEMINI_MODEL"] = new_model
            self.core.initialize_gemini(model_override=new_model)

            # Rewrite .env
            env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
            if os.path.exists(env_path):
                try:
                    with open(env_path, "r", encoding="utf-8") as f:
                        lines = f.readlines()
                    with open(env_path, "w", encoding="utf-8") as f:
                        for line in lines:
                            if line.strip().startswith("GEMINI_MODEL="):
                                f.write(f"GEMINI_MODEL={new_model}\n")
                            elif line.strip().startswith("GEMINI_API_KEY="):
                                # keep key intact
                                f.write(line)
                            else:
                                f.write(line)
                except Exception:
                    pass

            # Save preferences.json and update tts on the fly
            try:
                selected_voice_name = cb_voice.get()
                new_voice_id = voice_id_map.get(selected_voice_name)
                new_rate = int(scale_rate.get())
                new_vol = float(scale_vol.get())
                
                self.tts.set_properties(voice_id=new_voice_id, rate=new_rate, volume=new_vol)
                
                pref_data = {
                    "voice_id": new_voice_id,
                    "voice_rate": new_rate,
                    "voice_volume": new_vol
                }
                with open(pref_path, "w", encoding="utf-8") as f:
                    json.dump(pref_data, f, indent=2)
            except Exception as e:
                print(f"[GUI ERROR] Preferences save failed: {e}")

            # Save communication_style.json rules
            if os.path.exists(style_path):
                try:
                    with open(style_path, "r", encoding="utf-8") as f:
                        style_data = json.load(f)
                    raw_lines = txt_rules.get('1.0', tk.END).strip().split("\n")
                    style_data["writing_style_rules"] = [rl.strip() for rl in raw_lines if rl.strip()]
                    with open(style_path, "w", encoding="utf-8") as f:
                        json.dump(style_data, f, ensure_ascii=False, indent=2)
                except Exception:
                    pass

            # Rebuild System Instructions
            self.core.build_system_instructions()
            self.core.initialize_gemini()
            
            messagebox.showinfo("Success", "Preferences and rules saved successfully!")

        ttk.Button(tab_pref, text="Save Preferences", command=save_tab_preferences).pack(pady=10)

        # ----------------------------------------------------
        # TAB 4: Pending Approvals
        # ----------------------------------------------------
        lbl_pe = ttk.Label(tab_pending, text="Candidate Memory Waiting For Review:", font=('Segoe UI', 10, 'bold'))
        lbl_pe.pack(anchor="w", padx=10, pady=10)

        fact_frame = ttk.LabelFrame(tab_pending, text="Pending Memory Fact details", padding=15)
        fact_frame.pack(fill="x", padx=10, pady=5)

        lbl_details = ttk.Label(fact_frame, text="No pending approvals.", justify="left", wraplength=500)
        lbl_details.pack(anchor="w")

        def refresh_pending_tab():
            fact = get_active_pending()
            if fact:
                details = (
                    f"Category:  {fact.get('category')}\n"
                    f"Fact Key:  {fact.get('key')}\n"
                    f"Value:     {fact.get('value')}\n"
                    f"Detected:  {fact.get('timestamp')}"
                )
                lbl_details.configure(text=details)
                btn_approve.configure(state="normal")
                btn_reject.configure(state="normal")
            else:
                lbl_details.configure(text="No active pending memories waiting for approval.")
                btn_approve.configure(state="disabled")
                btn_reject.configure(state="disabled")

        def approve_pending():
            promote_active_pending()
            refresh_pending_tab()
            refresh_profile_tab()
            refresh_goals_tab()
            self.core.build_system_instructions()
            self.core.initialize_gemini()
            messagebox.showinfo("Approved", "Fact promoted to long-term memory!")

        def reject_pending():
            clear_active_pending()
            refresh_pending_tab()
            messagebox.showinfo("Rejected", "Fact has been discarded.")

        btn_frame_pe = ttk.Frame(tab_pending)
        btn_frame_pe.pack(fill="x", padx=10, pady=15)

        btn_approve = ttk.Button(btn_frame_pe, text="Approve Memory", command=approve_pending)
        btn_approve.pack(side="left", padx=5)

        btn_reject = ttk.Button(btn_frame_pe, text="Reject / Discard", command=reject_pending)
        btn_reject.pack(side="left", padx=5)

        refresh_pending_tab()

def main():
    root = tk.Tk()
    app = JarvisGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
