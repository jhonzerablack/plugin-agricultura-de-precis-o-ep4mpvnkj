# Plugin Agricultura de Precisão para QGIS 3.x

Este plugin calcula índices de vegetação visíveis para ortomosaicos obtidos por **drones com câmera RGB** e envia automaticamente os resultados estatísticos para o seu **Painel Web de Agricultura de Precisão**.

## Índices de Vegetação Calculados:
1. **VARI (Visible Atmospherically Resistant Index)**:
   - Fórmula: `(G - R) / (G + R - B)`
   - Indicado para estimar a fração de cobertura vegetal verde mitigando efeitos atmosféricos.
2. **ExG (Excess Green Index)**:
   - Fórmula: `2*G - R - B`
   - Realça intensamente a vegetação verde contra solo exposto, palhada e resíduos.
3. **GLI (Green Leaf Index)**:
   - Fórmula: `(2*G - R - B) / (2*G + R + B)`
   - Normalizado entre -1 e +1, sensível a folhas verdes vivas.
4. **TGI (Triangular Greenness Index)**:
   - Fórmula: `G - 0.39*R - 0.61*B`
   - Excelente correlação com teor de clorofila foliar em culturas agrícolas sem necessidade de infravermelho.

---

## Como Instalar no QGIS 3.x (Passo a Passo):

### Método 1: Instalação Manual via Menu do QGIS (Recomendado)
1. Baixe o arquivo `agricultura_precisao_qgis.zip` no Painel Web (aba **Download do Plugin**).
2. Abra o seu **QGIS 3.x** (versões 3.22, 3.28, 3.34 ou superior).
3. No menu superior, clique em **Complementos (Plugins)** > **Gerenciar e Instalar Complementos...**.
4. Na barra lateral esquerda da janela que se abre, clique em **Instalar a partir do ZIP**.
5. No campo **Arquivo ZIP**, clique no botão com três pontos `...` e selecione o arquivo baixado `agricultura_precisao_qgis.zip`.
6. Clique no botão **Instalar Complemento**.
7. O QGIS confirmará a instalação com uma notificação verde no topo: *"Complemento instalado com sucesso"*.
8. Um novo ícone de folha verde aparecerá na barra de ferramentas e no menu **Raster** > **Agricultura de Precisão**.

### Método 2: Descompactar na pasta de plugins do usuário
Se preferir copiar manualmente, descompacte a pasta `agricultura_precisao` no diretório de complementos do seu sistema operacional:
- **Windows**: `C:\Users\<Seu_Usuario>\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins\`
- **Linux**: `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/`
- **macOS**: `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/`
Após colar a pasta, feche e reabra o QGIS, vá em **Complementos** > **Instalados** e marque a caixa de seleção ao lado de **Agricultura de Precisão - Índices RGB**.

---

## Como Usar o Plugin no QGIS:
1. Abra seu projeto no QGIS e adicione o ortomosaico RGB (GeoTIFF) do seu voo de drone.
2. Clique no ícone do plugin na barra de ferramentas ou no menu **Raster** > **Agricultura de Precisão**.
3. Na janela do plugin:
   - Selecione a camada raster RGB ativa no menu suspenso.
   - Verifique o mapeamento das bandas (por padrão: Banda 1 = Vermelho, Banda 2 = Verde, Banda 3 = Azul).
   - Clique em **"Calcular Índices RGB (VARI, ExG, GLI, TGI)"**.
4. Os valores médios calculados para a área serão exibidos em destaque na tela.
5. Na seção **3. Enviar Resultados para o Painel Web**:
   - Confirme a URL do seu Painel Web (padrão preenchido).
   - Informe seu e-mail de acesso cadastrado no painel.
   - Digite o nome da talha correspondente (ou selecione um talhão existente).
   - Indique a data em que o voo de drone foi realizado.
   - Clique em **"Sincronizar com o Painel Web"**.
6. Pronto! Ao acessar seu Painel Web no navegador, o resultado estará imediatamente gravado no histórico da talha e no painel geral.

---

## Suporte e Requisitos:
- **Requisitos**: QGIS 3.16 ou superior (Python 3.7+ integrado ao QGIS com NumPy).
- **Formatos de imagem suportados**: GeoTIFF, ECW, JP2, PNG georreferenciado e JPG georreferenciado com bandas RGB.
- **Desenvolvido para**: Drones agrícolas convencionais (DJI Mini, Air, Phantom, Mavic, Autel EVO, etc.).
