import os
import time
import zipfile
import re
import urllib.parse
from playwright.sync_api import sync_playwright

IBGE_URL = "https://www.ibge.gov.br/geociencias/informacoes-sobre-posicionamento-geodesico/servicos-para-posicionamento-geodesico/16334-servico-online-para-pos-processamento-de-dados-gnss-ibge-ppp.html?=&t=processar-os-dados"

def process_ibge_ppp(
    zip_path,
    output_dir,
    antenna_type="Nao alterar RINEX",
    antenna_height="1.819",
    alter_height=True,
    email="",
    headless=True,
    log_callback=None
):
    def log(msg):
        print(f"[IBGE-PPP] {msg}")
        if log_callback:
            try: log_callback(msg)
            except Exception: pass

    if not os.path.isfile(zip_path):
        raise FileNotFoundError(f"Arquivo RINEX ZIP não encontrado: {zip_path}")

    # Validação e sanitização rigorosa dos parâmetros
    email = str(email).strip()
    if not email or "@" not in email:
        raise ValueError("O IBGE-PPP exige obrigatoriamente um e-mail válido para realizar o processamento. Por favor informe seu e-mail no campo correspondente.")

    antenna_height = str(antenna_height).replace(',', '.').strip()
    try:
        float(antenna_height)
    except ValueError:
        antenna_height = "1.819"

    antenna_type = str(antenna_type).strip() or "Nao alterar RINEX"

    os.makedirs(output_dir, exist_ok=True)
    log("Iniciando motor de automação em segundo plano para o IBGE-PPP...")

    with sync_playwright() as p:
        # Executar com Chrome real em modo off-screen para evitar acionar
        # desafios de bot (Cloudflare Turnstile) e ao mesmo tempo NÃO abrir janela na frente do usuário
        chrome_args = [
            "--window-position=-2400,-2400",
            "--window-size=1024,768",
            "--disable-blink-features=AutomationControlled"
        ]
        try:
            browser = p.chromium.launch(channel="chrome", headless=False, args=chrome_args)
        except Exception:
            browser = p.chromium.launch(headless=False, args=chrome_args)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()

        log("Acessando página do IBGE-PPP...")
        page.goto(IBGE_URL, wait_until="domcontentloaded", timeout=60000)

        log("Preenchendo formulário do IBGE-PPP...")
        page.wait_for_selector("#pppForm", timeout=15000)
        
        # 1. Modo: Estático
        page.check("#processo1")
        log("  • Modo: Estático")

        # 2. Arquivo RINEX
        page.set_input_files("input[name='arquivo']", zip_path)
        log(f"  • Arquivo anexado: {os.path.basename(zip_path)}")

        # 3. Tipo de Antena
        page.wait_for_function("document.querySelectorAll('#antenasPPP option').length > 1")
        page.select_option("#antenasPPP", antenna_type)
        log(f"  • Antena: {antenna_type}")

        # 4. Altura da antena
        page.fill("input[name='hant']", str(antenna_height))
        log(f"  • Altura da antena: {antenna_height} m")

        # 5. Checkbox altura
        if alter_height:
            page.check("input[name='ant_sim']")
            log("  • Checkbox de alteração de altura marcada")

        # 6. E-mail
        page.fill("input[name='email']", email)
        log(f"  • E-mail: {email}")

        # 7. Termos de uso
        page.check("input[name='dlib']")
        log("  • Termos de uso aceitos")

        # Submeter formulário
        log("Enviando dados para processamento no servidor do IBGE...")
        page.click("input[type='submit']")

        log("Aguardando cálculo do PPP pelo IBGE (tempo estimado: 25 a 50 segundos)...")
        start_t = time.time()
        result_frame = None

        for _ in range(90):  # até 3 minutos
            time.sleep(2)
            frame = page.frame(name="iframe_resultado") or page.frame_by_url(lambda u: "ppp" in u.lower())
            if frame:
                content = frame.content()
                if "Download dos resultados" in content or "download.php" in content:
                    result_frame = frame
                    elapsed = time.time() - start_t
                    log(f"Cálculo concluído pelo IBGE em {elapsed:.1f} segundos!")
                    break
                elif "E-mail não foi informado" in content or "preencha o campo e-mail" in content.lower():
                    browser.close()
                    raise ValueError("O IBGE rejeitou o envio: O e-mail não foi informado ou é inválido. Por favor preencha um e-mail válido.")
                elif "Erro" in content or "invalido" in content.lower():
                    clean_msg = re.sub(r'<[^>]+>', ' ', content)
                    clean_msg = ' '.join(clean_msg.split())
                    log(f"Alerta do IBGE: {clean_msg[:300]}")
                    browser.close()
                    raise ValueError(f"Alerta retornado pelo IBGE: {clean_msg[:300]}")
                elif "Just a moment" in content or "challenges.cloudflare" in content:
                    log("Aviso: Verificação de segurança Cloudflare Turnstile ativa no servidor do IBGE...")

        if not result_frame:
            browser.close()
            raise TimeoutError("Tempo limite excedido aguardando o processamento do IBGE-PPP.")

        # Extrair link de download
        frame_content = result_frame.content()
        match = re.search(r"window\.open\('([^']+)'", frame_content)
        download_url = match.group(1) if match else None

        if not download_url:
            a_elem = result_frame.query_selector("a[href*='download'], a[href*='zip']")
            download_url = a_elem.get_attribute("href") if a_elem else None

        if not download_url:
            browser.close()
            raise RuntimeError("Não foi possível localizar o link de download na resposta do IBGE.")

        # Garantir URL absoluta para download
        download_url = urllib.parse.urljoin("https://www.ibge.gov.br/ppp/", download_url)
        log(f"Link de download localizado: {download_url}")
        log("Baixando pacote de resultados oficial do IBGE...")

        dest_zip = os.path.join(output_dir, "RESULTADOS_IBGE_PPP.zip")
        with page.expect_download() as dl_info:
            try:
                page.goto(download_url)
            except Exception as e:
                if "Download is starting" not in str(e):
                    raise e
        
        dl = dl_info.value
        dl.save_as(dest_zip)
        log(f"Pacote de resultados salvo em: {dest_zip} ({os.path.getsize(dest_zip):,} bytes)")

        browser.close()

    # Extrair e analisar coordenadas do arquivo .txt e .sum
    coords = {}
    extracted_pdf = None
    results_subfolder = os.path.join(output_dir, "RESULTADOS_PPP")
    os.makedirs(results_subfolder, exist_ok=True)

    with zipfile.ZipFile(dest_zip, "r") as z:
        z.extractall(results_subfolder)
        for item in z.namelist():
            if item.endswith(".pdf"):
                extracted_pdf = os.path.join(results_subfolder, item)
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
                # Extrair X, Y, Z SIRGAS2000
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

    log(f"Resultados descompactados em: {results_subfolder}")
    if "LAT" in coords:
        log(f"Coordenadas SIRGAS2000:")
        log(f"  • Latitude:  {coords.get('LAT')} (±{coords.get('SLAT')})")
        log(f"  • Longitude: {coords.get('LON')} (±{coords.get('SLON')})")
        log(f"  • UTM N:     {coords.get('UTMN')}")
        log(f"  • UTM E:     {coords.get('UTME')} (MC: {coords.get('MC')})")
        log(f"  • Alt. Ort.: {coords.get('HNOR')} (±{coords.get('INCERT')})")

    return {
        "success": True,
        "zip_path": dest_zip,
        "results_folder": results_subfolder,
        "pdf_path": extracted_pdf,
        "coordinates": coords
    }
