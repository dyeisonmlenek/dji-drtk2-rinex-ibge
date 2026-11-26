<p align="center">
  <img src="assets/aeropixel-logo.png" alt="Aeropixel Engenharia" width="220" />
</p>

# 🛰️ DJI D-RTK 2 ➔ RINEX & Automação IBGE-PPP

<p align="center">
  <strong>Toolkit Geodésico Open-Source para Conversão de Dados Brutos DJI (.DAT), Pós-Processamento Automático no IBGE-PPP e Emissão Instantânea de Monografia A4 (SIRGAS2000).</strong>
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" /></a>
  <a href="https://playwright.dev/"><img src="https://img.shields.io/badge/Playwright-Automated_PPP-2EAD33?style=for-the-badge&logo=playwright&logoColor=white" alt="Playwright" /></a>
  <a href="http://www.rtklib.com/"><img src="https://img.shields.io/badge/Motor-RTKLIB_convbin-FF6F00?style=for-the-badge" alt="RTKLIB" /></a>
  <a href="https://www.ibge.gov.br/"><img src="https://img.shields.io/badge/Referencial-SIRGAS2000-005696?style=for-the-badge" alt="SIRGAS2000" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge&logo=opensourceinitiative&logoColor=white" alt="MIT License" /></a>
</p>

---

<p align="center">
  <img src="assets/demo.gif" alt="Demonstração do Fluxo Completo: DJI D-RTK 2 para IBGE-PPP e Monografia A4" width="760" style="border-radius: 12px; box-shadow: 0 8px 30px rgba(0,0,0,0.4); border: 1px solid #334155;" />
</p>

---

## 🎯 O Que é o Projeto & Qual Problema Ele Resolve

As estações GNSS de alta precisão **DJI D-RTK 2** (utilizadas em drones como Matrice 300/350 RTK, Phantom 4 RTK e na linha DJI Agras) registram suas observações de satélite em arquivos brutos proprietários `.DAT`, divididos em múltiplos fragmentos horários (`RTK041.DAT`, `RTK042.DAT`, `RTK627.DAT`, etc.).

### ⚠️ O Desafio Tradicional:
1. Os dados brutos não são compatíveis diretamente com o serviço **IBGE-PPP** nem com softwares de topografia comuns.
2. O usuário precisava unir manualmente os pacotes RTCM3/NovAtel OEM7, rodar conversores de linha de comando (`convbin`), renomear observáveis e compactar em ZIP.
3. No portal do IBGE-PPP, era necessário configurar tipo de antena, altura do marco, modo estático e e-mail.
4. Após o cálculo, era necessário copiar manualmente as coordenadas, calcular convergência meridiana, buscar imagens aéreas e preencher documentos de Monografia no Word ou AutoCAD.

### 💡 A Solução Definitiva:
Este conversor automatiza todo esse fluxo em **1 único clique**:
- **Unifica automaticamente** os arquivos horários do cartão de memória em um fluxo temporal contínuo sem perda de ciclos de satélite.
- **Converte para RINEX 2.11** usando o motor RTKLIB (instalação externa, ~2 min).
- **Submete e processa no IBGE-PPP** em segundo plano, baixando o relatório oficial e o `.zip` do IBGE.
- **Gera instantaneamente a Monografia A4** com mapa de satélite, mira geodésica, fotos do marco, itinerário responsivo e QR Code para navegação no Google Maps.

---

## 🔄 Fluxo de Processamento

```mermaid
flowchart TD
    A["📁 Cartão SD da Base DJI (.DAT)"] --> B["⚙️ Fusão Temporal de Pacotes RTCM3 / OEM7"]
    B --> C["🛰️ Conversão RINEX 2.11 (RTKLIB convbin)"]
    C --> D["📦 Pacote BASE_IBGE_PPP_RTCM_RINEX2.zip"]
    D --> E["🏛️ Processamento Automático no IBGE-PPP"]
    E --> F["📍 Coordenadas Referenciadas ao SIRGAS2000 (Época 2000.4)"]
    F --> G["🗺️ Monografia A4 Editável"]
    F --> H["🌍 Link/QR-Code para visualização Google Maps"]
    F --> I["📋 Cópia Rápida de Coordenadas (UTM / Dec / GMS)"]
```

