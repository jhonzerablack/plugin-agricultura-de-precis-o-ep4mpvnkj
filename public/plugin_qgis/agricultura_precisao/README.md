# Plugin Agricultura de Precisão para QGIS 3.x / 4.x (v1.4.0)

> **Correções da v1.4.0 (patch 3)**: **Linhas Operacionais** no **QGIS 4.2**
> gerava **zero linhas** (plantio e pulverização) mesmo com bordadura de 3 m e
> CRS métrico: o recorte de cada semente era comparado com `type() != 1` (int
> cru), mas no QGIS 4.x `QgsGeometry.type()` devolve o **enum escoped**
> `Qgis.GeometryType`, que nunca é igual ao inteiro — TODAS as linhas eram
> descartadas. A comparação agora usa `GEOM_LINHA` do `qt_compat` (compatível
> com 3.x e 4.x). Quando nenhuma linha puder ser gerada, o aviso mostra o
> **diagnóstico numérico** em português: extensão e CRS do talhão, área total
> e área útil após a bordadura (ha), espaçamento, linhas varridas e recortes
> válidos de plantio e pulverização — sem mais "verifique a bordadura e a
> extensão" genérico.

> **Correções da v1.4.0 (patch 2)**: **Linhas Operacionais** — as linhas de
> pulverização não falham mais com "A file system object called
> '...linhas_operacionais.gpkg' already exists" (o GeoPackage é recriado com
> sobrescrita e a camada com `OVERWRITE=YES`; gerar de novo na mesma pasta
> funciona); e o traçado segue o padrão agronômico: **linhas de plantio curvadas
> conforme o relevo** (amostradas no MDE do projeto, quando houver) e
> **bordadura sem plantio nas margens** do talhão (3 m padrão, configurável na
> janela antes de gerar; as duas camadas — "Linhas de plantio" e "Linhas de
> pulverização" — continuam saindo com o comprimento total no aviso).

> **Correções da v1.4.0 (patch 3)**: **Linhas Operacionais** no **QGIS 4.2**
> gerava **zero linhas** (plantio e pulverização) mesmo com bordadura de 3 m e
> CRS métrico (EPSG:31982): o recorte de cada semente era comparado com
> `type() != 1` (inteiro cru), mas no QGIS 4.x `QgsGeometry.type()` devolve o
> **enum escoped** `Qgis.GeometryType`, que nunca é igual ao inteiro — TODAS as
> linhas eram descartadas. A comparação agora usa `GEOM_LINHA` do `qt_compat`
> (compatível com 3.x e 4.x). Quando nenhuma linha puder ser gerada, o aviso
> traz o **diagnóstico numérico** em português: extensão e CRS do talhão, área
> total e área útil após a bordadura (ha), espaçamento, linhas varridas e
> recortes válidos de plantio e pulverização — sem mais "verifique a bordadura
> e a extensão" genérico.

> **Correções da v1.4.0 (patch)**: **Linhas Operacionais** voltou a funcionar no
> QGIS 3.x (o retângulo de recorte era montado com 4 floats soltos em vez de um
> `QgsRectangle`; e a gravação no GeoPackage usava `QgsGeometry.exportToWkb()`,
> método que não existe — as linhas agora são recriadas vértice a vértice no
> OGR); **Plantas Daninhas** não falha mais com o erro de broadcast
> do numpy (a soma móvel da média/desvio local agora recorta TODAS as quatro
> somas da imagem integral com a MESMA janela — as ALTURAS divergiam quando a
> borda do mapa deixava a matriz menor que a janela); e a **janela do plugin** virou redimensionável
> com **rolagem** (`QScrollArea` nas duas abas) — em telas de notebook, todos
> os botões do fim (Compartilhar PDF, Cultura/Estágio, Fechar) ficam acessíveis.

Este plugin tem **dois módulos**:

1. **Índices de Vegetação** — calcula índices visíveis para ortomosaicos obtidos por **drones com câmera RGB** e envia os resultados estatísticos para o seu **Painel Web de Agricultura de Precisão**.
2. **Análise de Terreno** — a partir do **MDE (modelo digital de elevação)**, gera mapas de declividade, rede de drenagem e comportamento dos terraços, com **relatório profissional exportável em PNG/JPG**.

---

## Módulo 1 — Índices de Vegetação Calculados:

> **Correções na v1.4.0 (patch)**: no QGIS 3.x, **Linhas Operacionais** falhava
> com "QgsGeometry.fromRect(): argument 1 has unexpected type 'float'" (o
> retângulo de recorte agora é um `QgsRectangle`) e depois com
> "'QgsGeometry' object has no attribute 'exportToWkb'" (as linhas agora são
> gravadas no GeoPackage vértice a vértice, sem conversão WKB do QGIS), e
> **Plantas Daninhas** falhava com erro de broadcast do numpy ("operands could
> not be broadcast together with shapes (596,596) (600,596)") — a soma móvel
> recorta agora as quatro somas com a mesma janela e, se algo divergir, o aviso
> explica em português pedindo para regenerar o mapa de calor; a **janela do plugin**
> agora é redimensionável e as abas rolam em `QScrollArea` — em telas de
> notebook, os botões do fim (Compartilhar PDF, Cultura/Estágio, Fechar) ficam
> acessíveis. No patch 2, o GeoPackage das linhas passou a ser **recriado com
> sobrescrita** (nada de "already exists" ao gerar duas vezes) e o traçado de
> plantio ganhou **nível do terreno** (MDE) e **bordadura** (3 m padrão).
>
> **Novo na v1.4.0**: a aba **Índices de Vegetação** ganhou **saídas
> vetoriais** — poligonização das áreas afetadas/não afetadas, linhas
> operacionais de plantio/pulverização e demarcação de possíveis plantas
> daninhas — com os totais (hectares, nº de linhas e espaçamento) no
> carimbo do PDF; o relatório de vegetação mostra **legenda "Sem dados (x%)"
>** (pixels NoData/borda) e **aviso de divergência de cultura** quando a
> cultura escolhida difere da cadastrada do talhão; o **comparativo de 3 ou
> mais voos** traz tabela com todos os voos, bloco **"Explicação técnica"**
> (o que cada índice mede e como ler a variação) e bloco **"Tendência
> histórica"** (evolução de cada índice ao longo da série — piorou/
> melhorou/manteve); e o **rótulo do talhão no mapa não é mais truncado**
> ("Soja Norte" completo no cabeçalho do PDF).
>
> **Novo na v1.3.1**: **zona crítica vermelha semitransparente** no mapa de
> calor (QGIS e PDF) delimitando os pontos de vigor muito baixo; **caixa de
> diagnóstico colorida** no PDF (vermelho = crítico, amarelo = atenção,
> verde = bom) com o resumo e a recomendação por índice, ciente da cultura e
> do estágio; e botão **Compartilhar PDF**, que envia o relatório ao Painel
> Web e copia um **link público** para abrir o PDF no navegador.
>
> **Novo na v1.3.0**: o relatório de vegetação agora mostra os detalhes do
> índice — tabela de estatísticas (mínimo, máximo, média, desvio-padrão e
> mediana), legenda com % da área e hectares por faixa de vigor e resumo
> interpretativo ciente da cultura e do estágio (em talhão de soja em estágio
> inicial, ExG/TGI negativos são explicados como solo exposto entre as linhas
> de plantio, e não como alerta de estresse).
>
> **Novo na v1.2.0**: a aba **Índices de Vegetação** ganhou a seção
> **"4. Mapas de Calor, Comparação de Voos e Relatórios"**, com três botões novos:
> 1. **Gerar Mapa de Calor do Índice Selecionado** — raster colorido
>    (vermelho → amarelo → verde) do índice escolhido (VARI, ExG, GLI e/ou TGI)
>    sobre o talhão, gravado em subpasta de execução própria e adicionado ao
>    projeto; a média de cada índice alimenta o relatório;
> 2. **Comparar Dois Voos (Série Temporal)** — relatório comparativo entre dois
>    voos do **histórico local** (gravado a cada cálculo bem-sucedido, até 10
>    voos): dois mapas de calor lado a lado + tabela com os 4 índices nas duas
>    datas e a variação (↑ melhora / ↓ piora);
> 3. **Exportar Relatório de Vegetação (PDF/PNG)** — PDF ou imagem (PNG/JPG) do
>    "Mapa de Saúde da Vegetação" do índice escolhido, com legenda, escala e
>    carimbo de dados.
> A comparação entre voos usa os mapas de calor guardados **na sessão** (enquanto
> o QGIS estiver aberto). Novo na v1.3.0: se o QGIS destruir uma camada de mapa
> de calor antiga (fechada, removida do painel ou projeto recarregado), o
> comparativo **regenera o mapa a partir dos dados guardados** na sessão (valores
> dos índices + extensão + CRS de cada voo) em vez de falhar — e, sem dados
> suficientes, mostra um aviso claro pedindo para gerar o mapa de calor daquele
> voo de novo (nunca o erro cru "wrapped C/C++ object has been deleted").
> Se o QGIS for fechado por completo (histórico da sessão perdido), gere o mapa
> de calor de cada voo novamente antes de comparar — o plugin avisa quando
> faltar mapa.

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

> **Normalização (v1.1.2)**: todos os índices são reportados na faixa **-1 a +1**.
> VARI e GLI já são naturalmente normalizados; **ExG e TGI são normalizados por
> min-max sobre a imagem** (min→-1, max→+1), pois seus valores brutos ficam na
> escala de níveis digitais do raster (ex.: TGI ~32). É essa escala normalizada
> que o Painel Web usa nos limiares de alerta (0,15 crítico / 0,30 atenção).

> **Novo na v1.1.3**: a aba **Índices de Vegetação** valida a camada antes de
> calcular — rasters com menos de 3 bandas (ex.: MDE/DEM de 1 banda cinza) são
> recusados com um aviso pedindo o ortomosaico RGB; na lista de camadas, os
> ortomosaicos RGB aparecem primeiro e os MDEs ficam marcados como "não usar p/
> índices RGB" (sem ser removidos, pois a aba Análise de Terreno precisa deles);
> e "0 pixels válidos analisados" passou a ser tratado como **falha**, não como
> sucesso.

> **Novo na v1.1.4**: correção da compatibilidade com **QGIS 4.2 (Qt6)** — a
> criação das camadas de terreno não falha mais com "QgsRasterShader(): argument
> 1 has unexpected type 'QgsColorRampShader'" (a função de shader agora é
> vinculada via `setRasterShaderFunction`, padrão comum a Qt5 e Qt6, centralizado
> em `qt_compat.py`). E a sincronização com o Painel Web ficou mais tolerante:
> **2 tentativas automáticas**, **timeout de 30 s**, uso do **proxy do sistema**
> e mensagens de erro amigáveis que explicam o bloqueio típico de
> **firewall/proxy corporativo** (ex.: rede Emater) em vez do erro SSL cru. A
> verificação do certificado SSL nunca é desativada.

