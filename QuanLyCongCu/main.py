import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import datetime
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from github import Github, GithubException, InputGitTreeElement, Auth
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import hashlib
import base64
import ctypes

# --- CONFIGURATION ---
REPO_NAME = "anhthuan1231/nso"
KEY_FILE_PATH = "KEYS.txt"
DATA_FOLDER_PATH = "Data"

def _gk():
    # Dynamic reconstruction of Secret Key
    p1 = "Mai" + "Van" + "Loi"
    p2 = "_" + "Ninja" + "School" + "Tool"
    p3 = "_" + "20" + "26"
    return p1 + p2 + p3

# --- THEME CONSTANTS ---
COLOR_BG = "#09090b"          # Zinc-950 (Darker)
COLOR_SIDEBAR = "#18181b"     # Zinc-900
COLOR_ACCENT = "#3b82f6"      # Blue-500
COLOR_ACCENT_HOVER = "#60a5fa" 
COLOR_TEXT = "#fafafa"        # Zinc-50
COLOR_TEXT_DIM = "#a1a1aa"    # Zinc-400
COLOR_INPUT_BG = "#27272a"    # Zinc-800
COLOR_BORDER = "#3f3f46"      # Zinc-700
COLOR_SUCCESS = "#22c55e"     # Green-500
COLOR_ERROR = "#ef4444"       # Red-500

FONT_MAIN = ('Segoe UI', 10)
FONT_BOLD = ('Segoe UI', 10, 'bold')
FONT_HEADING = ('Segoe UI', 16, 'bold')
FONT_MONO = ('Consolas', 9)

# --- SECURITY UTILS ---
def _get_cipher():
    # We use a 16-byte key derived from the secret phrase
    k = hashlib.sha1(_gk().encode('utf-8')).digest()[:16]
    return AES.new(k, AES.MODE_ECB)

def aes_encrypt(raw):
    try:
        cipher = _get_cipher()
        return base64.b64encode(cipher.encrypt(pad(raw.encode('utf-8'), 16))).decode('utf-8')
    except: return raw

def aes_decrypt(enc):
    try:
        cipher = _get_cipher()
        return unpad(cipher.decrypt(base64.b64decode(enc)), 16).decode('utf-8')
    except: return None

def calculate_blob_sha(file_path):
    """Calculate Git Blob SHA-1 for a local file to compare with GitHub."""
    filesize = os.path.getsize(file_path)
    with open(file_path, 'rb') as f:
        content = f.read()
    header = f"blob {filesize}\0".encode('utf-8')
    return hashlib.sha1(header + content).hexdigest()

# --- WINDOWS DARK MODE ---
def set_dark_title_bar(window):
    try:
        window.update()
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        set_window_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        get_parent = ctypes.windll.user32.GetParent
        hwnd = get_parent(window.winfo_id())
        value = ctypes.c_int(2)
        set_window_attribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(value), ctypes.sizeof(value))
    except: pass

