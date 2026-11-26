# Conversor DJI D-RTK 2 para RINEX & Automação IBGE-PPP

Ferramenta desenvolvida pela **Aeropixel Engenharia** para automatizar o pós-processamento geodésico de dados brutos coletados pela base **DJI D-RTK 2** (modelos Enterprise e Agrícola).

O software realiza a fusão de pacotes horários RTCM3 e logs brutos NovAtel OEM7, executa a conversão para o padrão internacional **RINEX** com o motor RTKLIB, realiza a submissão e download científico no serviço **IBGE-PPP**, e emite a **Monografia Geodésica A4 Oficial** com coordenadas no referencial **SIRGAS2000** e altitudes normais calibradas pelo modelo geoidal **hgeoHNOR2020** (Datum Imbituba/SC).

---

## 🚀 Principais Funcionalidades

- **Fusão de Fragmentos RTCM3:** Unifica sequências de arquivos horários gerados pela base DJI D-RTK 2 em um fluxo temporal contínuo sem perda de ciclos de fase.
- **Detecção de Log Nativo OEM7:** Mecanismo de fallback inteligente para arquivos binários internos (ex.: `RTK627.DAT`).
- **Conversão RINEX via RTKLIB:** Executa o utilitário `convbin` já incluído no pacote com suporte às constelações GPS, GLONASS, Galileo e BeiDou.
- **Automação IBGE-PPP:** Envio via formulário web oficial, monitoramento de status e extração direta dos relatórios `.pos` e sumários `.pdf`.
- **Monografia A4 de Precisão:** Documento técnico pronto para impressão com:
  - Coordenadas Geodésicas, UTM e Cartesianas Geocêntricas.
  - Altimetria Normal ($H^N$) com indicação do fator de conversão geoidal ($\eta$).
  - Croqui com mapa de satélite em alta resolução e mira georreferenciada.
  - Molduras para fotografias de marco e visão panorâmica.
  - QR Code para navegação direta ao marco via Google Maps.
- **Gerenciador de Perfil do Profissional:** Salva nome, título, CREA/CAU, código INCRA e e-mail no armazenamento local do navegador (`localStorage`), sem gravar dados pessoais no repositório.

---

## 📋 Pré-requisitos

1. **Sistema Operacional:** Windows 10 ou Windows 11 (64-bit).
2. **Python:** Versão 3.9 ou superior instalada no sistema.
3. **Conexão com a Internet:** Necessária para envio ao IBGE-PPP e download de imagens de satélite.

---

## 🛠️ Instalação

1. Clone este repositório ou faça o download do arquivo ZIP:
```bash
git clone https://github.com/aeropixel/dji-drtk2-rinex-ibge.git
cd dji-drtk2-rinex-ibge
```

2. Instale as dependências Python necessárias:
```bash
pip install -r requirements.txt
```

---

## 💻 Como Utilizar

### Execução Rápida (Windows)
Dê um duplo clique no arquivo **`iniciar_conversor.bat`**. O servidor local será iniciado e a interface web será aberta automaticamente no seu navegador padrão:
```
http://127.0.0.1:8765/
```

### Execução via Terminal
Caso prefira executar manualmente pelo prompt de comando:
```bash
python server.py
```

### Passo a Passo na Interface

1. **Configuração Inicial:** No topo da página, clique no botão **⚙️ Configurações** para informar seus dados profissionais (Nome, CREA, INCRA, Empresa e E-mail). Essas informações ficarão salvas no seu navegador para todos os levantamentos futuros.
2. **Seleção da Pasta:** Clique em **Selecionar Pasta** e aponte para o diretório do cartão SD ou da pasta do projeto que contém os arquivos brutos da base DJI (`.DAT` ou subpastas de data/hora).
3. **Processamento Automático:** Clique no botão principal **🚀 Converter & Processar no IBGE-PPP**. O sistema unificará os arquivos, gerará o arquivo RINEX de observação (`.obs`), enviará ao IBGE, aguardará a solução e exibirá a monografia preenchida.
4. **Exportação da Monografia:** Na seção da monografia, utilize o botão **📄 Salvar Monografia (PDF)** para gerar o documento técnico em folha A4 oficial.

---

## 📁 Estrutura de Diretórios

```
dji-drtk2-rinex-ibge/
├── assets/                  # Logotipos, ícones e recursos visuais
├── bin/                     # Binário do RTKLIB convbin para Windows
├── ibge_processor.py        # Módulo de automação de envio e coleta do IBGE-PPP
├── index.html               # Interface web completa com gerador de monografia
├── iniciar_conversor.bat    # Script de inicialização facilitada para Windows
├── requirements.txt         # Pacotes Python necessários (Pillow, qrcode, playwright)
├── server.py                # Servidor HTTP local e orquestrador de conversão
├── LICENSE                  # Licença de uso
└── README.md                # Documentação técnica do projeto
```

---

## 📐 Conformidade Normativa

As coordenadas e parâmetros calculados pela ferramenta atendem às recomendações vigentes dos órgãos reguladores nacionais:
- **IBGE:** Sistema de Referência Geocêntrico para as Américas (**SIRGAS2000**, Época 2000.4).
- **Modelo Geoidal:** Modelo oficial de quase-geoide **hgeoHNOR2020** com Datum Vertical Imbituba/SC.
- **ABNT NBR 14166:** Rede de Referência Cadastral Municipal e procedimentos de levantamentos GNSS de precisão.
- **Normas Técnicas INCRA:** Padrões para Georreferenciamento de Imóveis Rurais (3ª Edição).

---

## 🤝 Créditos e Suporte

Desenvolvido pela equipe da **Aeropixel Engenharia**.
Para sugestões, melhorias ou dúvidas, utilize a aba de *Issues* deste repositório ou visite nosso site oficial: [www.aeropixel.com.br](https://www.aeropixel.com.br).