> **Novo na v1.1.8**: **os canais da rede de drenagem agora aparecem desenhados
> (linhas azuis sobre o relevo) no canvas do QGIS e no relatório PNG/JPG**. Na
> v1.1.7 a camada "Rede de drenagem (Strahler)" nascia com o triângulo de
> alerta (fonte inválida) e nada era desenhado: a URI da camada vetorial em
> memória usava o tipo curto `Line`, que o QGIS 4.x não reconhece ao ler a
> fonte — só aceita nomes WKB exatos, como `LineString`. A camada agora é
> criada com `LineString` e validada antes de entrar no projeto (idem para a
> camada de terraços, com `Polygon`), e a limpeza de execuções antigas protege
> explicitamente a pasta da geração em andamento.

> **Novo na v1.1.7**: **a rede de drenagem (D8 + Strahler) reporta a extensão
> real dos canais em km**. Antes, o resumo mostrava "**0,00 km em 1 trecho(s)**"
> mesmo em terreno com relevo: o cálculo da ordem Strahler lia a ordem das
> células a montante antes de tê-la calculado (valor ainda 0), rebaixava canais
> inteiros à ordem 0 e os eliminava da rede, sobrando apenas fragmentos de 1
> célula sem extensão. Agora as ordens são processadas da nascente para a foz
> (ordenação por acumulação de fluxo) e cada célula lê a ordem final do
> afluente — a rede sai completa, com trechos classificados e somados por
> ordem. Além disso, quando nenhum canal atinge a área mínima de contribuição
> (ou a rede sai com extensão praticamente nula), o resumo **sugere
> explicitamente reduzir a área mínima** (ex.: teste 0,10 ha, 0,05 ha…) e
> confirma que o MDE está em CRS métrico (UTM/SIRGAS 2000).

