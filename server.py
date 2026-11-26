#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Conversor DJI D-RTK 2 para RINEX (PPP-IBGE)
Servidor local e API de conversão usando RTKLIB (convbin.exe)
"""

import os
import sys
import time
import json
import glob
import re
import shutil
import subprocess
import zipfile
import threading
import webbrowser
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
from ibge_processor import process_ibge_ppp
import concurrent.futures

PORT = 8765
HOST = "127.0.0.1"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

def load_config() -> dict:
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_config(cfg: dict):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Erro ao salvar config.json: {e}")

def find_convbin():
    candidates = [
        os.path.join(BASE_DIR, "bin", "convbin.exe"),
        r"C:\Program Files (x86)\RTKLIB_2.4.3_b34\bin\convbin.exe",
        r"C:\Program Files\RTKLIB_2.4.3_b34\bin\convbin.exe",
        r"C:\RTKLIB\bin\convbin.exe",
        r"D:\RTKLIB\bin\convbin.exe",
        shutil.which("convbin.exe") or ""
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return os.path.normpath(c)
    return ""

def get_configured_convbin() -> str:
    cfg = load_config()
    configured = cfg.get("convbin_path", "").strip()
    if configured and os.path.isfile(configured):
        return os.path.normpath(configured)
    return find_convbin()

def validar_convbin(caminho: str) -> tuple[bool, str]:
    """Retorna (ok, mensagem)."""
    if not caminho or not os.path.isfile(caminho):
        return False, ("RTKLIB não encontrado. Baixe o convbin.exe em http://www.rtklib.com/ "
                       "e configure o caminho em ⚙️ Configurações.")
    if os.name == "nt" and not caminho.lower().endswith(".exe"):
        return False, "No Windows o arquivo deve ser convbin.exe."
    # smoke test: rodar sem args deve retornar uso (exit code != 0, mas sem crash)
    try:
        subprocess.run([caminho], capture_output=True, timeout=10)
        return True, "RTKLIB OK"
    except FileNotFoundError:
        return False, "Arquivo convbin.exe não é executável ou está corrompido."
    except Exception as e:
        return False, f"Falha ao testar RTKLIB: {e}"

def get_rtklib_status(caminho: str = None) -> dict:
    path = caminho if caminho is not None else get_configured_convbin()
    path = (path or "").strip()
    ok, msg = validar_convbin(path)
    versao = None
    if ok:
        m_path = re.search(r"RTKLIB[_\s-]?v?(\d+\.\d+[\.\w]*)", path, re.IGNORECASE)
        if m_path:
            versao = f"RTKLIB {m_path.group(1)}"
        else:
            versao = "RTKLIB 2.4.3"
    return {
        "ok": ok,
        "versao": versao,
        "mensagem": msg,
        "caminho": path
    }

def ask_directory_dialog():
    """Abre o diálogo nativo do Windows instantaneamente em um subprocesso para evitar conflitos de thread."""
    script = (
        "import tkinter as tk, tkinter.filedialog as fd; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); r.lift(); r.focus_force(); "
        "d = fd.askdirectory(parent=r, title='Selecione a pasta com os arquivos da base DJI'); "
        "r.destroy(); "
        "print(d or '')"
    )
    try:
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        return proc.stdout.strip()
    except Exception as e:
        print(f"Erro ao abrir diálogo: {e}")
        return ""

def ask_file_dialog():
    """Abre o diálogo nativo do Windows para selecionar o convbin.exe garantindo foco em primeiro plano."""
    init_dir = os.path.join(BASE_DIR, "bin")
    if not os.path.isdir(init_dir):
        for candidate in [
            r"C:\Program Files (x86)\RTKLIB_2.4.3_b34\bin",
            r"C:\Program Files (x86)\RTKLIB\bin",
            r"C:\RTKLIB\bin",
            os.path.expanduser("~\\Downloads")
        ]:
            if os.path.isdir(candidate):
                init_dir = candidate
                break

    # Método 1: Tkinter em subprocesso com parent explícito e topmost
    script = (
        "import os, tkinter as tk, tkinter.filedialog as fd; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); r.lift(); r.focus_force(); "
        f"f = fd.askopenfilename(parent=r, title='Selecione o executável convbin.exe do RTKLIB', "
        f"initialdir=r'{init_dir}', initialfile='convbin.exe', "
        "filetypes=[('Executáveis (*.exe)', '*.exe'), ('Todos os Arquivos (*.*)', '*.*')]); "
        "r.destroy(); "
        "print(f or '')"
    )
    try:
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120)
        res = proc.stdout.strip()
        if res and os.path.isfile(res):
            return os.path.normpath(res)
    except Exception as e:
        print(f"Tkinter file dialog: {e}")

    # Método 2: PowerShell OpenFileDialog nativo do Windows Forms (fallback confiável)
    escaped_init = init_dir.replace("\\", "\\\\")
    ps_script = (
        "[System.Reflection.Assembly]::LoadWithPartialName('System.windows.forms') | Out-Null; "
        "$f = New-Object System.Windows.Forms.OpenFileDialog; "
        "$f.Title = 'Selecione o executável convbin.exe do RTKLIB'; "
        "$f.Filter = 'Executáveis (*.exe)|*.exe|Todos os Arquivos (*.*)|*.*'; "
        "$f.FileName = 'convbin.exe'; "
        f"$f.InitialDirectory = '{escaped_init}'; "
        "$f.ShowHelp = $false; "
        "$top = New-Object System.Windows.Forms.Form; "
        "$top.TopMost = $true; "
        "if ($f.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $f.FileName } else { Write-Output '' }"
    )
    try:
        proc2 = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True, timeout=120)
        res2 = proc2.stdout.strip()
        if res2 and os.path.isfile(res2):
            return os.path.normpath(res2)
    except Exception as e:
        print(f"PowerShell file dialog: {e}")

    return ""

def parse_ibge_folder(folder_path):
    """Verifica e extrai resultados do IBGE-PPP se já existirem na pasta."""
    res_zip = os.path.join(folder_path, "RESULTADOS_IBGE_PPP.zip")
    res_dir = os.path.join(folder_path, "RESULTADOS_PPP")
    coords = {}
    pdf_path = None

    if os.path.isfile(res_zip):
        try:
            with zipfile.ZipFile(res_zip, "r") as z:
                for item in z.namelist():
                    if item.endswith(".pdf"):
                        pdf_path = os.path.join(res_dir, item)
                    elif item.endswith(".txt") and "LEIAME" not in item:
                        try:
                            txt_content = z.read(item).decode("utf-8")
                        except Exception:
                            txt_content = z.read(item).decode("latin1", errors="ignore")
                        for line in txt_content.splitlines():
                            parts = line.strip().split()
                            if len(parts) >= 2:
                                k = parts[0]
                                v = " ".join(parts[1:])
                                if k == "ORBITA":
                                    v = v.replace("ULTRA-RÃ PIDA", "ULTRA-RÁPIDA").replace("RÃ PIDA", "RÁPIDA")
                                coords[k] = v.strip()
                    elif item.endswith(".sum"):
                        try:
                            sum_content = z.read(item).decode("utf-8")
                        except Exception:
                            sum_content = z.read(item).decode("latin1", errors="ignore")
                        mx = re.search(r"X\s*\(m\)\s+([\d\.\-]+)\s+([\d\.\-]+)\s+([\d\.\-]+)", sum_content)
                        if mx:
                            coords["X"] = mx.group(1)
                            coords["SX"] = mx.group(3)
                        my = re.search(r"Y\s*\(m\)\s+([\d\.\-]+)\s+([\d\.\-]+)\s+([\d\.\-]+)", sum_content)
                        if my:
                            coords["Y"] = my.group(1)
                            coords["SY"] = my.group(3)
                        mz = re.search(r"Z\s*\(m\)\s+([\d\.\-]+)\s+([\d\.\-]+)\s+([\d\.\-]+)", sum_content)
                        if mz:
                            coords["Z"] = mz.group(1)
                            coords["SZ"] = mz.group(3)
                        m_ep = re.search(r"Numero de epocas processadas\s*:\s*(\d+)", sum_content)
                        if m_ep: coords["EPOCAS"] = m_ep.group(1)
                        m_sat = re.search(r"Numero de satelites processados\s*:\s*(\d+)", sum_content)
                        if m_sat: coords["SATELITES"] = m_sat.group(1)
                        m_obs = re.search(r"Numero de observacoes processadas\s*:\s*(\d+)", sum_content)
                        if m_obs: coords["OBSERVACOES"] = m_obs.group(1)
                        m_res_p = re.search(r"Residuos da pseudodistancia\s*\(m\)\s*:\s*([\d\.]+)", sum_content)
                        if m_res_p: coords["RES_PSEUDO"] = m_res_p.group(1)
                        m_res_f = re.search(r"Residuos da fase da portadora\s*\(cm\)\s*:\s*([\d\.]+)", sum_content)
                        if m_res_f: coords["RES_FASE"] = m_res_f.group(1)
                        m_elev = re.search(r"Angulo de Elevacao\s*\(graus\)\s*:\s*([\d\.]+)", sum_content)
                        if m_elev: coords["MASCARA"] = f"{int(float(m_elev.group(1)))}°"
                        m_arp = re.search(r"Distancia Marco->ARP\s*\(m\)\s*:\s*([\d\.]+)", sum_content)
                        if m_arp: coords["ALTANT_ARP"] = m_arp.group(1)
        except Exception:
            pass

    # Se não tiver lido tudo pelo zip, tentar ler diretamente dos arquivos descompactados
    if os.path.isdir(res_dir):
        if not coords.get("MASCARA"):
            sum_files = glob.glob(os.path.join(res_dir, "**", "*.sum"), recursive=True)
            if sum_files:
                try:
                    with open(sum_files[0], "r", errors="ignore") as f:
                        sc = f.read()
                        m_elev = re.search(r"Angulo de Elevacao\s*\(graus\)\s*:\s*([\d\.]+)", sc)
                        if m_elev: coords["MASCARA"] = f"{int(float(m_elev.group(1)))}°"
                        m_arp = re.search(r"Distancia Marco->ARP\s*\(m\)\s*:\s*([\d\.]+)", sc)
                        if m_arp: coords["ALTANT_ARP"] = m_arp.group(1)
                except Exception:
                    pass

    if not pdf_path and os.path.isdir(res_dir):
        for root, dirs, files in os.walk(res_dir):
            for f in files:
                if f.endswith(".pdf") and not pdf_path:
                    pdf_path = os.path.join(root, f)

    if coords:
        return {
            "coordinates": coords,
            "pdf_path": pdf_path,
            "results_folder": res_dir if os.path.isdir(res_dir) else folder_path
        }
    return None

def scan_dji_folder(folder_path):
    if not os.path.isdir(folder_path):
        return {"error": f"Pasta não encontrada: {folder_path}"}

    dat_files = glob.glob(os.path.join(folder_path, "*.DAT")) + glob.glob(os.path.join(folder_path, "*.dat"))
    dat_files = sorted(list(set(dat_files)))

    rtcm_files = []
    novatel_files = []
    other_files = []

    for f in dat_files:
        name = os.path.basename(f)
        size = os.path.getsize(f)
        if size == 0:
            continue
        try:
            with open(f, "rb") as fp:
                head = fp.read(32)
        except Exception:
            continue

        if head and head[0] == 0xD3:
            m = re.search(r"(\d{8}_\d{4}|\d{12})", name)
            ts = m.group(1) if m else str(int(os.path.getmtime(f)))
            rtcm_files.append({"name": name, "path": f, "size": size, "ts": ts})
        elif b"\xAA\x44\x12" in head:
            novatel_files.append({"name": name, "path": f, "size": size})
        else:
            other_files.append({"name": name, "path": f, "size": size})

    rtcm_files.sort(key=lambda x: (x["ts"], x["name"]))
    primary_source = "rtcm" if rtcm_files else ("novatel" if novatel_files else "none")

    existing_results = parse_ibge_folder(folder_path)

    return {
        "folder": folder_path,
        "rtcm_files": rtcm_files,
        "novatel_files": novatel_files,
        "other_files": other_files,
        "total_rtcm_size": sum(f["size"] for f in rtcm_files),
        "primary_source": primary_source,
        "existing_results": existing_results
    }

def convert_rtcm(folder_path, convbin_path, marker_name="BASE", marker_no="0001", observer="RESPONSÁVEL TÉCNICO", agency="EMPRESA DE ENGENHARIA", force_source=None):
    convbin = convbin_path or get_configured_convbin()
    ok, msg = validar_convbin(convbin)
    if not ok:
        raise RuntimeError(
            f"[ERRO] RTKLIB convbin não pôde ser executado.\n"
            f"→ {msg}\n"
            f"→ Caminho atual: {convbin or '(não configurado)'}\n"
            f"→ Instruções: https://github.com/dyeisonmlenek/dji-drtk2-rinex-ibge/blob/main/bin/README.md"
        )

    scan = scan_dji_folder(folder_path)
    if "error" in scan:
        raise ValueError(scan["error"])

    rtcm_files = scan["rtcm_files"]
    novatel_files = scan["novatel_files"]

    use_source = force_source
    if not use_source:
        if rtcm_files:
            use_source = "rtcm"
        elif novatel_files:
            use_source = "novatel"
        else:
            raise ValueError("Nenhum arquivo RTCM 3 ou NovAtel OEM7 (.DAT) foi detectado na pasta.")

    logs = []
    # Criar pasta temporária para conversão
    temp_dir = os.path.join(folder_path, "_temp_rinex_build")
    os.makedirs(temp_dir, exist_ok=True)

    temp_obs = os.path.join(temp_dir, "temp.obs")
    temp_nav = os.path.join(temp_dir, "temp.nav")
    temp_gnav = os.path.join(temp_dir, "temp.gnav")

    if use_source == "rtcm":
        logs.append(f"Iniciando processamento de {len(rtcm_files)} arquivos RTCM3...")
        temp_combined = os.path.join(temp_dir, "RTCM_COMBINED.DAT")
        logs.append("Unificando arquivos RTCM em fluxo contínuo...")
        with open(temp_combined, "wb") as outfile:
            for rf in rtcm_files:
                logs.append(f"  + Anexando {rf['name']} ({rf['size']:,} bytes)")
                with open(rf["path"], "rb") as infile:
                    shutil.copyfileobj(infile, outfile)

        logs.append(f"Arquivo unificado gerado: {os.path.getsize(temp_combined):,} bytes.")
        input_file = temp_combined
        conv_format = "rtcm3"
        files_used = [f["name"] for f in rtcm_files]
    else:
        novatel_sorted = sorted(novatel_files, key=lambda x: x["size"], reverse=True)
        primary_oem7 = novatel_sorted[0]
        logs.append(f"Fallback para Log Nativo OEM7 ativado: {primary_oem7['name']} ({primary_oem7['size']:,} bytes)")
        input_file = primary_oem7["path"]
        conv_format = "nov"
        files_used = [primary_oem7["name"]]

    logs.append(f"Executando RTKLIB convbin ({conv_format.upper()} -> RINEX 2.11)...")
    cmd = [
        convbin,
        "-v", "2.11",
        "-r", conv_format,
        "-od", "-os",
        "-hm", marker_name,
        "-hn", marker_no,
        "-ho", f"{observer}/{agency}",
        "-o", temp_obs,
        "-n", temp_nav,
        "-g", temp_gnav,
        input_file
    ]

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except FileNotFoundError:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise RuntimeError(
            f"[ERRO] RTKLIB convbin não pôde ser executado.\n"
            f"→ Verifique se o arquivo existe e não está bloqueado pelo Windows Defender.\n"
            f"→ Caminho atual: {convbin}\n"
            f"→ Instruções: https://github.com/dyeisonmlenek/dji-drtk2-rinex-ibge/blob/main/bin/README.md"
        )
    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise RuntimeError(
            f"[ERRO] RTKLIB convbin falhou durante a execução: {e}\n"
            f"→ Caminho atual: {convbin}\n"
            f"→ Instruções: https://github.com/dyeisonmlenek/dji-drtk2-rinex-ibge/blob/main/bin/README.md"
        )

    if proc.stderr:
        last_lines = [l for l in proc.stderr.splitlines() if l.strip()]
        if last_lines:
            logs.append(f"Status convbin: {last_lines[-1]}")

    if not os.path.isfile(temp_obs) or os.path.getsize(temp_obs) == 0:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise RuntimeError("Falha na geração do arquivo RINEX OBS pelo convbin.")

    logs.append(f"RINEX OBS gerado ({os.path.getsize(temp_obs):,} bytes). Analisando cabeçalho...")

    first_obs_time = None
    last_obs_time = None
    with open(temp_obs, "r", errors="ignore") as fp:
        for _ in range(60):
            line = fp.readline()
            if not line: break
            if "TIME OF FIRST OBS" in line:
                parts = line[:44].split()
                try:
                    first_obs_time = datetime(int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4]), int(float(parts[5])))
                except Exception:
                    pass
            elif "TIME OF LAST OBS" in line:
                parts = line[:44].split()
                try:
                    last_obs_time = datetime(int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4]), int(float(parts[5])))
                except Exception:
                    pass
            elif "END OF HEADER" in line:
                break

    if first_obs_time:
        doy = first_obs_time.timetuple().tm_yday
        yy = str(first_obs_time.year)[-2:]
        base_prefix = f"BASE{doy:03d}0"
        obs_name = f"{base_prefix}.{yy}o"
        nav_name = f"{base_prefix}.{yy}n"
        gnav_name = f"{base_prefix}.{yy}g"
        logs.append(f"Período: {first_obs_time} até {last_obs_time} (DOY: {doy}, Ano: 20{yy})")
    else:
        obs_name = "BASE_RTCM.26o"
        nav_name = "BASE_RTCM.26n"
        gnav_name = "BASE_RTCM.26g"

    # Salva APENAS o arquivo BASE_IBGE_PPP_RTCM_RINEX2.zip na pasta selecionada
    final_zip_name = "BASE_IBGE_PPP_RTCM_RINEX2.zip"
    final_zip_path = os.path.join(folder_path, final_zip_name)
    logs.append(f"Compactando pacote final: {final_zip_name}...")

    with zipfile.ZipFile(final_zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        if os.path.isfile(temp_obs):
            z.write(temp_obs, arcname=obs_name)
        if os.path.isfile(temp_nav) and os.path.getsize(temp_nav) > 0:
            z.write(temp_nav, arcname=nav_name)
        if os.path.isfile(temp_gnav) and os.path.getsize(temp_gnav) > 0:
            z.write(temp_gnav, arcname=gnav_name)

    logs.append("Limpando arquivos temporários...")
    shutil.rmtree(temp_dir, ignore_errors=True)
    logs.append(f"Sucesso! Arquivo gerado: {final_zip_path} ({os.path.getsize(final_zip_path):,} bytes)")

    return {
        "success": True,
        "zip_path": final_zip_path,
        "zip_name": final_zip_name,
        "zip_size": os.path.getsize(final_zip_path),
        "files_merged": files_used,
        "first_obs": str(first_obs_time) if first_obs_time else "N/A",
        "last_obs": str(last_obs_time) if last_obs_time else "N/A",
        "logs": logs
    }

_META_CACHE = {}

def get_single_tile(args):
    cur_x, cur_y, zoom = args
    import urllib.request, io
    from PIL import Image
    urls = [
        f"https://mt1.google.com/vt/lyrs=y&x={cur_x}&y={cur_y}&z={zoom}",
        f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{zoom}/{cur_y}/{cur_x}"
    ]
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=3.5) as r:
                return Image.open(io.BytesIO(r.read())).convert("RGB")
        except Exception:
            continue
    return Image.new("RGB", (256, 256), (35, 40, 50))

def generate_satellite_map_base64(lat, lon, marker_name="BASE", zoom=17):
    """Gera um mapa estático de satélite em alta resolução centrado nas coordenadas com mira geodésica."""
    cache_key = f"sat_{lat:.6f}_{lon:.6f}_{marker_name}_{zoom}"
    if cache_key in _META_CACHE:
        return _META_CACHE[cache_key]

    try:
        import math, io, base64
        from PIL import Image, ImageDraw, ImageFont

        lat_rad = math.radians(lat)
        n = 1 << zoom
        xtile_f = (lon + 180.0) / 360.0 * n
        ytile_f = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n

        x_center = int(xtile_f)
        y_center = int(ytile_f)

        tasks = [
            (x_center + dx, y_center + dy, zoom)
            for dy in (-1, 0, 1) for dx in (-1, 0, 1)
        ]

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
            tiles = list(ex.map(get_single_tile, tasks))

        full_img = Image.new("RGB", (3 * 256, 3 * 256))
        idx = 0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                full_img.paste(tiles[idx], ((dx + 1) * 256, (dy + 1) * 256))
                idx += 1

        px = int((xtile_f - (x_center - 1)) * 256)
        py = int((ytile_f - (y_center - 1)) * 256)

        crop_w, crop_h = 720, 260
        left = max(0, min(3 * 256 - crop_w, px - crop_w // 2))
        top = max(0, min(3 * 256 - crop_h, py - crop_h // 2))
        cropped = full_img.crop((left, top, left + crop_w, top + crop_h))

        draw = ImageDraw.Draw(cropped)
        cx = px - left
        cy = py - top

        # Fontes TTF para correta renderização de acentos (VÉRTICE) e nitidez
        font_badge = None
        font_scale = None
        font_north = None
        for fn in ["arialbd.ttf", "arial.ttf", "segoeuib.ttf", "segoeui.ttf", "calibrib.ttf", "calibri.ttf"]:
            try:
                font_badge = ImageFont.truetype(fn, 12)
                font_scale = ImageFont.truetype(fn, 10)
                font_north = ImageFont.truetype(fn, 12)
                break
            except Exception:
                continue
        if not font_badge:
            font_badge = ImageFont.load_default()
            font_scale = font_badge
            font_north = font_badge

        # Alvo Geodésico
        r1, r2 = 18, 9
        draw.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], outline="#facc15", width=3)
        draw.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline="#ef4444", width=2)
        draw.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill="#ef4444")

        # Mira
        draw.line([cx - 28, cy, cx - 6, cy], fill="#facc15", width=2)
        draw.line([cx + 6, cy, cx + 28, cy], fill="#facc15", width=2)
        draw.line([cx, cy - 28, cx, cy - 6], fill="#facc15", width=2)
        draw.line([cx, cy + 6, cx, cy + 28], fill="#facc15", width=2)

        # Rótulo do Vértice com acentuação correta
        badge_label = "VÉRTICE" if font_badge != ImageFont.load_default() else "VERTICE"
        badge_text = f" {badge_label}: {marker_name} "
        try:
            bbox = draw.textbbox((0, 0), badge_text, font=font_badge)
            bw = (bbox[2] - bbox[0]) + 10
            bh = (bbox[3] - bbox[1]) + 8
        except Exception:
            bw = 125
            bh = 18

        bx1 = cx + 14
        by1 = cy - bh // 2
        draw.rectangle([bx1, by1, bx1 + bw, by1 + bh], fill="#0f172a", outline="#facc15", width=1)
        draw.text((bx1 + 5, by1 + 3), badge_text, fill="#ffffff", font=font_badge)

        # Seta do Norte
        nx, ny = crop_w - 45, 42
        draw.polygon([(nx, ny - 13), (nx - 8, ny + 7), (nx, ny + 3)], fill="#ef4444")
        draw.polygon([(nx, ny - 13), (nx + 8, ny + 7), (nx, ny + 3)], fill="#ffffff")
        draw.text((nx - 5, ny - 26), "N", fill="#ffffff", font=font_north)

        # Escala gráfica calibrada com fundo protetor para alto contraste
        scale_w = 70
        sx = 32
        sy = crop_h - 26
        draw.rectangle([sx - 6, sy - 11, sx + scale_w + 10, sy + 10], fill="#0f172a", outline="#334155")
        draw.text((sx + 2, sy - 10), "0    25m   50m", fill="#ffffff", font=font_scale)
        draw.rectangle([sx, sy + 2, sx + scale_w, sy + 6], fill="#ffffff", outline="#000000")
        draw.rectangle([sx, sy + 2, sx + scale_w // 2, sy + 6], fill="#000000")

        buf = io.BytesIO()
        cropped.save(buf, format="JPEG", quality=88)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        data_url = f"data:image/jpeg;base64,{b64}"
        _META_CACHE[cache_key] = data_url
        return data_url
    except Exception as e:
        print(f"Erro ao gerar mapa de satélite: {e}")
        return ""

def generate_qrcode_base64(lat, lon):
    """Gera um QR Code com link direto de navegação no Google Maps."""
    try:
        import qrcode, io, base64
        url = f"https://www.google.com/maps?q={lat},{lon}"
        qr = qrcode.QRCode(box_size=5, border=1)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    except Exception as e:
        print(f"Erro ao gerar QR Code: {e}")
        return ""

def reverse_geocode(lat, lon):
    """Determina Município, UF e Bairro a partir das coordenadas geográficas."""
    try:
        import urllib.request, json
        url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=14&addressdetails=1"
        req = urllib.request.Request(url, headers={"User-Agent": "AeropixelDjiConverter/1.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            addr = data.get("address", {})
            town = addr.get("town") or addr.get("city") or addr.get("municipality") or addr.get("village") or "Tijucas do Sul"
            state = addr.get("state") or "Paraná"
            state_code = addr.get("ISO3166-2-lvl4", "").replace("BR-", "") or "PR"
            bairro = addr.get("suburb") or addr.get("hamlet") or addr.get("neighbourhood") or ""
            return {
                "municipio": town,
                "uf": state_code,
                "estado": state,
                "bairro": bairro,
                "formatted": f"{town} / {state_code}",
                "postcode": addr.get("postcode", "")
            }
    except Exception as e:
        print(f"Erro ao geocodificar: {e}")
        return {
            "municipio": "Tijucas do Sul",
            "uf": "PR",
            "estado": "Paraná",
            "bairro": "",
            "formatted": "Tijucas do Sul / PR",
            "postcode": "83190-000"
        }

class RequestHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            html_path = os.path.join(BASE_DIR, "index.html")
            if os.path.isfile(html_path):
                with open(html_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_error(404, "index.html não encontrado")

        elif path == "/api/status":
            convbin = get_configured_convbin()
            st = get_rtklib_status(convbin)
            self.send_json({
                "status": "online",
                "convbin_path": convbin,
                "convbin_found": st["ok"],
                "rtklib": st
            })

        elif path == "/api/rtklib/status":
            qs = parse_qs(parsed.query)
            target_path = qs.get("path", [None])[0]
            st = get_rtklib_status(target_path)
            self.send_json(st)

        elif path == "/api/config":
            cfg = load_config()
            convbin = cfg.get("convbin_path", "")
            sug = os.path.join(BASE_DIR, "bin", "convbin.exe")
            st = get_rtklib_status(convbin if convbin else None)
            self.send_json({
                "convbin_path": convbin,
                "suggested_path": sug,
                "status": st
            })

        elif path == "/api/download":
            qs = parse_qs(parsed.query)
            file_path = qs.get("path", [""])[0]
            if file_path and os.path.isfile(file_path):
                filename = os.path.basename(file_path)
                size = os.path.getsize(file_path)
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(file_path, "rb") as f:
                    shutil.copyfileobj(f, self.wfile)
            else:
                self.send_error(404, "Arquivo não encontrado")

        elif path == "/api/monografia-meta":
            qs = parse_qs(parsed.query)
            try:
                lat = float(qs.get("lat", [0])[0])
                lon = float(qs.get("lon", [0])[0])
                marker = qs.get("marker", ["BASE"])[0]

                geo_data = reverse_geocode(lat, lon) if (lat != 0 and lon != 0) else {}
                sat_map = generate_satellite_map_base64(lat, lon, marker) if (lat != 0 and lon != 0) else ""
                qr_code = generate_qrcode_base64(lat, lon) if (lat != 0 and lon != 0) else ""

                self.send_json({
                    "success": True,
                    "geo": geo_data,
                    "satellite_map": sat_map,
                    "qrcode": qr_code,
                    "maps_url": f"https://www.google.com/maps?q={lat},{lon}"
                })
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)

        else:
            self.send_error(404, "Não encontrado")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length) if content_length > 0 else b"{}"
        try:
            body = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception:
            body = {}

        if path == "/api/select-folder":
            folder = ask_directory_dialog()
            if folder:
                folder = os.path.normpath(folder)
                scan_res = scan_dji_folder(folder)
                self.send_json({"folder": folder, "scan": scan_res})
            else:
                self.send_json({"folder": "", "scan": None})

        elif path == "/api/select-convbin":
            chosen = ask_file_dialog()
            if chosen:
                chosen = os.path.normpath(chosen)
                cfg = load_config()
                cfg["convbin_path"] = chosen
                save_config(cfg)
                st = get_rtklib_status(chosen)
                self.send_json({"path": chosen, "status": st})
            else:
                self.send_json({"path": "", "status": get_rtklib_status()})

        elif path == "/api/config":
            convbin_path = body.get("convbin_path", "").strip()
            cfg = load_config()
            cfg["convbin_path"] = convbin_path
            save_config(cfg)
            st = get_rtklib_status(convbin_path if convbin_path else None)
            self.send_json({
                "success": True,
                "convbin_path": convbin_path,
                "status": st
            })

        elif path == "/api/scan-folder":
            folder = body.get("folder", "").strip()
            if not folder or not os.path.isdir(folder):
                self.send_json({"error": "Caminho de pasta inválido ou inacessível."}, status=400)
                return
            folder = os.path.normpath(folder)
            scan_res = scan_dji_folder(folder)
            self.send_json(scan_res)

        elif path == "/api/convert":
            folder = body.get("folder", "").strip()
            convbin_path = body.get("convbin_path", "").strip() or get_configured_convbin()
            marker_name = body.get("marker_name", "BASE").strip() or "BASE"
            marker_no = body.get("marker_no", "0001").strip() or "0001"
            observer = body.get("observer", "RESPONSÁVEL TÉCNICO").strip() or "RESPONSÁVEL TÉCNICO"
            agency = body.get("agency", "EMPRESA DE ENGENHARIA").strip() or "EMPRESA DE ENGENHARIA"
            force_source = body.get("force_source")

            if not folder or not os.path.isdir(folder):
                self.send_json({"error": "Pasta não selecionada ou inexistente."}, status=400)
                return

            ok, msg = validar_convbin(convbin_path)
            if not ok:
                friendly_err = (
                    f"[ERRO] RTKLIB convbin não pôde ser executado.\n"
                    f"→ {msg}\n"
                    f"→ Caminho atual: {convbin_path or '(não configurado)'}\n"
                    f"→ Instruções: https://github.com/dyeisonmlenek/dji-drtk2-rinex-ibge/blob/main/bin/README.md"
                )
                self.send_json({"error": friendly_err}, status=400)
                return

            try:
                result = convert_rtcm(
                    folder_path=folder,
                    convbin_path=convbin_path,
                    marker_name=marker_name,
                    marker_no=marker_no,
                    observer=observer,
                    agency=agency,
                    force_source=force_source
                )
                self.send_json(result)
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)

        elif path == "/api/save-monografia":
            folder = body.get("folder", "").strip()
            filename = body.get("filename", "MONOGRAFIA_MARCO_BASE.html").strip() or "MONOGRAFIA_MARCO_BASE.html"
            html_content = body.get("html", "")
            if not folder or not os.path.isdir(folder):
                self.send_json({"error": "Pasta de destino inválida ou inexistente."}, status=400)
                return
            try:
                save_path = os.path.join(folder, filename)
                with open(save_path, "w", encoding="utf-8") as f:
                    f.write(html_content)
                self.send_json({"success": True, "path": save_path, "filename": filename})
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)

        elif path == "/api/open-folder":
            folder = body.get("folder", "").strip()
            if folder and os.path.isdir(folder):
                try:
                    os.startfile(folder)
                    self.send_json({"opened": True})
                except Exception as e:
                    self.send_json({"error": str(e)}, status=500)
            else:
                self.send_json({"error": "Pasta não encontrada."}, status=400)

        elif path == "/api/open-file":
            file_path = body.get("path", "").strip()
            if file_path and os.path.exists(file_path):
                try:
                    os.startfile(file_path)
                    self.send_json({"opened": True})
                except Exception as e:
                    self.send_json({"error": str(e)}, status=500)
            else:
                self.send_json({"error": "Arquivo não encontrado."}, status=400)

        elif path == "/api/process-ibge":
            folder = body.get("folder", "").strip()
            zip_path = body.get("zip_path", "").strip()
            if not zip_path and folder:
                zip_path = os.path.join(folder, "BASE_IBGE_PPP_RTCM_RINEX2.zip")

            antenna_type = body.get("antenna_type", "Nao alterar RINEX").strip() or "Nao alterar RINEX"
            antenna_height = body.get("antenna_height", "1.819").strip() or "1.819"
            alter_height = bool(body.get("alter_height", True))
            email = body.get("email", "").strip() or ""

            if not email or "@" not in email:
                self.send_json({"error": "O IBGE-PPP exige obrigatoriamente um e-mail válido para realizar o processamento. Por favor, preencha seu e-mail no campo correspondente."}, status=400)
                return

            if not zip_path or not os.path.isfile(zip_path):
                self.send_json({"error": f"Arquivo ZIP não encontrado: {zip_path}"}, status=400)
                return

            logs = []
            def log_collector(msg):
                logs.append(msg)

            try:
                result = process_ibge_ppp(
                    zip_path=zip_path,
                    output_dir=folder,
                    antenna_type=antenna_type,
                    antenna_height=antenna_height,
                    alter_height=alter_height,
                    email=email,
                    headless=True,
                    log_callback=log_collector
                )
                result["logs"] = logs
                self.send_json(result)
            except Exception as e:
                self.send_json({"error": str(e), "logs": logs}, status=500)

        else:
            self.send_error(404, "Endpoint não encontrado")

    def log_message(self, format, *args):
        now = datetime.now().strftime("%H:%M:%S")
        sys.stdout.write(f"  [{now}] {args[0]} -> Código {args[1]}\n")
        sys.stdout.flush()

def run_server():
    url = f"http://{HOST}:{PORT}/"
    
    # Verifica se já existe uma instância do servidor ativa
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://{HOST}:{PORT}/api/status", timeout=0.6):
            print("======================================================================")
            print("  CONVERSOR DJI D-RTK 2 -> RINEX / IBGE-PPP & MONOGRAFIA")
            print("======================================================================")
            print(f"  [i] O servidor já estava ativo e rodando na porta {PORT}!")
            print(f"  [✓] Abrindo seu navegador em: {url}")
            print("======================================================================")
            webbrowser.open(url)
            return
    except Exception:
        pass

    try:
        server = ThreadingHTTPServer((HOST, PORT), RequestHandler)
    except Exception as e:
        print(f"Erro ao iniciar servidor na porta {PORT}: {e}")
        return

    print("======================================================================")
    print("  CONVERSOR DJI D-RTK 2 -> RINEX (PPP-IBGE) & MONOGRAFIA")
    print("======================================================================")
    print(f"  [✓] Servidor HTTP local INICIADO com sucesso!")
    print(f"  [✓] Endereço da interface: {url}")
    print(f"")
    st = get_rtklib_status()
    if st["ok"]:
        print(f"  [✓] RTKLIB convbin: OK ({st.get('versao') or '2.4.3'}) -> {st.get('caminho')}")
    else:
        print(f"  [!] AVISO: RTKLIB convbin.exe não configurado ou ausente.")
        print(f"      {st.get('mensagem')}")
        print(f"      Instruções: bin/README.md  |  Download: http://www.rtklib.com/")
    print(f"")
    print(f"  [!] ATENÇÃO: MANTENHA ESTA JANELA ABERTA!")
    print(f"      (Ela é o motor que processa os arquivos e dados em segundo plano)")
    print(f"")
    print(f"  -> Abrindo a interface no seu navegador padrão...")
    print(f"  -> Se o navegador não abrir sozinho, clique no link ou acesse:")
    print(f"     {url}")
    print("======================================================================")
    print("  [Aguardando ações no navegador...]:")
    
    def open_browser():
        time.sleep(0.6)
        try:
            webbrowser.open(url)
        except Exception:
            pass
        if sys.platform == "win32":
            try:
                os.system(f'start "" "{url}"')
            except Exception:
                pass

    threading.Thread(target=open_browser, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado pelo usuário.")
        server.server_close()

if __name__ == "__main__":
    run_server()