---

## ✨ Principais Funcionalidades

| Recurso | Descrição |
| :--- | :--- |
| **⚡ Fusão Automática de `.DAT`** | Concatena arquivos horários de rastreio mantendo cabeçalhos e coerência de fase sem intervenção manual. |
| **🛰️ Multi-Constelação** | Suporte completo às constelações **GPS** e **GLONASS**. |
| **🏛️ Automação Completa IBGE-PPP** | Envio automatizado em segundo plano, monitoramento de status e extração direta dos relatórios (`.sum`, `.txt`, `.pdf`). |
| **📄 Monografia A4 Profissional** | Layout executivo pronto para impressão em PDF. |
| **🛰️ Croqui Cartográfico de Satélite** | Geração automática de imagem de satélite em alta resolução com **mira geodésica**, orientação para o Norte e escala gráfica calibrada. |
| **📷 Molduras Fotográficas Integradas** | Detecção automática ou upload de fotos da *Ocupação do Vértice* e do *Marco Materializado*. |
| **🧭 Itinerário Dinâmico** | Campo de descrição de acesso ao marco autoexpansível e responsivo para qualquer extensão de texto. |
| **📱 QR Code para Navegação** | Gera código QR que abre o ponto exato do marco diretamente no aplicativo do Google Maps no celular. |
| **🔒 100% Local e Privado** | Os dados nunca saem do seu computador (exceto no envio ao PPP-IBGE). Os dados do profissional são armazenados apenas no seu navegador (`localStorage`). |

---

⚠️ Aviso: Esta ferramenta é um projeto de código aberto independente e não possui vínculo institucional com o IBGE. O serviço IBGE-PPP é utilizado conforme seus termos de uso públicos. Os resultados devem ser revisados e validados pelo responsável técnico credenciado.

---

## 📐 Conformidade Técnica e Geodésica

Todos os cálculos e relatórios gerados seguem rigorosamente as convenções geodésicas nacionais:
- **Referencial Geodésico:** SIRGAS2000 (Sistema de Referência Geocêntrico para as Américas, Época 2000.4).
- **Projeção Cartográfica:** Universal Transversa de Mercator (UTM) com cálculo dinâmico de Fuso e Meridiano Central (MC).
- **Altimetria:** Altitude Normal ($H^N$) com Datum Vertical Imbituba/SC e interpolação pelo modelo geoidal **hgeoHNOR2020** do IBGE.
- **Normas Atendidas:** ABNT NBR 14166 (Rede de Referência Cadastral Municipal) e Manuais Técnicos de Posicionamento Georreferenciado do INCRA.

---

## 🛠️ Instalação e Pré-requisitos

