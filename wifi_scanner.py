import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import threading
import datetime
import time
import socket
import re
from collections import Counter
import urllib.request

# --- GLOBAL UTILS ---
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
        s.close()
        return IP
    except:
        return "127.0.0.1"

def get_oui_vendor(mac):
    mac = mac.lower().replace("-", ":")
    vendors = {
        "d8:07:b6": "Tp-Link", "c0:25:e9": "Tp-Link", "50:c7:bf": "Tp-Link", "e8:48:b8": "Tp-Link",
        "84:16:f9": "Tp-Link", "98:ded0": "Tp-Link", "c0:4a:00": "Tp-Link", "18:a6:f7": "Tp-Link", "e4:c3:2a": "Tp-Link",
        "00:1d:7e": "Linksys", "c4:41:1e": "Linksys",
        "f8:32:e4": "Asus", "04:92:26": "Asus", "00:1e:8c": "Asus", "3c:7c:3f": "Asus",
        "50:ff:20": "Keenetic", "00:2b:67": "Keenetic", "e8:28:fa": "Keenetic",
        "cc:5d:4e": "Zyxel", "00:a0:c5": "Zyxel", "5c:e2:8c": "Zyxel", "00:19:cb": "Zyxel",
        "10:c6:1f": "Zyxel", "40:4a:03": "Zyxel", "f4:8c:eb": "Zyxel",
        "00:1e:10": "Huawei", "00:25:9e": "Huawei", "00:46:4b": "Huawei", "00:e0:fc": "Huawei",
        "28:6e:d4": "Huawei", "48:46:fb": "Huawei", "4c:54:99": "Huawei", "80:b6:86": "Huawei",
        "84:a8:e4": "Huawei", "a4:93:3f": "Huawei",
        "a8:5b:db": "Apple", "f8:ff:c2": "Apple", "60:c5:47": "Apple",
        "00:90:a9": "WD", 
        "00:14:5c": "Superonline (AirTies)", "00:26:15": "AirTies", "18:28:61": "AirTies", "88:41:fc": "AirTies",
        "d8:4c:90": "ZTE", "e0:05:c5": "Tp-Link", "f4:f2:6d": "Tp-Link",
        "c8:3a:35": "Tenda", "cc:2d:21": "Tenda",
        "00:e0:4c": "Realtek", "dc:ef:ca": "Zyxel",
        "c4:04:15": "Netgear", "b8:27:eb": "Raspberry Pi", "dc:a6:32": "Raspberry Pi",
        "00:50:56": "VMware", "00:0c:29": "VMware"
    }
    clean_mac = mac.replace(":", "")
    if len(clean_mac) < 6: return "Bilinmiyor"
    for prefix, name in vendors.items():
        if clean_mac.startswith(prefix.replace(":", "")): return name
    return "-"

def get_default_creds(brand):
    brand = brand.lower()
    creds = []
    if "tp-link" in brand: creds = [("admin","admin"), ("admin","password"), ("admin","1234")]
    elif "zyxel" in brand: creds = [("admin","1234"), ("admin","ttnet")]
    elif "asus" in brand: creds = [("admin","admin")]
    elif "keenetic" in brand: creds = [("admin","1234")]
    elif "huawei" in brand or "superonline" in brand: creds = [("admin","superonline"), ("admin","admin")]
    elif "airties" in brand: creds = [("admin","ttnet")]
    elif "tenda" in brand: creds = [("admin","admin")]
    else: creds = [("admin","admin"), ("admin","password")]
    return creds

BG_COLOR = "#0f0f0f"
FG_COLOR = "#00ff41" # Hacker Green
HL_COLOR = "#222222"
BTN_BG = "#1a1a1a"

class WifiScannerTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.var_show_all = tk.BooleanVar(value=True) 
        self.var_continuous = tk.BooleanVar(value=False)
        self.is_scanning = False
        self.raw_output = "" 
        self.init_ui()
        self.last_parsed_data = []

    def init_ui(self):
        control = tk.Frame(self, bg=BG_COLOR)
        control.pack(fill=tk.X)
        btn_fr = tk.Frame(control, bg=BG_COLOR); btn_fr.pack(fill=tk.X, pady=2)
        
        def mk_btn(parent, text, cmd):
            return tk.Button(parent, text=text, command=cmd, bg=BTN_BG, fg=FG_COLOR, activebackground=FG_COLOR, activeforeground=BG_COLOR, relief=tk.FLAT, padx=10)

        mk_btn(btn_fr, "DERİN TARAMA (YENİ)", self.manual_scan).pack(side=tk.LEFT, padx=2)
        mk_btn(btn_fr, "BAĞLANTIYI KES & TARA", self.disconnect_and_scan).pack(side=tk.LEFT, padx=2)
        mk_btn(btn_fr, "KAYITLI ŞİFRE", self.show_pass).pack(side=tk.LEFT, padx=2)
        mk_btn(btn_fr, "HAM VERİ", self.show_raw_debug).pack(side=tk.LEFT, padx=10)
        
        opt_fr = tk.Frame(control, bg=BG_COLOR); opt_fr.pack(fill=tk.X, pady=2)
        chk_style = {"bg": BG_COLOR, "fg": FG_COLOR, "selectcolor": "#333333", "activebackground": BG_COLOR, "activeforeground": FG_COLOR}
        tk.Checkbutton(opt_fr, text="Tüm Listeyi Göster", variable=self.var_show_all, command=self.refresh, **chk_style).pack(side=tk.LEFT, padx=5)
        self.status = tk.Label(control, text="Sistem Hazır", bg=BG_COLOR, fg=FG_COLOR, font=("Consolas", 10))
        self.status.pack(side=tk.RIGHT, padx=10)
        
        self.lbl_win_cnt = tk.Label(control, text="", bg=BG_COLOR, fg="#ffff00", font=("Consolas", 9))
        self.lbl_win_cnt.pack(side=tk.RIGHT, padx=10)

        cols = ("ssid", "brand", "mac", "signal", "channel", "security", "isp")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        self.tree.tag_configure("sec_high", foreground="#00ff00")
        self.tree.tag_configure("sec_med", foreground="#ffff00")
        self.tree.tag_configure("sec_low", foreground="#ff0000")
        
        self.tree.heading("ssid", text="Ağ Adı"); self.tree.column("ssid", width=140)
        self.tree.heading("brand", text="Marka"); self.tree.column("brand", width=90)
        self.tree.heading("mac", text="MAC"); self.tree.column("mac", width=100)
        self.tree.heading("signal", text="Güç"); self.tree.column("signal", width=40)
        self.tree.heading("channel", text="CH"); self.tree.column("channel", width=30)
        self.tree.heading("security", text="Güvenlik"); self.tree.column("security", width=110)
        self.tree.heading("isp", text="İSS"); self.tree.column("isp", width=80)
        
        scroll = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scroll.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<Double-1>", lambda e: self.show_default_creds())
        self.manual_scan(force_disconnect=False)

    def manual_scan(self, force_disconnect=False):
        if self.is_scanning: return
        self.is_scanning = True
        self.status.config(text=">> TARIYOR... <<")
        self.tree.delete(*self.tree.get_children())
        threading.Thread(target=self.scan_thread, args=(force_disconnect,), daemon=True).start()

    def disconnect_and_scan(self):
        if messagebox.askyesno("Bağlantı Kes", "Daha iyi tarama için WiFi bağlantısını kısa süreliğine keseceğim. Onaylıyor musunuz?"):
            self.manual_scan(force_disconnect=True)

    def toggle_cont(self):
        if self.var_continuous.get(): self.manual_scan()

    def scan_thread(self, force_disconnect):
        try:
            si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            if force_disconnect:
                self.update_status("Bağlantı Kesiliyor (Sinyl Gücünü Arttırmak için)...")
                subprocess.run(['netsh', 'wlan', 'disconnect'], startupinfo=si)
                time.sleep(2)
            
            self.update_status("Tarama başlatılıyor...")
            subprocess.run(['netsh', 'wlan', 'show', 'networks', 'mode=bssid'], capture_output=True, startupinfo=si)
            for i in range(2, 0, -1): self.update_status(f"Veri toplanıyor... {i}"); time.sleep(1.0)
            self.update_status("Veriler okunuyor...")
            res = subprocess.run(['netsh', 'wlan', 'show', 'networks', 'mode=bssid'], capture_output=True, startupinfo=si)
            
            raw = res.stdout
            out = ""
            for enc in ['utf-8', 'cp1254', 'cp857', 'cp437', 'latin-1']:
                try: out = raw.decode(enc); break
                except: pass
            if not out: out = raw.decode('utf-8', errors='ignore')
                
            self.raw_output = out
            self.parent.after(0, lambda: self.parse(out))
            
            if force_disconnect:
                # Optionally auto-connect back? No, that's dangerous if we don't know the profile. User connects manually.
                pass

        except: pass
        finally:
            self.is_scanning = False

    def update_status(self, txt): self.parent.after(0, lambda: self.status.config(text=txt))

    def parse(self, out):
        lines = out.splitlines()
        cur_ssid = None; cur_auth = "-"
        parsed = []
        temp = None
        
        win_count = 0
        try:
            match = re.search(r"(\d+) (networks|ağ)", out, re.IGNORECASE)
            if match: win_count = int(match.group(1))
        except: pass
        
        self.lbl_win_cnt.config(text=f"Windows Kaydı: {win_count}")

        def check(line, keys): return any(k.lower() in line.lower() for k in keys)

        k_ssid = ["SSID"]; k_bssid = ["BSSID"]; k_auth = ["Authentication", "Kimlik Doğrulama", "Doğrulama"]
        k_sig = ["Signal", "Sinyal"]; k_ch = ["Channel", "Kanal"]

        for line in lines:
            line = line.strip()
            if not line: continue
            
            if check(line, k_bssid) and ":" in line:
                 try:
                    mac = line.split(":", 1)[1].strip()
                    temp = {"ssid": cur_ssid if cur_ssid else "(Bilinmeyen)", "mac": mac, "auth": cur_auth, "signal": 0, "channel": "-", "isp": self.estimate_isp(cur_ssid if cur_ssid else ""), "brand": get_oui_vendor(mac)}
                    parsed.append(temp)
                 except: pass
            elif check(line, k_ssid) and ":" in line and not check(line, ['BSSID', 'BSSID:']):
                parts = line.split(":", 1)
                cur_ssid = parts[1].strip()
                if not cur_ssid: cur_ssid = "(Gizli)"
                cur_auth = "-"
            elif check(line, k_auth): cur_auth = line.split(":", 1)[1].strip()
            elif temp:
                if check(line, k_sig):
                    try: temp["signal"] = int(line.split(":", 1)[1].strip().replace("%", ""))
                    except: pass
                elif check(line, k_ch):
                    try: temp["channel"] = line.split(":", 1)[1].strip()
                    except: pass
                    
        self.last_parsed_data = parsed
        self.refresh()
        
        # Diagnostic Check
        if len(parsed) <= 1:
            msg = "Sadece 1 modem bulundu!\n\nEğer etrafta başka ağlar varsa, Windows 'Konum' (Location) servisiniz kapalı olabilir.\n\nÇözüm:\n1. Windows Ayarları -> Gizlilik -> Konum'u AÇIN.\n2. 'Bağlantıyı Kes & Tara' butonunu deneyin."
            messagebox.showwarning("Az Sayıda Ağ Tespit Edildi", msg)

    def estimate_isp(self, ssid):
        s = ssid.lower()
        if "superonline" in s: return "Superonline"
        if "turktelekom" in s or "ttnet" in s: return "Türk Telekom"
        if "vodafone" in s: return "Vodafone"
        if "kablonet" in s: return "Kablonet"
        if "keenetic" in s: return "Keenetic"
        return "-"

    def analyze_security(self, auth):
        auth = auth.upper()
        if "WPA3" in auth: return "WPA3 (Kilitli)", "sec_high"
        if "WPA2" in auth: return "WPA2 (Güvenli)", "sec_high"
        if "WPA" in auth and "WPA2" not in auth: return "WPA (Eski)", "sec_med"
        if "WEP" in auth: return "WEP (KIRILABİLİR)", "sec_low"
        if "OPEN" in auth or "AÇIK" in auth: return "AÇIK (TEHLİKE)", "sec_low"
        return f"{auth}", "sec_med"

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        data = self.last_parsed_data
        if not self.var_show_all.get():
            grouped = {}
            for i in data:
                if i['ssid'] not in grouped or i['signal'] > grouped[i['ssid']]['signal']: grouped[i['ssid']] = i
            data = list(grouped.values())
        data.sort(key=lambda x: x['signal'], reverse=True)
        for i in data:
            sec_text, sec_tag = self.analyze_security(i['auth'])
            self.tree.insert("", tk.END, values=(i['ssid'], i['brand'], i['mac'] if self.var_show_all.get() else "--", f"{i['signal']}%", i['channel'], sec_text, i['isp']), tags=(sec_tag,))
        self.status.config(text=f"Listelenen: {len(data)}")

    def analyze_channels(self):
        if not self.last_parsed_data: return
        cnt = Counter([int(x['channel']) for x in self.last_parsed_data if x['channel'].isdigit()])
        best_ch = min([1,6,11], key=lambda k: cnt.get(k, 0))
        msg = f"TAVSİYE EDİLEN KANAL: {best_ch}"
        tk.messagebox.showinfo("Kanal Analizi", msg)

    def show_pass(self):
        sel = self.tree.selection()
        if not sel: return
        ssid = self.tree.item(sel[0], "values")[0]
        try:
             si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
             res = subprocess.run(['netsh', 'wlan', 'show', 'profile', f'name={ssid}', 'key=clear'], capture_output=True, startupinfo=si)
             pwd = "Yok"; out = res.stdout.decode('cp1254', errors='ignore')
             for l in out.splitlines():
                 if "Key Content" in l or "Anahtar İçeriği" in l: pwd = l.split(":", 1)[1].strip(); break
             messagebox.showinfo("Kayıtlı Şifre", f"{ssid}\n{pwd}")
        except: pass

    def show_default_creds(self):
        sel = self.tree.selection()
        if not sel: return
        vals = self.tree.item(sel[0], "values"); brand = vals[1]
        creds = get_default_creds(brand)
        msg = f"Marka: {brand}\nTarget Default Creds:\n" + ("-"*30) + "\n"
        for u, p in creds: msg += f"{u} : {p}\n"
        messagebox.showinfo("Fabrika Şifreleri", msg)

    def show_raw_debug(self):
        w = tk.Toplevel(self.parent)
        t = tk.Text(w, width=80, height=30, bg="black", fg="green"); t.pack(expand=True, fill=tk.BOTH)
        t.insert(tk.END, self.raw_output)

class LanScannerTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.is_scanning = False
        self.active_hosts = []
        self.init_ui()

    def init_ui(self):
        control = tk.Frame(self, bg=BG_COLOR); control.pack(fill=tk.X)
        self.lbl_cnt = tk.Label(control, text="Cihazlar: 0", font=("Consolas", 12, "bold"), bg=BG_COLOR, fg="#00ffff"); self.lbl_cnt.pack(side=tk.LEFT, padx=10)
        
        def mk_btn(parent, text, cmd): return tk.Button(parent, text=text, command=cmd, bg=BTN_BG, fg=FG_COLOR, relief=tk.FLAT, padx=10)
        
        mk_btn(control, "YENİ TARAMA (HIZLI)", lambda: self.start_scan(False)).pack(side=tk.LEFT, padx=5)
        mk_btn(control, "HAYALET AVCISI (FULL)", lambda: self.start_scan(True)).pack(side=tk.LEFT, padx=5)
        mk_btn(control, "PORT TARA", self.pscan).pack(side=tk.LEFT, padx=5)
        mk_btn(control, "KAYDET", self.save_results).pack(side=tk.LEFT, padx=5)
        self.stat = tk.Label(control, text="Hazır", bg=BG_COLOR, fg=FG_COLOR); self.stat.pack(side=tk.RIGHT)
        
        cols = ("ip", "mac", "hostname", "brand", "ports", "status")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        self.tree.heading("ip", text="IP Adresi"); self.tree.column("ip", width=110)
        self.tree.heading("mac", text="MAC"); self.tree.column("mac", width=120)
        self.tree.heading("hostname", text="Cihaz Adı"); self.tree.column("hostname", width=150)
        self.tree.heading("brand", text="Üretici"); self.tree.column("brand", width=120)
        self.tree.heading("ports", text="Açık Portlar"); self.tree.column("ports", width=100)
        self.tree.heading("status", text="Durum"); self.tree.column("status", width=80)
        self.tree.tag_configure("ghost", foreground="#ff00ff")
        self.tree.tag_configure("alive", foreground="#00ff00")
        self.tree.pack(fill=tk.BOTH, expand=True)

    def start_scan(self, deep):
        if self.is_scanning: return
        self.is_scanning = True
        self.tree.delete(*self.tree.get_children())
        self.lbl_cnt.config(text="Avlanıyor...")
        threading.Thread(target=self.logic, args=(deep,), daemon=True).start()

    def logic(self, deep):
        base = ".".join(get_local_ip().split(".")[:3])
        found_devices = {}
        lock = threading.Lock()
        
        self.pup("Çoklu Vektör Taraması...")
        try:
            si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            subprocess.run(['ping', '127.0.0.1', '-n', '1'], startupinfo=si) 
            p = subprocess.run(['arp', '-a'], capture_output=True, startupinfo=si)
            out = p.stdout.decode('cp1254', errors='ignore')
            for l in out.splitlines():
                 if base in l:
                     parts = l.split()
                     if len(parts)>=2:
                        ip = parts[0]
                        if ip.startswith(base): found_devices[ip] = {"mac": parts[1], "source": "ARP"}
        except: pass

        def scanner_worker(ip):
            is_alive = False
            try:
                si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                res = subprocess.run(['ping', '-n', '1', '-w', '150', ip], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, startupinfo=si)
                if res.returncode == 0: is_alive = True
            except: pass

            if deep or not is_alive:
                for port in [445, 135, 62078, 80]:
                    try:
                        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        s.settimeout(0.3)
                        if s.connect_ex((ip, port)) == 0: is_alive = True; s.close(); break
                        s.close()
                    except: pass
            if is_alive:
                with lock:
                    if ip not in found_devices: found_devices[ip] = {"mac": "-", "source": "GHOST"}
        
        ths = []
        for i in range(1, 240):
            t = threading.Thread(target=scanner_worker, args=(f"{base}.{i}",)); t.start(); ths.append(t)
            if i % 50 == 0: time.sleep(0.1)
        
        for t in ths: t.join()
        
        final_list = []
        self.pup("Kimlikler Tespit Ediliyor...")
        sorted_ips = sorted(found_devices.keys(), key=lambda ip: int(ip.split('.')[-1]))
        for ip in sorted_ips:
            d = found_devices[ip]
            try: host = socket.gethostbyaddr(ip)[0]
            except: host = "-"
            status = "Gizli" if d['source'] == "GHOST" else "Aktif"
            brand = get_oui_vendor(d['mac'])
            final_list.append({"ip": ip, "mac": d['mac'], "hostname": host, "brand": brand, "ports": "-", "status": status})
        self.parent.after(0, lambda: self.upd(final_list))

    def pup(self, t): self.parent.after(0, lambda: self.stat.config(text=t))
    def upd(self, r):
        self.tree.delete(*self.tree.get_children())
        for x in r:
            tag = "ghost" if x['status'].startswith("Gizli") else "alive"
            self.tree.insert("", tk.END, values=(x['ip'], x['mac'], x['hostname'], x['brand'], x['ports'], x['status']), tags=(tag,))
        self.stat.config(text="Tamamlandı.")
        self.lbl_cnt.config(text=f"Cihazlar: {len(r)}")
        self.is_scanning=False

    def pscan(self):
        s = self.tree.selection()
        if not s: return
        ip = self.tree.item(s[0], "values")[0]
        threading.Thread(target=self.plogic, args=(ip, s[0]), daemon=True).start()

    def plogic(self, ip, i):
        p=[]
        for x in [80, 443, 21, 23, 3389, 445]:
            try:
                s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); s.settimeout(0.3)
                if s.connect_ex((ip, x))==0: p.append(str(x))
                s.close()
            except: pass
        res = ",".join(p) if p else "KAPALI"
        self.parent.after(0, lambda: self.tree.set(i, "ports", res))

    def save_results(self):
        try:
            with open("lan_scan_results.txt", "w", encoding="utf-8") as f:
                for item in self.tree.get_children():
                    vals = self.tree.item(item, "values")
                    f.write(f"{vals}\n")
            messagebox.showinfo("Kayıt", "Kaydedildi.")
        except: pass

class SpeedTestTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.testing = False
        self.init_ui()

    def init_ui(self):
        main = tk.Frame(self, bg=BG_COLOR); main.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        self.lbl_ping_t = tk.Label(main, text="PING", bg=BG_COLOR, fg="#888", font=("Consolas", 14))
        self.lbl_ping_t.grid(row=0, column=0, padx=20, pady=10)
        self.lbl_ping = tk.Label(main, text="-- ms", bg=BG_COLOR, fg="#00ffff", font=("Consolas", 32, "bold"))
        self.lbl_ping.grid(row=1, column=0, padx=20, pady=10)
        
        self.lbl_dl_t = tk.Label(main, text="İNDİRME (Download)", bg=BG_COLOR, fg="#888", font=("Consolas", 14))
        self.lbl_dl_t.grid(row=0, column=1, padx=20, pady=10)
        self.lbl_dl = tk.Label(main, text="-- Mbps", bg=BG_COLOR, fg="#00ff00", font=("Consolas", 32, "bold"))
        self.lbl_dl.grid(row=1, column=1, padx=20, pady=10)
        
        self.ind = ttk.Progressbar(main, orient="horizontal", length=400, mode="determinate")
        self.ind.grid(row=2, column=0, columnspan=2, pady=30)
        
        self.btn = tk.Button(main, text="TESTİ BAŞLAT", command=self.start_test, bg="#333", fg="white", font=("Arial", 14), width=15)
        self.btn.grid(row=3, column=0, columnspan=2, pady=10)
        self.status = tk.Label(main, text="", bg=BG_COLOR, fg="#aaa"); self.status.grid(row=4, column=0, columnspan=2)

    def start_test(self):
        if self.testing: return
        self.testing = True
        self.btn.config(state=tk.DISABLED); self.btn.config(bg="#111")
        self.lbl_ping.config(text="-- ms"); self.lbl_dl.config(text="-- Mbps")
        threading.Thread(target=self.logic, daemon=True).start()

    def logic(self):
        self.p_stat("Ping ölçülüyor...")
        ping_res = self.do_ping()
        self.parent.after(0, lambda: self.lbl_ping.config(text=f"{ping_res} ms"))
        self.ind['value'] = 30
        
        self.p_stat("İndirme hızı test ediliyor (10MB)...")
        try:
            url = "http://speedtest.tele2.net/10MB.zip"
            start = time.time()
            with urllib.request.urlopen(url) as u:
                data = u.read()
            end = time.time()
            size_mb = 10 * 8 
            dur = end - start
            speed = size_mb / dur
            self.parent.after(0, lambda: self.lbl_dl.config(text=f"{speed:.1f} Mbps"))
        except: 
             self.parent.after(0, lambda: self.lbl_dl.config(text="Hata"))
             
        self.ind['value'] = 100
        self.p_stat("Test Tamamlandı.")
        self.parent.after(0, lambda: self.btn.config(state=tk.NORMAL, bg="#333"))
        self.testing = False

    def do_ping(self):
        try:
            si = subprocess.STARTUPINFO(); si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            out = subprocess.run(['ping', '8.8.8.8', '-n', '4'], capture_output=True, startupinfo=si).stdout.decode('cp1254', errors='ignore')
            if "Average" in out: return out.strip().split("=")[-1].strip().replace("ms", "")
            if "Ortalama" in out: return out.strip().split("=")[-1].strip().replace("ms", "")
        except: pass
        return "Err"

    def p_stat(self, t): self.parent.after(0, lambda: self.status.config(text=t))

if __name__ == "__main__":
    app = tk.Tk()
    app.title("SÜPER AĞ YÖNETİCİSİ V18 - SORUN GİDERİCİ")
    app.geometry("1000x650")
    app.configure(bg=BG_COLOR)
    
    style = ttk.Style()
    style.theme_use('default')
    style.configure("TNotebook", background=BG_COLOR, borderwidth=0)
    style.configure("TNotebook.Tab", background="#222", foreground="white", padding=[10, 5])
    style.map("TNotebook.Tab", background=[("selected", "#005500")], foreground=[("selected", "#00ff00")])
    style.configure("TFrame", background=BG_COLOR)
    
    nb = ttk.Notebook(app)
    nb.pack(fill=tk.BOTH, expand=True)
    nb.add(WifiScannerTab(app), text="  [ WIFI & SİNYAL ]  ")
    nb.add(LanScannerTab(app), text="  [ LAN DEDEKTÖRÜ ]  ")
    nb.add(SpeedTestTab(app), text="  [ HIZ TESTİ ]  ")
    
    app.mainloop()
