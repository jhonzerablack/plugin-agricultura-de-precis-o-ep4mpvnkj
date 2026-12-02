import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  BookOpen,
  Download,
  Copy,
  Check,
  Cpu,
  Layers,
  Send,
  ExternalLink,
  HelpCircle,
  Code,
  Terminal,
  Mountain,
  FileText,
  Flame,
} from 'lucide-react'
import { toast } from 'sonner'

export default function Documentacao() {
  React.useEffect(() => {
    document.title = 'Documentação do Plugin QGIS 3.x | AgroRGB'
  }, [])

  const [copied, setCopied] = useState<string | null>(null)

  // Testador interativo de envio HTTP direto da documentação para demonstrar e validar a integração
  const [testTalhaNome, setTestTalhaNome] = useState('Talhão 01 - Soja Norte')
  const [testVari, setTestVari] = useState('0.485')
  const [testExg, setTestExg] = useState('0.62')
  const [testGli, setTestGli] = useState('0.370')
  const [testTgi, setTestTgi] = useState('0.55')
  const [simulating, setSimulating] = useState(false)
  const [simResult, setSimResult] = useState<string>('')

  const backendUrl =
    import.meta.env.VITE_POCKETBASE_URL ||
    'https://plugin-agricultura-de-precisao-4a23d.shrd01.internal.goskip.dev'

  const copyToClipboard = (text: string, id: string) => {
    navigator.clipboard.writeText(text)
    setCopied(id)
    toast.success('Copiado para a área de transferência!')
    setTimeout(() => setCopied(null), 2000)
  }

  const handleSimulateHttpSend = async (e: React.FormEvent) => {
    e.preventDefault()
    setSimulating(true)
    setSimResult('')

    const endpoint = `${backendUrl}/backend/v1/plugin-resultados`
    const payload = {
      user_email: 'jhonblackoretorno@gmail.com',
      talha_nome: testTalhaNome,
      data_voo: new Date().toISOString(),
      vari: parseFloat(testVari) || 0.45,
      exg: parseFloat(testExg) || 0.6,
      gli: parseFloat(testGli) || 0.35,
      tgi: parseFloat(testTgi) || 0.5,
      versao_plugin: '1.4.0',
      raster_nome: 'simulacao_qgis_rgb.tif',
      detalhes: {
        origem: 'Simulador HTTP da Documentação',
        timestamp: new Date().toISOString(),
      },
    }

    try {
      const resp = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      const data = await resp.json()
      if (resp.ok) {
        setSimResult(JSON.stringify(data, null, 2))
        toast.success('Resultado enviado com sucesso pelo endpoint do plugin!')
      } else {
        setSimResult(JSON.stringify(data, null, 2))
        toast.error('O backend retornou erro.')
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err)
      setSimResult(`Falha na requisição: ${msg}`)
      toast.error('Erro na conexão com o endpoint.')
    } finally {
      setSimulating(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
      {/* Cabeçalho */}
      <div>
        <div className="flex items-center gap-2 mb-2">
          <Badge variant="outline" className="border-primary text-primary text-xs">
            Guia Completo em Português
          </Badge>
          <Badge variant="secondary" className="text-xs">
            QGIS 3.x
          </Badge>
        </div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          Documentação do Plugin de Agricultura de Precisão
        </h1>
        <p className="text-sm text-muted-foreground mt-1 max-w-3xl">
          Passo a passo detalhado para instalar o complemento no QGIS 3.x, carregar ortomosaicos RGB
          de drones, processar os índices de vegetação e configurar a sincronização automática com
          este painel.
        </p>
      </div>

      {/* Tabs com tópicos da Documentação */}
      <Tabs defaultValue="instalacao" className="w-full space-y-6">
        <TabsList className="grid w-full grid-cols-2 md:grid-cols-5">
          <TabsTrigger value="instalacao">1. Instalação no QGIS</TabsTrigger>
          <TabsTrigger value="uso">2. Como Usar o Plugin</TabsTrigger>
          <TabsTrigger value="terreno">3. Análise de Terreno</TabsTrigger>
          <TabsTrigger value="indices">4. Teoria dos Índices</TabsTrigger>
          <TabsTrigger value="integracao">5. Integração HTTP (API)</TabsTrigger>
        </TabsList>

        {/* 1. INSTALAÇÃO NO QGIS */}
        <TabsContent value="instalacao" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">
                <h2>Como Instalar o Pacote ZIP no QGIS 3.x</h2>
              </CardTitle>
              <CardDescription>
                Procedimento padrão de instalação de complementos locais no QGIS
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6 text-sm">
              <div className="rounded-lg bg-primary/5 p-4 border border-primary/20 flex flex-col sm:flex-row items-center justify-between gap-4">
                <div>
                  <p className="font-semibold text-foreground">Passo 0: Obtenha o arquivo .zip</p>
                  <p className="text-xs text-muted-foreground">
                    Faça o download do pacote oficial <code>agricultura_precisao_qgis.zip</code>.
                  </p>
                </div>
                <Button asChild size="sm">
                  <Link to="/download-plugin">
                    <Download className="mr-2 size-4" aria-hidden="true" />
                    Baixar Pacote .ZIP
                  </Link>
                </Button>
              </div>

              <div className="space-y-4">
                <div className="flex gap-4">
                  <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground font-bold text-xs">
                    1
                  </div>
                  <div className="space-y-1">
                    <h3 className="font-semibold text-foreground">
                      Abra o Gerenciador de Complementos
                    </h3>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      No menu superior do QGIS 3.x, clique em{' '}
                      <strong>Complementos (Plugins)</strong> e em seguida selecione{' '}
                      <strong>Gerenciar e Instalar Complementos...</strong>.
                    </p>
                  </div>
                </div>

                <div className="flex gap-4">
                  <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground font-bold text-xs">
                    2
                  </div>
                  <div className="space-y-1">
                    <h3 className="font-semibold text-foreground">
                      Selecione "Instalar a partir do ZIP"
                    </h3>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      Na barra lateral esquerda da janela de complementos, clique na última opção:{' '}
                      <strong>Instalar a partir do ZIP</strong>.
                    </p>
                  </div>
                </div>

                <div className="flex gap-4">
                  <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground font-bold text-xs">
                    3
                  </div>
                  <div className="space-y-1">
                    <h3 className="font-semibold text-foreground">Localize o arquivo baixado</h3>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      No campo <em>Arquivo ZIP</em>, clique no botão de busca <code>...</code> e
                      selecione o arquivo <code>agricultura_precisao_qgis.zip</code> que você baixou
                      na página de Download.
                    </p>
                  </div>
                </div>

                <div className="flex gap-4">
                  <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground font-bold text-xs">
                    4
                  </div>
                  <div className="space-y-1">
                    <h3 className="font-semibold text-foreground">Conclua a Instalação</h3>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      Clique no botão <strong>Instalar Complemento</strong>. O QGIS exibirá uma
                      barra amarela avisando sobre instalação manual e, em seguida, uma notificação
                      verde confirmando que o plugin foi instalado com sucesso.
                    </p>
                  </div>
                </div>
              </div>

              <div className="rounded-lg bg-muted/60 p-4 space-y-2 border">
                <div className="flex items-center gap-2 font-semibold text-xs text-foreground">
                  <HelpCircle className="size-4 text-primary" aria-hidden="true" />
                  <span>Método Alternativo (Manual por Pastas):</span>
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Caso seu QGIS esteja em um computador corporativo com restrição de ZIP, basta
                  descompactar o arquivo e copiar a pasta <code>agricultura_precisao</code> para o
                  diretório de plugins do QGIS:
                </p>
                <div className="rounded bg-black/80 text-emerald-400 p-2.5 font-mono text-[11px] overflow-x-auto">
                  Windows: %APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* 2. COMO USAR O PLUGIN */}
        <TabsContent value="uso" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">
                <h2>Como Processar Ortomosaicos RGB no QGIS</h2>
              </CardTitle>
              <CardDescription>
                Passo a passo da operação no ambiente QGIS e envio para o painel
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6 text-sm">
              <div className="space-y-4">
                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Layers className="size-4 text-primary" aria-hidden="true" />
                    1. Carregue o Ortomosaico do Drone
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Arraste o arquivo GeoTIFF gerado pelo seu software de fotogrametria (WebODM,
                    Agisoft Metashape, Pix4D ou DJI Terra) para a área de trabalho do QGIS.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Cpu className="size-4 text-primary" aria-hidden="true" />
                    2. Abra o Plugin Agricultura de Precisão
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Clique no ícone de folha verde na barra de ferramentas do QGIS ou acesse o menu{' '}
                    <strong>Raster</strong> &gt; <strong>Agricultura de Precisão</strong>.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Check className="size-4 text-emerald-600" aria-hidden="true" />
                    3. Mapeamento de Bandas e Cálculo
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Selecione o raster ativo e confira se a ordem das bandas corresponde a Vermelho
                    (1), Verde (2) e Azul (3). Clique em{' '}
                    <strong>"Calcular Índices RGB (VARI, ExG, GLI, TGI)"</strong>.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Check className="size-4 text-emerald-600" aria-hidden="true" />
                    4. Interprete os valores (escala de -1 a 1)
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Os quatro índices são exibidos na faixa <strong>-1 a +1</strong> — quanto mais
                    alto, mais vigorosa a vegetação; valores próximos de zero indicam solo exposto
                    ou palhada, e negativos indicam água, sombra ou vegetação morta. ExG e TGI são{' '}
                    <strong>normalizados min-max sobre a imagem</strong> (antes saíam na escala
                    bruta de níveis digitais, ex.: TGI ~32), e é essa escala que os limiares de
                    alerta do painel usam (0,15 = crítico; 0,30 = atenção).
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Send className="size-4 text-sky-600" aria-hidden="true" />
                    5. Sincronize com o Painel Web
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Na seção <strong>"3. Enviar Resultados para o Painel Web"</strong> da janela do
                    plugin, preencha:
                  </p>
                  <ul className="list-disc list-inside text-xs text-muted-foreground leading-relaxed space-y-1">
                    <li>
                      <strong>URL do Painel:</strong> o endereço deste painel (já vem preenchido);
                    </li>
                    <li>
                      <strong>E-mail de Acesso:</strong> o mesmo e-mail usado para logar no painel;
                    </li>
                    <li>
                      <strong>Identificação da Talha:</strong> o nome da talha{' '}
                      <strong>EXATAMENTE como está cadastrada no painel</strong> (ex.:{' '}
                      <code>Talhão 01 - Soja Norte</code> — com acentos, maiúsculas e hífens
                      idênticos; o nome errado é o motivo mais comum de a sincronização não
                      encontrar a talha);
                    </li>
                    <li>
                      <strong>Data do Voo:</strong> a data em que o drone sobrevoou a talha.
                    </li>
                  </ul>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Clique em <strong>"Sincronizar com o Painel Web"</strong>. Ao abrir o painel, a
                    análise aparece no histórico da talha e, se algum índice ficar abaixo dos
                    limiares (0,15 crítico / 0,30 atenção), um alerta é criado automaticamente.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Flame className="size-4 text-emerald-600" aria-hidden="true" />
                    6. Mapa de calor, comparação de voos e relatório de vegetação (v1.4.0)
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Ainda na aba <strong>"Índices de Vegetação"</strong>, a seção{' '}
                    <strong>"4. Mapas de Calor, Comparação de Voos e Relatórios"</strong> reúne três
                    botões novos. <strong>"Gerar Mapa de Calor do Índice Selecionado"</strong> cria
                    um raster colorido (vermelho → amarelo → verde) do índice escolhido (VARI, ExG,
                    GLI ou TGI) sobre o talhão e o adiciona ao projeto.{' '}
                    <strong>"Comparar Dois Voos (Série Temporal)"</strong> abre um relatório com os
                    mapas de calor dos dois voos lado a lado e a tabela dos 4 índices nas duas
                    datas, com a variação (↑ melhora / ↓ piora) — cada cálculo bem-sucedido registra
                    o voo no histórico local (até 10 voos por sessão); se uma camada antiga foi
                    fechada ou o projeto recarregado, o plugin regenera o mapa a partir dos dados
                    guardados na sessão — e, sem dados suficientes, pede para gerar o mapa de calor
                    daquele voo de novo (sem erro de camada removida).{' '}
                    <strong>"Exportar Relatório de Vegetação (PDF/PNG)"</strong> grava o "Mapa de
                    Saúde da Vegetação" do índice escolhido em PDF ou imagem (PNG/JPG), com média do
                    índice, legenda, escala e carimbo de dados.
                  </p>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    O botão <strong>"Linhas Operacionais"</strong> (saídas vetoriais) gera as duas
                    camadas de linhas em um GeoPackage na pasta da execução:{' '}
                    <strong>"Linhas de plantio"</strong> (espaçamento em metros, 0,5 m padrão) e{' '}
                    <strong>"Linhas de pulverização"</strong> (faixas de 12 m). As linhas de plantio
                    seguem o padrão agronômico: <strong>curvam conforme o relevo</strong> (são
                    amostradas no MDE de 1 banda do projeto, quando houver — sem MDE, ficam retas e
                    o plugin avisa) e <strong>respeitam a bordadura</strong>, faixa de margem sem
                    plantio junto às bordas do talhão (3 m padrão, configurável na janela antes de
                    gerar). O GeoPackage é recriado com sobrescrita — gerar de novo na mesma pasta
                    nunca falha com "already exists" — e a mensagem final traz o{' '}
                    <strong>comprimento total das linhas</strong> em metros e quilômetros.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Cpu className="size-4 text-primary" aria-hidden="true" />
                    7. Acompanhe alertas e evolução no painel
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    No painel, a aba <strong>Alertas</strong> lista os pontos de atenção por índice
                    e talha, e o histórico da talha mostra a evolução dos índices entre voos —
                    repita o voo periódica­mente para acompanhar a recuperação da vegetação.
                  </p>
                </div>
              </div>

              {/* Fluxo completo de campo */}
              <div className="rounded-lg bg-primary/5 p-4 border border-primary/20 space-y-3">
                <p className="font-semibold text-foreground text-sm">
                  Fluxo completo de campo (do voo ao relatório)
                </p>
                <ol className="list-decimal list-inside text-xs text-muted-foreground leading-relaxed space-y-1.5">
                  <li>
                    <strong>Voo do drone</strong> sobre a talha, capturando fotos RGB com
                    superposição (75–80% frontal e lateral).
                  </li>
                  <li>
                    <strong>Fotogrametria</strong> (WebODM, Agisoft Metashape, Pix4D ou DJI Terra):
                    gere o <strong>ortomosaico RGB</strong> (GeoTIFF) e o{' '}
                    <strong>MDE (DSM/DTM)</strong> do mesmo dia.
                  </li>
                  <li>
                    <strong>Abrir no QGIS:</strong> carregue o ortomosaico e o MDE no projeto
                    (arraste os arquivos GeoTIFF para a área de trabalho).
                  </li>
                  <li>
                    <strong>Calcular índices:</strong> aba <strong>"Índices de Vegetação"</strong> →
                    selecionar o ortomosaico → mapear bandas 1-2-3 →{' '}
                    <strong>"Calcular Índices RGB (VARI, ExG, GLI, TGI)"</strong> → seção 4:{' '}
                    <strong>"Gerar Mapa de Calor"</strong>, <strong>"Comparar Dois Voos"</strong> e{' '}
                    <strong>"Exportar Relatório de Vegetação"</strong> (PDF/PNG/JPG).
                  </li>
                  <li>
                    <strong>Analisar o terreno:</strong> aba <strong>"Análise de Terreno"</strong> →
                    selecionar o MDE → <strong>"Gerar Mapas e Relatório de Terreno"</strong> →{' '}
                    <strong>"Exportar Relatórios Agora"</strong> (PNG/JPG).
                  </li>
                  <li>
                    <strong>Sincronizar:</strong> preencher URL, e-mail, talha (exatamente como
                    cadastrada) e data do voo → <strong>"Sincronizar com o Painel Web"</strong>.
                  </li>
                  <li>
                    <strong>Acompanhar no painel:</strong> conferir alertas e a evolução dos índices
                    a cada novo voo.
                  </li>
                </ol>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* 3. ANÁLISE DE TERRENO */}
        <TabsContent value="terreno" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Mountain className="size-5 text-emerald-600" aria-hidden="true" />
                <h2>Como Usar a Análise de Terreno (MDE → declividade, drenagem e terraços)</h2>
              </CardTitle>
              <CardDescription>
                Gera mapas de declividade (classes Embrapa), rede de drenagem (D8/Strahler) e
                comportamento de terraços, com relatório de mapa em A4 paisagem exportável em PNG ou
                JPG.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6 text-sm">
              <div className="rounded-lg bg-emerald-600/5 p-4 border border-emerald-600/20 space-y-1">
                <p className="font-semibold text-foreground text-sm">
                  O que você precisa antes de começar: um MDE do talhão
                </p>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  A Análise de Terreno parte de um <strong>MDE (Modelo Digital de Elevação)</strong>{' '}
                  — um raster em que o valor de cada pixel é a altitude do terreno. Você não precisa
                  de sensor especial: o MDE é gerado por fotogrametria a partir das mesmas fotos do
                  drone, em programas como <strong>WebODM</strong> (gratuito) ou{' '}
                  <strong>Agisoft Metashape</strong> (etapa "Digital Elevation Model"). Exporte o
                  MDE como <strong>GeoTIFF</strong> e guarde-o junto do ortomosaico RGB.
                </p>
              </div>

              <div className="space-y-4">
                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Layers className="size-4 text-primary" aria-hidden="true" />
                    Passo 1 — Selecione o MDE na aba "Análise de Terreno"
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Instalado o plugin (versão 1.4.0 ou superior), abra-o no QGIS: a janela tem a
                    aba <strong>"Análise de Terreno"</strong>. No campo{' '}
                    <strong>Raster de elevação (MDE)</strong>, selecione o GeoTIFF do MDE do talhão
                    carregado no projeto — use o botão <strong>"Atualizar Lista de Camadas"</strong>{' '}
                    se ele não aparecer na lista.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <Cpu className="size-4 text-primary" aria-hidden="true" />
                    Passo 2 — Ajuste os parâmetros e gere os mapas
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Ajuste os dois parâmetros de cálculo:
                  </p>
                  <ul className="list-disc list-inside text-xs text-muted-foreground leading-relaxed space-y-1">
                    <li>
                      <strong>Área mínima de drenagem (ha):</strong> tamanho da área de contribuição
                      necessária para formar um canal — o padrão é <strong>0,50 ha</strong>; aumente
                      em regiões muito secas para reduzir canais espúrios.
                    </li>
                    <li>
                      <strong>Equidistância das curvas de nível (m):</strong> intervalo vertical
                      entre as curvas — o padrão é <strong>5 m</strong>; use{' '}
                      <strong>1 m em terreno plano</strong>, para que as curvas apareçam.
                    </li>
                  </ul>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Clique em <strong>"Gerar Mapas e Relatório de Terreno"</strong>. O plugin
                    calcula, em segundos: a <strong>declividade</strong> classificada nas cinco
                    classes Embrapa (plano, suave ondulado, ondulado, forte ondulado e montanhoso,
                    com percentual de área de cada classe); a <strong>rede de drenagem</strong> pelo
                    método D8 com hierarquia de Strahler (córregos por ordem, com cor e espessura
                    crescentes, incluindo nascentes); e o{' '}
                    <strong>comportamento dos terraços</strong>, indicando onde a água fica retida e
                    onde transborda. As três camadas entram estilizadas no projeto do QGIS.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2">
                  <h3 className="font-semibold text-sm flex items-center gap-2">
                    <FileText className="size-4 text-primary" aria-hidden="true" />
                    Passo 3 — Exporte os relatórios em PNG ou JPG
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Com as camadas geradas, clique em <strong>
                      "Exportar Relatórios Agora"
                    </strong> e
                    escolha a pasta de destino. O plugin monta automaticamente um{' '}
                    <strong>relatório A4 paisagem</strong> por tema (declividade, drenagem e
                    terraços), com cabeçalho (título e nome do talhão), legenda com os percentuais,
                    rosa dos ventos, barra de escala, carimbo de dados e rodapé. Os arquivos PNG/JPG
                    são gravados em{' '}
                    <code>.qgis_agricultura_precisao\agricultura_precisao_terreno</code> (na pasta
                    do seu usuário) quando você aceita o destino sugerido — prontos para impressão
                    ou envio.
                  </p>
                </div>
              </div>

              <div className="rounded-lg bg-muted/60 p-4 space-y-2 border">
                <div className="flex items-center gap-2 font-semibold text-xs text-foreground">
                  <HelpCircle className="size-4 text-primary" aria-hidden="true" />
                  <span>Como interpretar o relatório:</span>
                </div>
                <ul className="list-disc list-inside text-xs text-muted-foreground leading-relaxed space-y-1">
                  <li>
                    <strong>Declividade:</strong> áreas "forte ondulado" e "montanhoso" pedem
                    terraços ou cultivo em nível; "plano" e "suave ondulado" permitem operação
                    mecanizada normal.
                  </li>
                  <li>
                    <strong>Drenagem:</strong> canais de ordem Strahler alta concentram o escoamento
                    — pontos de atenção para erosão e para dimensionamento de terraços.
                  </li>
                  <li>
                    <strong>Terraços:</strong> onde o relatório indica "água transbordada", o
                    terraço está subdimensionado para a chuva da região.
                  </li>
                </ul>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* 5. TEORIA DOS ÍNDICES */}
        <TabsContent value="indices" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">
                <h2>Fundamentos dos Índices de Vegetação Visíveis (RGB)</h2>
              </CardTitle>
              <CardDescription>
                Como monitorar vigor vegetativo sem a necessidade de câmeras multiespectrais de alto
                custo
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="rounded-lg border p-4 space-y-2 bg-card">
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-primary">
                      VARI (Visible Atmospherically Resistant Index)
                    </h3>
                    <Badge variant="outline">Mais Utilizado</Badge>
                  </div>
                  <div className="rounded bg-muted p-2 font-mono text-xs">
                    (Verde - Vermelho) / (Verde + Vermelho - Azul)
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Desenvolvido por Gitelson et al. (2002), foi projetado para estimar a fração de
                    cobertura vegetal verde com o mínimo de interferência da atmosfera e
                    luminosidade do dia.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2 bg-card">
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-emerald-600">ExG (Excess Green Index)</h3>
                    <Badge variant="outline">Contraste com Solo</Badge>
                  </div>
                  <div className="rounded bg-muted p-2 font-mono text-xs">
                    2 * Verde - Vermelho - Azul
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Proposto por Woebbecke et al. (1995), o ExG amplifica fortemente o pico de
                    reflectância da clorofila verde suprimindo o solo, palha e detritos. Ideal para
                    identificar falhas de emergência em pós-plantio.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2 bg-card">
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-teal-600">GLI (Green Leaf Index)</h3>
                    <Badge variant="outline">Folhas Sadias</Badge>
                  </div>
                  <div className="rounded bg-muted p-2 font-mono text-xs">
                    (2*Verde - Vermelho - Azul) / (2*Verde + Vermelho + Azul)
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Proposto por Louhaichi et al. (2001), varia entre -1 e +1. Valores positivos
                    indicam tecido foliar viçoso, enquanto valores negativos ou próximos de zero
                    indicam solo nú ou vegetação morta/estressada.
                  </p>
                </div>

                <div className="rounded-lg border p-4 space-y-2 bg-card">
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-green-700">TGI (Triangular Greenness Index)</h3>
                    <Badge variant="outline">Clorofila / N</Badge>
                  </div>
                  <div className="rounded bg-muted p-2 font-mono text-xs">
                    Verde - 0.39 * Vermelho - 0.61 * Azul
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Criado por Hunt et al. (2013), simula a área triangular do espectro no visível e
                    tem alta correlação com a concentração de nitrogênio foliar e fotossíntese ativa
                    no dossel.
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* 5. INTEGRAÇÃO HTTP (API) E SIMULADOR */}
        <TabsContent value="integracao" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">
                <h2>Endpoint de Envio de Resultados (REST API)</h2>
              </CardTitle>
              <CardDescription>
                Especificação da rota HTTP utilizada pelo plugin no QGIS e scripts automatizados
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div className="space-y-2">
                <span className="text-xs font-semibold text-muted-foreground">
                  URL do Endpoint:
                </span>
                <div className="flex items-center gap-2">
                  <code className="flex-1 rounded bg-muted p-2 font-mono text-xs overflow-x-auto">
                    POST {backendUrl}/backend/v1/plugin-resultados
                  </code>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      copyToClipboard(`${backendUrl}/backend/v1/plugin-resultados`, 'endpoint-url')
                    }
                  >
                    {copied === 'endpoint-url' ? (
                      <Check className="size-4 text-primary" />
                    ) : (
                      <Copy className="size-4" />
                    )}
                  </Button>
                </div>
              </div>

              <div className="space-y-2">
                <span className="text-xs font-semibold text-muted-foreground">
                  Exemplo de Payload JSON:
                </span>
                <div className="relative">
                  <pre className="rounded-lg bg-black/90 p-3 text-[11px] text-emerald-400 font-mono overflow-x-auto">
                    {`{
  "user_email": "jhonblackoretorno@gmail.com",
  "talha_nome": "Talhão 01 - Soja Norte",
  "data_voo": "2025-02-27",
  "vari": 0.46,
  "exg": 0.62,
  "gli": 0.35,
  "tgi": 0.55,
  "versao_plugin": "1.4.0",
  "raster_nome": "ortomosaico_rgb_dji.tif"
}`}
                  </pre>
                  <Button
                    size="icon"
                    variant="ghost"
                    className="absolute right-2 top-2 size-7 text-white/70 hover:text-white hover:bg-white/10"
                    aria-label="Copiar JSON de exemplo"
                    onClick={() =>
                      copyToClipboard(
                        JSON.stringify(
                          {
                            user_email: 'jhonblackoretorno@gmail.com',
                            talha_nome: 'Talhão 01 - Soja Norte',
                            data_voo: '2025-02-27',
                            vari: 0.46,
                            exg: 0.62,
                            gli: 0.35,
                            tgi: 0.55,
                            versao_plugin: '1.4.0',
                            raster_nome: 'ortomosaico_rgb_dji.tif',
                          },
                          null,
                          2,
                        ),
                        'json-exemplo',
                      )
                    }
                  >
                    {copied === 'json-exemplo' ? (
                      <Check className="size-3.5" />
                    ) : (
                      <Copy className="size-3.5" />
                    )}
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Simulador Interativo do Plugin QGIS */}
          <Card className="border-sky-500/30 bg-sky-500/5">
            <CardHeader>
              <div className="flex items-center gap-2">
                <Terminal className="size-5 text-sky-600" aria-hidden="true" />
                <CardTitle className="text-base">
                  <h2>Simulador Interativo de Envio do QGIS</h2>
                </CardTitle>
              </div>
              <CardDescription>
                Simule exatamente o que o plugin do QGIS faz ao clicar no botão "Sincronizar com o
                Painel Web". O resultado enviado aparecerá instantaneamente no Painel e no histórico
                da Talha!
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSimulateHttpSend} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="sim-talha">Identificação da Talha</Label>
                    <Input
                      id="sim-talha"
                      value={testTalhaNome}
                      onChange={(e) => setTestTalhaNome(e.target.value)}
                      placeholder="Nome do talhão"
                      required
                    />
                  </div>

                  <div className="grid grid-cols-4 gap-2">
                    <div className="space-y-1.5">
                      <Label htmlFor="sim-vari" className="text-xs">
                        VARI
                      </Label>
                      <Input
                        id="sim-vari"
                        value={testVari}
                        onChange={(e) => setTestVari(e.target.value)}
                        required
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="sim-exg" className="text-xs">
                        ExG
                      </Label>
                      <Input
                        id="sim-exg"
                        value={testExg}
                        onChange={(e) => setTestExg(e.target.value)}
                        required
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="sim-gli" className="text-xs">
                        GLI
                      </Label>
                      <Input
                        id="sim-gli"
                        value={testGli}
                        onChange={(e) => setTestGli(e.target.value)}
                        required
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="sim-tgi" className="text-xs">
                        TGI
                      </Label>
                      <Input
                        id="sim-tgi"
                        value={testTgi}
                        onChange={(e) => setTestTgi(e.target.value)}
                        required
                      />
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-2">
                  <Button
                    type="submit"
                    disabled={simulating}
                    className="bg-sky-600 hover:bg-sky-700 text-white"
                  >
                    <Send className="mr-2 size-4" aria-hidden="true" />
                    {simulating ? 'Enviando Simulação...' : 'Disparar Envio HTTP (Simular QGIS)'}
                  </Button>
                  <Button asChild variant="outline" size="sm">
                    <Link to="/">Conferir no Painel</Link>
                  </Button>
                </div>

                {simResult && (
                  <div className="mt-4 space-y-1">
                    <span className="text-xs font-semibold text-muted-foreground">
                      Resposta da API:
                    </span>
                    <pre className="rounded bg-black/90 p-3 font-mono text-xs text-green-400 overflow-x-auto">
                      {simResult}
                    </pre>
                  </div>
                )}
              </form>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