> **Novo na v1.1.6**: **regenerar os mapas de terreno não falha mais com
> "Deleting ... failed: Permission denied" no Windows**. Antes, a camada
> "Declividade (classes Embrapa)" da geração anterior, ainda carregada no
> projeto, travava o TIFF antigo (`declividade_embrapa.tif`) e a segunda
> execução quebrava ao tentar apagar/regravar o mesmo caminho. Agora **cada
> execução grava em uma subpasta própria com data/hora** (ex.:
> `execucao_20261126_111430/declividade_embrapa.tif`) — nada é apagado para
> gerar de novo, as gerações não se misturam e o relatório exportado referencia
> o raster certo. O resumo e o rodapé da aba apontam para a pasta da geração
> atual; as subpastas mais antigas são limpas (até 10 mantidas) sem nunca
> remover uma pasta em uso, e **qualquer falha de limpeza é apenas um aviso** —
> a análise nunca mais falha por Permission denied.

> **Novo na v1.1.5**: correção da exportação de relatórios no **QGIS 4.2 (Qt6)** —
> clicar em **"Exportar Relatórios Agora"** não falha mais com "'QgsLayoutItemShape'
> object has no attribute 'setFillColor'" (API removida no Qt6). A coloração das
> faixas, fundos de bloco e amostras da legenda agora é aplicada pelo helper
> `aplicar_estilo_forma()` em `qt_compat.py` (via `QgsFillSymbol` no 4.x e pelos
> setters diretos no 3.x), preservando legenda, norte, escala e carimbo de dados
> idênticos aos das versões anteriores.