### Pré-requisitos:
1. **Windows 10 ou 11 (64-bit)**.
2. **Python 3.10+** instalado ([download em python.org](https://www.python.org/downloads/)).  
   *(Certifique-se de marcar a opção **"Add Python to PATH"** durante a instalação)*.
3. **Navegador Google Chrome** instalado.

### Instalação Rápida:

1. Clone ou baixe este repositório:
```bash
git clone https://github.com/dyeisonmlenek/dji-drtk2-rinex-ibge.git
cd dji-drtk2-rinex-ibge
```

2. Baixe o RTKLIB em [http://www.rtklib.com/](http://www.rtklib.com/) e coloque o
   `convbin.exe` na pasta `bin/` (ou configure o caminho em ⚙️ Configurações).

3. Instale as dependências Python:
```bash
pip install -r requirements.txt
playwright install chromium
```

---

## 🚀 Como Utilizar

### 1. Iniciar o Conversor
Dê um duplo clique no arquivo **`iniciar_conversor.bat`** (ou execute `python server.py` no terminal).  
A interface será aberta automaticamente no seu navegador padrão em:
```
http://127.0.0.1:8765/
```

### 2. Configurar o Perfil do Profissional (Opcional)
No canto superior direito, clique em **⚙️ Configurações** e cadastre seus dados técnicos:
- Nome do Responsável Técnico
- Título Profissional (ex.: Engenheiro(a) Agrimensor(a))
- Registro Profissional (CREA / CAU)
- Código Credenciado INCRA
- Empresa de Engenharia / Agência
- E-mail para notificação do IBGE

> 🔒 *Estes dados ficam armazenados exclusivamente no seu próprio navegador (`localStorage`) e nunca são enviados para a internet.*

### 3. Processar em 1 Clique
1. Clique em **Procurar...** e selecione a pasta que contém os arquivos brutos `.DAT` da base DJI D-RTK 2.
2. O sistema detectará automaticamente os arquivos, a constelação e a duração do rastreio.
3. Clique em **🛰️ PROCESSAR NO IBGE-PPP E SALVAR RESULTADOS NA PASTA**.
4. Acompanhe o log em tempo real. Em cerca de 30 a 50 segundos, os arquivos do PPP-IBGE serão salvos na pasta e o quadro de coordenadas será exibido.

### 4. Gerar a Monografia A4
1. Clique em **📄 Gerar Monografia do Marco (A4)**.
2. A monografia será aberta com todas as coordenadas, croqui de satélite e fotos preenchidos.
3. Se desejar, complemente o itinerário de acesso ou selecione fotos do marco pelo botão de upload.
4. Clique em **🖨️ Imprimir / Salvar PDF (A4)** para gerar o PDF.

---

## 📁 Estrutura do Repositório

```
dji-drtk2-rinex-ibge/
├── assets/                  # Logotipos, ícones e animação demo.gif
│   ├── aeropixel-logo.png
│   ├── icon-aeropixel.png
│   └── demo.gif
├── bin/                     # Coloque o convbin.exe do RTKLIB aqui (NÃO incluído)
│   └── README.md            # Instruções de instalação do RTKLIB
├── ibge_processor.py        # Motor de automação e comunicação com IBGE-PPP
├── index.html               # Aplicação Web (Interface + Gerador de Monografia A4)
├── iniciar_conversor.bat    # Inicializador executável para Windows
├── requirements.txt         # Dependências Python (Pillow, qrcode, playwright, requests)
├── server.py                # Backend local em Python (API REST + Servidor HTTP)
├── LICENSE                  # Licença MIT
└── README.md                # Documentação técnica completa
```

---

## 📚 Dependências e Créditos

| Componente | Licença | Papel |
| :--- | :--- | :--- |
| **RTKLIB** ([rtklib.com](http://www.rtklib.com/), © Tomoji Takasu) | GPL-2.0 | Conversão binário→RINEX (`convbin`). **Instalação externa, não distribuído aqui.** |
| **Playwright** | Apache-2.0 | Automação da submissão ao IBGE-PPP |
| **Pillow** | HPND | Composição do croqui e monografia |
| **qrcode** | BSD | QR Code de navegação |
| **IBGE-PPP** | Serviço público | Pós-processamento (API/formulário) |

Este repositório é **MIT**. O RTKLIB permanece GPL-2.0 e é usado como
ferramenta externa via linha de comando (agregação), sem incorporação de código.

---

## 🤝 Créditos e Contribuições

Este projeto foi idealizado e desenvolvido com foco na comunidade de topografia, engenharia agronômica e geotecnologias.

Contribuições são sempre bem-vindas! Sinta-se à vontade para:
- Abrir uma [Issue](https://github.com/dyeisonmlenek/dji-drtk2-rinex-ibge/issues) para relatar problemas ou sugerir novos recursos.
- Enviar um [Pull Request](https://github.com/dyeisonmlenek/dji-drtk2-rinex-ibge/pulls) com melhorias de código ou novas integrações.

Desenvolvido por **Aeropixel Engenharia LTDA** • [www.aeropixel.com.br](https://www.aeropixel.com.br)