# --- UI COMPONENTS ---
class ModernApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NSO Admin Console - Ultimate Sync")
        self.geometry("1100x750")
        self.configure(bg=COLOR_BG)
        set_dark_title_bar(self)
        
        self.github_client = None
        self.repo = None
        
        self.setup_styles()
        self.create_layout()
        
    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        
        style.configure(".", background=COLOR_BG, foreground=COLOR_TEXT, borderwidth=0)
        style.configure("TFrame", background=COLOR_BG)
        
        # Sidebar
        style.configure("Sidebar.TFrame", background=COLOR_SIDEBAR)
        
        # Modern Buttons
        style.configure("TButton", 
                        background=COLOR_INPUT_BG, 
                        foreground="white", 
                        borderwidth=0, 
                        font=FONT_MAIN,
                        padding=8)
        style.map("TButton", 
                  background=[('active', COLOR_BORDER), ('pressed', COLOR_ACCENT)])

        # Accent Button
        style.configure("Accent.TButton", 
                        background=COLOR_ACCENT, 
                        foreground="white",
                        font=('Segoe UI', 10, 'bold'))
        style.map("Accent.TButton", 
                  background=[('active', COLOR_ACCENT_HOVER), ('pressed', '#1d4ed8')])

        # Nav Button
        style.configure("Nav.TButton", 
                        background=COLOR_SIDEBAR, 
                        foreground=COLOR_TEXT, 
                        font=('Segoe UI', 11), 
                        anchor="w", 
                        padding=15,
                        borderwidth=0)
        style.map("Nav.TButton", 
                   background=[('active', '#3f3f46')],
                   foreground=[('active', 'white')])

        # Treeview
        style.configure("Treeview", 
                        background=COLOR_BG, 
                        foreground=COLOR_TEXT, 
                        fieldbackground=COLOR_BG,
                        rowheight=35,
                        font=FONT_MAIN,
                        borderwidth=0)
        style.configure("Treeview.Heading", 
                        background=COLOR_SIDEBAR, 
                        foreground="white", 
                        font=('Segoe UI', 10, 'bold'),
                        padding=10,
                        borderwidth=0)
        style.map("Treeview", background=[('selected', COLOR_ACCENT)])
        
        # Progress Bar
        style.configure("Horizontal.TProgressbar", 
                        troughcolor=COLOR_INPUT_BG, 
                        background=COLOR_ACCENT, 
                        thickness=4)

    def create_layout(self):
        # Container
        container = tk.Frame(self, bg=COLOR_BG)
        container.pack(fill="both", expand=True)
        
        # Sidebar
        self.sidebar = ttk.Frame(container, style="Sidebar.TFrame", width=260)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        
        # Brand
        brand = tk.Frame(self.sidebar, bg=COLOR_SIDEBAR, pady=30, padx=20)
        brand.pack(fill="x")
        tk.Label(brand, text="NSO ADMIN", bg=COLOR_SIDEBAR, fg="white", font=('Segoe UI', 22, 'bold')).pack(anchor="w")
        tk.Label(brand, text="DATA MANAGER TOOL", bg=COLOR_SIDEBAR, fg=COLOR_TEXT_DIM, font=('Segoe UI', 9)).pack(anchor="w")
        
        # Navigation
        self.nav_frame = tk.Frame(self.sidebar, bg=COLOR_SIDEBAR)
        self.nav_frame.pack(fill="both", expand=True, pady=20)
        
        self.create_nav_item("Dashboard", self.show_dashboard)
        self.create_nav_item("License Keys", self.show_keys)
        self.create_nav_item("Smart Sync", self.show_sync)
        self.create_nav_item("Encryption Tool", self.show_crypto)
        
        # Content
        self.content = tk.Frame(container, bg=COLOR_BG)
        self.content.pack(side="right", fill="both", expand=True)
        
        self.panels = {}
        self.init_dashboard()
        self.init_key_manager()
        self.init_sync()
        self.init_crypto()
        
        self.show_dashboard()

    def create_nav_item(self, text, cmd):
        btn = ttk.Button(self.nav_frame, text=f"  {text}", style="Nav.TButton", command=cmd)
        btn.pack(fill="x", pady=1)

    def switch_panel(self, name):
        for p in self.panels.values(): p.pack_forget()
        self.panels[name].pack(fill="both", expand=True, padx=40, pady=40)

    def show_dashboard(self): self.switch_panel("Dashboard")
    def show_keys(self): self.switch_panel("KeyManager")
    def show_sync(self): self.switch_panel("Sync")
    def show_crypto(self): self.switch_panel("Crypto")
    
    # --- PANELS ---
    
    def init_dashboard(self):
        p = tk.Frame(self.content, bg=COLOR_BG)
        self.panels["Dashboard"] = p
        
        tk.Label(p, text="Dashboard", bg=COLOR_BG, fg="white", font=('Segoe UI', 32, 'bold')).pack(anchor="w", pady=(0, 30))
        
        # GitHub Card
        card = tk.Frame(p, bg=COLOR_SIDEBAR, padx=25, pady=25)
        card.pack(fill="x", pady=10)
        
        tk.Label(card, text="GitHub Connection", bg=COLOR_SIDEBAR, fg=COLOR_ACCENT, font=FONT_HEADING).pack(anchor="w", pady=(0, 15))
        
        row = tk.Frame(card, bg=COLOR_SIDEBAR)
        row.pack(fill="x")
        
        tk.Label(row, text="Access Token:", bg=COLOR_SIDEBAR, fg=COLOR_TEXT).pack(side="left")
        self.token_var = tk.StringVar()
        e = tk.Entry(row, textvariable=self.token_var, bg=COLOR_INPUT_BG, fg="white", bd=0, relief="flat", show="•")
        e.pack(side="left", fill="x", expand=True, padx=15, ipady=8)
        
        ttk.Button(row, text="Authenticate", style="Accent.TButton", command=self.do_auth).pack(side="right")
        
        self.lbl_auth_status = tk.Label(card, text="Disconnected", bg=COLOR_SIDEBAR, fg=COLOR_TEXT_DIM, pady=10)
        self.lbl_auth_status.pack(anchor="w")

    def init_key_manager(self):
        p = tk.Frame(self.content, bg=COLOR_BG)
        self.panels["KeyManager"] = p
        
        tk.Label(p, text="License Management", bg=COLOR_BG, fg="white", font=('Segoe UI', 28)).pack(anchor="w")
        
        toolbar = tk.Frame(p, bg=COLOR_BG, pady=20)
        toolbar.pack(fill="x")
        
        ttk.Button(toolbar, text="Load from GitHub", command=self.fetch_keys).pack(side="left", padx=(0, 10))
        ttk.Button(toolbar, text="Save Changes", style="Accent.TButton", command=self.save_keys).pack(side="left")
        
        ttk.Button(toolbar, text="Add Key", style="Accent.TButton", command=self.add_key_row).pack(side="right")
        ttk.Button(toolbar, text="Delete Selected", command=self.delete_key_row).pack(side="right", padx=10)
        
        # Table
        cols = ("Key", "Type (Encrypted)", "Start", "End", "Notice")
        self.tree_keys = ttk.Treeview(p, columns=cols, show="headings", selectmode="browse")
        for c in cols:
            self.tree_keys.heading(c, text=c)
            self.tree_keys.column(c, width=150)
        self.tree_keys.pack(fill="both", expand=True)
        self.tree_keys.bind("<Double-1>", self.edit_key_cell)
        
        self.keys_data = []

    def init_sync(self):
        p = tk.Frame(self.content, bg=COLOR_BG)
        self.panels["Sync"] = p
        
        tk.Label(p, text="Smart Sync Center", bg=COLOR_BG, fg="white", font=('Segoe UI', 28)).pack(anchor="w", pady=(0, 20))
        
        # Config Area
        conf = tk.Frame(p, bg=COLOR_SIDEBAR, padx=20, pady=20)
        conf.pack(fill="x")
        
        tk.Label(conf, text="Local Data Directory", bg=COLOR_SIDEBAR, fg=COLOR_TEXT_DIM).pack(anchor="w")
        
        row = tk.Frame(conf, bg=COLOR_SIDEBAR, pady=10)
        row.pack(fill="x")
        
        self.sync_path = tk.StringVar(value=os.path.abspath("Data"))
        e = tk.Entry(row, textvariable=self.sync_path, bg=COLOR_INPUT_BG, fg="white", relief="flat")
        e.pack(side="left", fill="x", expand=True, ipady=6)
        ttk.Button(row, text="Browse", command=self.browse_sync).pack(side="right", padx=10)
        
        btn_area = tk.Frame(p, bg=COLOR_BG, pady=20)
        btn_area.pack(fill="x")
        
        ttk.Button(btn_area, text="START SYNC (Smart Diff)", style="Accent.TButton", command=self.start_sync).pack(side="left", ipady=5)
        self.lbl_sync_info = tk.Label(btn_area, text="Ready", bg=COLOR_BG, fg=COLOR_TEXT_DIM)
        self.lbl_sync_info.pack(side="left", padx=20)

        # Progress
        self.progress_var = tk.DoubleVar()
        self.pb = ttk.Progressbar(p, variable=self.progress_var, style="Horizontal.TProgressbar")
        self.pb.pack(fill="x", pady=10)
        
        # Console
        tk.Label(p, text="Console Log", bg=COLOR_BG, fg="white").pack(anchor="w")
        self.log_box = tk.Text(p, bg="#0f0f12", fg="#00ff00", font=FONT_MONO, height=15, relief="flat")
        self.log_box.pack(fill="both", expand=True, pady=5)

    def init_crypto(self):
        p = tk.Frame(self.content, bg=COLOR_BG)
        self.panels["Crypto"] = p
        
        tk.Label(p, text="Encryption Tool", bg=COLOR_BG, fg="white", font=('Segoe UI', 28)).pack(anchor="w", pady=(0, 20))
        
        # Input Area
        card = tk.Frame(p, bg=COLOR_SIDEBAR, padx=25, pady=25)
        card.pack(fill="x", pady=10)
        
        tk.Label(card, text="String Processor", bg=COLOR_SIDEBAR, fg=COLOR_ACCENT, font=FONT_HEADING).pack(anchor="w", pady=(0, 15))
        
        tk.Label(card, text="Input Text:", bg=COLOR_SIDEBAR, fg=COLOR_TEXT_DIM).pack(anchor="w")
        self.crypto_input = tk.Text(card, bg=COLOR_INPUT_BG, fg="white", font=FONT_MAIN, height=4, relief="flat", padx=10, pady=10, insertbackground="white")
        self.crypto_input.pack(fill="x", pady=(5, 15))
        
        btn_row = tk.Frame(card, bg=COLOR_SIDEBAR)
        btn_row.pack(fill="x")
        
        ttk.Button(btn_row, text="ENCRYPT", style="Accent.TButton", command=self.do_encrypt).pack(side="left", padx=(0, 10))
        ttk.Button(btn_row, text="DECRYPT", style="TButton", command=self.do_decrypt).pack(side="left")
        ttk.Button(btn_row, text="CLEAR", style="TButton", command=lambda: self.crypto_input.delete("1.0", "end")).pack(side="right")
        
        # Result Area
        tk.Label(p, text="Operation Log", bg=COLOR_BG, fg="white", font=FONT_BOLD).pack(anchor="w", pady=(20, 5))
        self.crypto_log = tk.Text(p, bg="#0f0f12", fg="#4ade80", font=FONT_MONO, height=12, relief="flat", padx=10, pady=10)
        self.crypto_log.pack(fill="both", expand=True)

    def crypto_log_msg(self, msg, mode="INFO"):
        prefix = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] [{mode}] "
        self.crypto_log.insert("end", prefix + msg + "\n")
        self.crypto_log.see("end")

    def do_encrypt(self):
        raw = self.crypto_input.get("1.0", "end-1c").strip()
        if not raw: return
        enc = aes_encrypt(raw)
        self.crypto_input.delete("1.0", "end")
        self.crypto_input.insert("1.0", enc)
        self.crypto_log_msg(f"Encrypted: {raw[:30]}... -> {enc[:30]}...", "ENC")
        # Copy to clipboard
        self.clipboard_clear()
        self.clipboard_append(enc)
        self.crypto_log_msg("Result copied to clipboard!", "SYS")

    def do_decrypt(self):
        enc = self.crypto_input.get("1.0", "end-1c").strip()
        if not enc: return
        raw = aes_decrypt(enc)
        if raw:
            self.crypto_input.delete("1.0", "end")
            self.crypto_input.insert("1.0", raw)
            self.crypto_log_msg(f"Decrypted: {enc[:30]}... -> {raw[:30]}...", "DEC")
        else:
            self.crypto_log_msg(f"Decryption Failed for: {enc[:30]}...", "ERR")
            messagebox.showerror("Error", "Decryption failed. Check if text is a valid Base64 AES string.")


    # --- LOGIC ---
    
    def log(self, msg, color=None):
        self.log_box.insert("end", f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        self.log_box.see("end")

    def do_auth(self):
        t = self.token_var.get().strip()
        if not t: return messagebox.showerror("Err", "Token needed")
        def _bg():
            try:
                auth = Auth.Token(t)
                # Disable Retry to fail fast on 403 Rate Limit
                self.github_client = Github(auth=auth, retry=0)
                u = self.github_client.get_user()
                login = u.login
                self.repo = self.github_client.get_repo(REPO_NAME)
                
                self.after(0, lambda: self.lbl_auth_status.config(text=f"Connected: {login} @ {REPO_NAME}", fg="#4ade80"))
                self.after(0, lambda: messagebox.showinfo("OK", "Connected!"))
                self.fetch_keys()
            except Exception as e:
                err = str(e)
                if "403" in err: err = "403 Forbidden: Check Token Permissions/Rate Limit."
                if "401" in err: err = "401 Unauthorized: Invalid Token."
                
                self.after(0, lambda: self.lbl_auth_status.config(text=f"Auth Failed", fg="#ef4444"))
                self.after(0, lambda: messagebox.showerror("Connection Error", err))
        threading.Thread(target=_bg).start()

    # --- KEYS Logic (Ported) ---
    def fetch_keys(self):
        if not self.repo: return
        def _t():
            try:
                c = self.repo.get_contents(KEY_FILE_PATH).decoded_content.decode('utf-8')
                self.keys_data = []
                for line in c.splitlines():
                    if "|" in line and not line.startswith("#"):
                        p = line.split("|")
                        k = aes_decrypt(p[0]) or p[0]
                        t = aes_decrypt(p[1]) or p[1]
                        self.keys_data.append([k, t, p[2], p[3], p[4]])
                self.after(0, self.refresh_keys_ui)
            except Exception as e:
                self.log(f"Fetch Error: {e}", COLOR_ERROR)
        threading.Thread(target=_t).start()
        
    def refresh_keys_ui(self):
        for i in self.tree_keys.get_children(): self.tree_keys.delete(i)
        for k in self.keys_data: self.tree_keys.insert("", "end", values=k)
        
    def add_key_row(self):
        self.show_key_dialog()
        
    def delete_key_row(self):
        s = self.tree_keys.selection()
        if not s: return
        if messagebox.askyesno("Confirm", "Delete selected key?"):
            for item in s:
                vals = self.tree_keys.item(item, 'values')
                self.keys_data = [x for x in self.keys_data if x[0] != vals[0]]
            self.refresh_keys_ui()

    def edit_key_cell(self, event):
        item = self.tree_keys.selection()
        if not item: return
        vals = list(self.tree_keys.item(item, 'values'))
        self.show_key_dialog(vals, item[0])

    def show_key_dialog(self, initial_values=None, item_id=None):
        dialog = tk.Toplevel(self)
        dialog.title("Key Information" if initial_values else "New Key")
        dialog.geometry("450x550")
        dialog.configure(bg=COLOR_SIDEBAR)
        dialog.transient(self)
        dialog.grab_set()
        set_dark_title_bar(dialog)

        # Center dialog
        x = self.winfo_x() + (self.winfo_width() // 2) - 225
        y = self.winfo_y() + (self.winfo_height() // 2) - 275
        dialog.geometry(f"+{x}+{y}")

        main_frame = tk.Frame(dialog, bg=COLOR_SIDEBAR, padx=30, pady=30)
        main_frame.pack(fill="both", expand=True)

        tk.Label(main_frame, text="License Key Details", bg=COLOR_SIDEBAR, fg=COLOR_ACCENT, font=FONT_HEADING).pack(anchor="w", pady=(0, 20))

        fields = [
            ("License Key", tk.StringVar(value=initial_values[0] if initial_values else "")),
            ("Type (e.g., map, tool)", tk.StringVar(value=initial_values[1] if initial_values else "map")),
            ("Start Date (HH:mm dd/MM/yyyy)", tk.StringVar(value=initial_values[2] if initial_values else datetime.datetime.now().strftime("%H:%M %d/%m/%Y"))),
            ("End Date (HH:mm dd/MM/yyyy)", tk.StringVar(value=initial_values[3] if initial_values else (datetime.datetime.now() + datetime.timedelta(days=30)).strftime("%H:%M %d/%m/%Y"))),
            ("Notice/Note", tk.StringVar(value=initial_values[4] if initial_values else "Active"))
        ]

        entries = []
        for label_text, var in fields:
            lbl = tk.Label(main_frame, text=label_text, bg=COLOR_SIDEBAR, fg=COLOR_TEXT_DIM, font=FONT_BOLD)
            lbl.pack(anchor="w", pady=(10, 5))
            entry = tk.Entry(main_frame, textvariable=var, bg=COLOR_INPUT_BG, fg="white", insertbackground="white", bd=0, relief="flat", font=FONT_MAIN)
            entry.pack(fill="x", ipady=8)
            entries.append(var)

        def save():
            data = [v.get().strip() for v in entries]
            if not data[0]: 
                messagebox.showerror("Error", "Key cannot be empty", parent=dialog)
                return
            
            if initial_values:
                # Update existing
                for i, k in enumerate(self.keys_data):
                    if k[0] == initial_values[0]:
                        self.keys_data[i] = data
                        break
            else:
                # Check duplicate
                if any(k[0] == data[0] for k in self.keys_data):
                    messagebox.showerror("Error", "Key already exists", parent=dialog)
                    return
                self.keys_data.append(data)
            
            self.refresh_keys_ui()
            dialog.destroy()

        btn_save = ttk.Button(main_frame, text="Confirm & Save" if not initial_values else "Update Changes", style="Accent.TButton", command=save)
        btn_save.pack(fill="x", pady=(30, 0), ipady=5)

    def save_keys(self):
        if not self.repo: return
        content = ""
        for k in self.keys_data:
            enc_key = aes_encrypt(k[0])
            enc_type = aes_encrypt(k[1])
            content += f"#key|type|start|end|notice\n{enc_key}|{enc_type}|{k[2]}|{k[3]}|{k[4]}\n"
        
        def _t():
            try:
                # Retry loop to handle 409 Conflicts (SHA mismatches)
                for attempt in range(3):
                    try:
                        # Get the existing file and its SHA
                        contents = self.repo.get_contents(KEY_FILE_PATH)
                        target = contents[0] if isinstance(contents, list) else contents
                        self.repo.update_file(target.path, f"Update Keys (Attempt {attempt+1})", content, target.sha)
                        self.after(0, lambda: messagebox.showinfo("OK", "Keys Saved to GitHub!"))
                        return # Success
                    except GithubException as ge:
                        if ge.status == 409: # Conflict - SHA changed
                            self.log(f"Conflict detected (409), retrying {attempt+1}... ", COLOR_ERROR)
                            time.sleep(1)
                            continue
                        if ge.status == 404: # Not found - create new
                            self.repo.create_file(KEY_FILE_PATH, "Create Keys", content)
                            self.after(0, lambda: messagebox.showinfo("OK", "Keys Created on GitHub!"))
                            return
                        raise ge # Other errors
                raise Exception("Gave up after 3 attempts due to persistent conflicts.")
            except Exception as e:
                self.log(f"Save Error: {e}", COLOR_ERROR)
                self.after(0, lambda: messagebox.showerror("Error", f"Could not save: {e}"))
        threading.Thread(target=_t).start()

    # --- SYNC LOGIC (ROBUST) ---
    def browse_sync(self):
        d = filedialog.askdirectory()
        if d: self.sync_path.set(d)

    def start_sync(self):
        if not self.repo: 
            messagebox.showerror("Err", "Not connected")
            return
            
        root_path = self.sync_path.get()
        if not os.path.exists(root_path): return
        
        self.log_box.delete("1.0", "end")
        self.log("Starting Smart Sync Analysis...", "white")
        
        def _sync_thread():
            try:
                # 1. Fetch Remote Tree (Blob Map)
                self.log("Fetching Remote Git Tree... (This avoids 409s)")
                remote_blobs = {} # path -> sha
                try:
                    # Get main branch SHA
                    branch = self.repo.get_branch("main")
                    tree = self.repo.get_git_tree(branch.commit.sha, recursive=True)
                    for element in tree.tree:
                        if element.type == "blob" and element.path.startswith("Data/"):
                            remote_blobs[element.path] = element.sha
                    self.log(f"Remote Index: {len(remote_blobs)} files found.")
                except Exception as e:
                    self.log(f"Warning: Could not fetch tree ({e}). Assuming empty.")
                
                # 2. Scan Local
                local_files = [] # (full, rel_path, git_path)
                for r, d, f in os.walk(root_path):
                    for file in f:
                        full = os.path.join(r, file)
                        rel = os.path.relpath(full, root_path)
                        git = "Data/" + rel.replace("\\", "/")
                        local_files.append((full, git))
                
                self.log(f"Local Index: {len(local_files)} files.")
                
                # 3. Calculate Diffs
                to_upload = []
                skipped = 0
                
                for full, git in local_files:
                    local_sha = calculate_blob_sha(full)
                    remote_sha = remote_blobs.get(git)
                    
                    if local_sha != remote_sha:
                        to_upload.append( (full, git, "UPDATE" if remote_sha else "CREATE") )
                    else:
                        skipped += 1
                
                self.log(f"Sync Plan: {len(to_upload)} to upload, {skipped} up-to-date.")
                
                if not to_upload:
                    self.after(0, lambda: messagebox.showinfo("Sync", "Everything is up to date!"))
                    return

                # 4. Upload Pool
                total = len(to_upload)
                completed_count = 0
                
                def _upload_task(item):
                    f_path, g_path, mode = item
                    with open(f_path, "rb") as f: content = f.read()
                    
                    # Retry Loop for 409s
                    for attempt in range(3):
                        try:
                            if mode == "CREATE":
                                self.repo.create_file(g_path, f"Add {g_path}", content)
                            else:
                                # Get FRESH sha just in case
                                f_gh = self.repo.get_contents(g_path)
                                self.repo.update_file(g_path, f"Update {g_path}", content, f_gh.sha)
                            return f"SUCCESS: {g_path}"
                        except GithubException as ge:
                            if ge.status == 409:
                                time.sleep(1)
                                # Force mode to UPDATE on retry usually
                                mode = "UPDATE" 
                                continue
                            if ge.status == 422: # Already exists?
                                mode = "UPDATE"
                                continue
                            return f"FAIL: {g_path} ({ge.message})"
                        except Exception as e:
                            return f"FAIL: {g_path} ({str(e)})"
                    return f"GAVE UP: {g_path}"

                with ThreadPoolExecutor(max_workers=5) as ex:
                    for res in ex.map(_upload_task, to_upload):
                        completed_count += 1
                        is_err = "FAIL" in res
                        self.after(0, lambda m=res: self.log(m))
                        self.after(0, lambda v=(completed_count/total)*100: self.progress_var.set(v))
                        
                self.log("SYNC COMPLETED.")
                self.after(0, lambda: messagebox.showinfo("Done", "Sync Completed Successfully"))
                
            except Exception as e:
                self.log(f"CRITICAL ERROR: {e}")
                
        threading.Thread(target=_sync_thread).start()

if __name__ == "__main__":
    app = ModernApp()
    app.mainloop()