## Módulo 2 — Análise de Terreno (novo na v1.1.0):
1. **Mapa de Declividade (classes Embrapa)**:
   - Calculada por gradiente de Horn (1981) sobre o MDE.
   - Classes: `0–3% Plano`, `3–8% Suave ondulado`, `8–20% Ondulado`, `20–45% Forte ondulado` (e `>45% Montanhoso`).
   - Percentual de área calculado pixel a pixel para cada classe.
2. **Mapa da Rede de Drenagem (D8 + Strahler)**:
   - Direção do fluxo por D8, platôs resolvidos por Priority-Flood, acumulação topológica e **ordem de canal Strahler**.
   - Linhas estilizadas por ordem (cor e espessura crescentes) com **extensão em km por ordem**.
3. **Mapa de Comportamento dos Terraços**:
   - Usa a camada vetorial de terraços desenhada/importada pelo usuário.
   - Cascata por cota: classifica cada terraço como **água retida**, **transbordada recebida a montante** ou **transbordada para fora**, com % retida/transbordada.
4. **Relatório profissional (PNG/JPG)**:
   - Cabeçalho com título e talhão, legenda com cores e **percentuais de área**, **rosa dos ventos (norte)**, **barra de escala gráfica**, carimbo de dados (MDE, CRS, área, data) e rodapé com créditos — um A4 paisagem por tema, no estilo dos relatórios de campo.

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
8. Dois itens aparecerão no menu **Raster** > **Agricultura de Precisão**: **Índices de Vegetação** e **Análise de Terreno**.

### Método 2: Descompactar na pasta de plugins do usuário
Se preferir copiar manualmente, descompacte a pasta `agricultura_precisao` no diretório de complementos do seu sistema operacional:
- **Windows**: `C:\Users\<Seu_Usuario>\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins\`
- **Linux**: `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/`
- **macOS**: `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/`
Após colar a pasta, feche e reabra o QGIS, vá em **Complementos** > **Instalados** e marque a caixa de seleção ao lado de **Agricultura de Precisão**.

---

## Como Usar — Índices de Vegetação:
1. Abra seu projeto no QGIS e adicione o ortomosaico RGB (GeoTIFF) do seu voo de drone.
2. Clique no ícone do plugin na barra de ferramentas ou no menu **Raster** > **Agricultura de Precisão** > **Índices de Vegetação**.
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

## Como Usar — Análise de Terreno:
1. Adicione ao projeto o **MDE** do talhão (GeoTIFF de elevação, ex.: drone com RTK, MDE do drone ou SRTM/TOPODATA reprojetado para CRS métrico, como UTM/SIRGAS 2000).
2. *(Opcional)* Desenhe ou importe a camada de **terraços** (polígonos) — ela habilita o terceiro mapa.
3. Abra o menu **Raster** > **Agricultura de Precisão** > **Análise de Terreno** (aba **Análise de Terreno** da janela do plugin).
4. Selecione o MDE, a camada de terraços (se houver) e ajuste:
   - **Área mínima de contribuição** para nascer um canal (padrão 0,5 ha);
   - **Equidistância das curvas de nível** (padrão 5 m).
5. Clique em **"Gerar Mapas e Relatório de Terreno"**. O plugin cria no projeto:
   - raster de declividade colorido pelas classes Embrapa;
   - curvas de nível do MDE;
   - rede de drenagem vetorial por ordem Strahler;
   - terraços coloridos por comportamento hídrico.
6. Em **2. Resultados da Última Análise**, confira os resumos (percentuais por classe, km por ordem, % retida/transbordada).
7. Clique em **"Exportar Relatórios Agora"**, escolha a pasta, informe o nome do talhão e o formato (**PNG** ou **JPG**) — cada mapa sai como um A4 paisagem completo, pronto para imprimir ou enviar.

---

## Suporte e Requisitos:
- **Autor**: Jhonata Mendes Alves.
- **Requisitos**: QGIS 3.10 ou superior (compatível também com QGIS 4.x — Python 3.7+ integrado ao QGIS com NumPy; GDAL incluído no QGIS).
- **Formatos suportados**: GeoTIFF, ECW, JP2, PNG/JPG georreferenciado (ortomosaicos RGB e MDEs).
- **MDE**: recomenda-se CRS métrico (UTM/SIRGAS 2000) — CRS em graus subestima a declividade.
- **Desenvolvido para**: Drones agrícolas convencionais (DJI Mini, Air, Phantom, Mavic, Autel EVO, etc.).
