import React, { useEffect, useState } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { VERSAO_PLUGIN, generateClientSidePluginZip, formatarTamanhoKB } from '@/lib/plugin-bundle'
import {
  Download,
  FolderArchive,
  CheckCircle2,
  FileCode,
  ShieldCheck,
  Cpu,
  ArrowRight,
  Mountain,
  Loader2,
  Flame,
  GitCompare,
  FileText,
} from 'lucide-react'
import { toast } from 'sonner'
import { Link } from 'react-router-dom'

export default function DownloadPlugin() {
  React.useEffect(() => {
    document.title = 'Download do Plugin QGIS 3.x | AgroRGB'
  }, [])

  const [downloading, setDownloading] = useState(false)
  // Tamanho real do pacote (Blob.size), medido ao montar o ZIP no navegador
  const [tamanhoPacote, setTamanhoPacote] = useState<number | null>(null)
  const [medindoTamanho, setMedindoTamanho] = useState(true)

  useEffect(() => {
    let ativo = true
    // Mede o tamanho real do ZIP montando-o em memória (sem baixar)
    generateClientSidePluginZip()
      .then((blob) => {
        if (ativo) setTamanhoPacote(blob.size)
      })
      .catch(() => {
        // Mantém null: a UI mostra "a medir..." em vez de uma estimativa fixa
      })
      .finally(() => {
        if (ativo) setMedindoTamanho(false)
      })
    return () => {
      ativo = false
    }
  }, [])

  const handleDownloadZip = async () => {
    setDownloading(true)
    try {
      // O zip é montado no navegador a partir dos arquivos-fonte reais do plugin
      // (public/plugin_qgis/agricultura_precisao/), garantindo conteúdo completo.
      const blob = await generateClientSidePluginZip()
      setTamanhoPacote(blob.size)

      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'agricultura_precisao_qgis.zip'
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)

      toast.success(`Download do pacote do plugin v${VERSAO_PLUGIN} iniciado com sucesso!`)
    } catch (err) {
      console.error('Falha ao gerar o pacote do plugin:', err)
      toast.error('Erro ao montar o pacote do plugin. Verifique sua conexão e tente novamente.')
    } finally {
      setDownloading(false)
    }
  }

  const arquivosNoPacote = [
    {
      nome: 'metadata.txt',
      desc: `Metadados oficiais do plugin (v${VERSAO_PLUGIN}) e compatibilidade com QGIS 3.10 a 4.x`,
    },
    {
      nome: '__init__.py',
      desc: 'Ponto de entrada e registro da fábrica de classes (classFactory)',
    },
    { nome: 'plugin.py', desc: 'Integração com barra de ferramentas e menus do QGIS' },
    {
      nome: 'dialog.py',
      desc: 'Janela principal com as abas "Índices de Vegetação" e "Análise de Terreno"',
    },
    {
      nome: 'terreno_dialog.py',
      desc: 'Aba "Análise de Terreno": seleção do MDE, geração das camadas e do relatório',
    },
    {
      nome: 'vegetacao_dialog.py',
      desc: 'Seção 4 da aba Índices: mapa de calor, comparação de voos, estatísticas e relatórios (v1.4.0)',
    },
    {
      nome: 'mapa_calor.py',
      desc: 'Mapa de calor dos índices (raster verde-amarelo-vermelho por talhão)',
    },
    {
      nome: 'historico.py',
      desc: 'Histórico local de voos (talha + data + índices) para a comparação',
    },
    {
      nome: 'relatorio_vegetacao.py',
      desc: 'Relatório de vegetação e comparativo de voos em PDF/PNG/JPG',
    },
    {
      nome: 'relatorio_tabela.py',
      desc: 'Tabela comparativa de índices entre dois voos com variação',
    },
    {
      nome: 'indices.py',
      desc: 'Algoritmos NumPy de cálculo dos índices VARI, ExG, GLI e TGI (normalizados de -1 a 1)',
    },
    {
      nome: 'terreno.py',
      desc: 'Núcleo da análise: declividade Embrapa, drenagem D8/Strahler e terraços',
    },
    {
      nome: 'camadas_resultado.py',
      desc: 'Camadas de resultado estilizadas (declividade, drenagem, terraços)',
    },
    {
      nome: 'relatorio_mapa.py',
      desc: 'Relatório de mapa A4 com cabeçalho, legenda, norte, escala e carimbo',
    },
    { nome: 'README.md', desc: 'Guia de instalação rápida e documentação em português' },
    { nome: 'icon.svg', desc: 'Ícone oficial do plugin para a barra do QGIS' },
  ]

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
      {/* Cabeçalho */}
      <div>
        <div className="flex items-center gap-2 mb-2">
          <Badge variant="outline" className="border-primary text-primary text-xs">
            Versão Estável {VERSAO_PLUGIN}
          </Badge>
          <Badge variant="secondary" className="text-xs">
            Compatível com QGIS 3.10 a 4.x
          </Badge>
        </div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          Download do Plugin para QGIS 3.x / 4.x
        </h1>
        <p className="text-sm text-muted-foreground mt-1 max-w-3xl">
          Baixe o pacote oficial instalável manualmente no QGIS. O plugin processa ortomosaicos RGB
          de drones (índices VARI, ExG, GLI e TGI — normalizados de -1 a 1), gera{' '}
          <strong className="text-foreground">mapa de calor dos índices</strong>,{' '}
          <strong className="text-foreground">comparação entre dois voos</strong> e{' '}
          <strong className="text-foreground">relatório de vegetação em PDF/PNG/JPG</strong> (v
          {VERSAO_PLUGIN}), e também a Análise de Terreno a partir do MDE: declividade nas classes
          Embrapa, rede de drenagem D8/Strahler, comportamento de terraços e relatório de mapa com
          cabeçalho, legenda, norte e escala.
        </p>
      </div>

      {/* Card de Download em Destaque */}
      <Card className="border-2 border-primary/40 bg-gradient-to-b from-primary/5 via-card to-card shadow-lg">
        <CardContent className="flex flex-col sm:flex-row items-center justify-between gap-6 p-6 sm:p-8">
          <div className="space-y-3 text-center sm:text-left">
            <div className="flex items-center justify-center sm:justify-start gap-3">
              <div className="flex size-12 items-center justify-center rounded-xl bg-primary text-primary-foreground">
                <FolderArchive className="size-6" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-xl font-extrabold text-foreground">
                  agricultura_precisao_qgis.zip
                </h2>
                <p className="text-xs text-muted-foreground">
                  Pacote ZIP pronto para instalação pelo menu "Instalar a partir do ZIP" do QGIS
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-center sm:justify-start gap-4 text-xs text-muted-foreground pt-1">
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                100% em Português
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Índices VARI, ExG, GLI e TGI normalizados
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Recusa MDE/DEM na aba de índices (v1.1.3)
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Compatível com QGIS 4.2 (v{VERSAO_PLUGIN})
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Sincronização com retry e aviso de firewall/proxy
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Análise de Terreno (MDE)
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Sincronização HTTP Automática
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Autor: Jhonata Mendes Alves
              </span>
            </div>
          </div>

          <div className="flex flex-col gap-2 w-full sm:w-auto shrink-0">
            <Button
              size="lg"
              onClick={handleDownloadZip}
              disabled={downloading}
              className="font-bold shadow-md h-12 px-6"
            >
              <Download className="mr-2 size-5" aria-hidden="true" />
              {downloading ? 'Baixando Arquivo...' : 'Baixar Plugin (.zip)'}
            </Button>
            <span className="text-[11px] text-center text-muted-foreground" aria-live="polite">
              {tamanhoPacote !== null
                ? `Tamanho do pacote: ${formatarTamanhoKB(tamanhoPacote)}`
                : medindoTamanho
                  ? 'Medindo tamanho do pacote...'
                  : 'Tamanho indisponível no momento'}
            </span>
          </div>
        </CardContent>
      </Card>

      {/* Correções da v1.4.0 (patch QGIS 3.x) — Linhas Operacionais, Plantas Daninhas e janela com rolagem */}
      <Card className="border-sky-600/30 bg-sky-600/5">
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <ShieldCheck className="size-5 text-sky-600" aria-hidden="true" />
            Corrigido na v{VERSAO_PLUGIN}: Linhas Operacionais, Plantas Daninhas e janela do plugin
          </CardTitle>
          <CardDescription>
            Falhas reportadas por usuários no QGIS 3.x (Windows), todas corrigidas:
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          <p>
            • <strong className="text-foreground">Linhas Operacionais:</strong> a geração das linhas
            de plantio e pulverização falhava com "QgsGeometry.fromRect(): argument 1 has unexpected
            type 'float'" — o retângulo de recorte agora é montado com um <code>QgsRectangle</code>{' '}
            único e as linhas aparecem no mapa, com os totais de hectares e espaçamento no
            relatório.
          </p>
          <p>
            • <strong className="text-foreground">Linhas Operacionais (2ª correção):</strong> as
            linhas de pulverização falhavam com "A file system object called
            '...linhas_operacionais.gpkg' already exists" — o GeoPackage agora é recriado com
            sobrescrita (e camada recriada com <code>OVERWRITE=YES</code>), então gerar de novo na
            mesma pasta nunca falha. E o traçado ganhou o padrão agronômico: as linhas de plantio{' '}
            <strong className="text-foreground">seguem o nível do terreno</strong> (curvadas pelo
            MDE do projeto, quando houver) e respeitam uma{' '}
            <strong className="text-foreground">bordadura sem plantio</strong> nas margens do talhão
            (3 m padrão, configurável na janela antes de gerar).
          </p>
          <p>
            • <strong className="text-foreground">Plantas Daninhas:</strong> a detecção falhava com
            o erro de broadcast do numpy ("operands could not be broadcast together with shapes
            (596,591) (596,596) (596,591)") — a soma móvel que calcula a média/desvio local agora
            recorta a imagem integral com a mesma forma da matriz e a demarcação das áreas aparece
            no mapa.
          </p>
          <p>
            • <strong className="text-foreground">Janela do plugin:</strong> em telas de notebook,
            os controles do fim (Compartilhar PDF, Cultura/Estágio, Fechar) ficavam fora da tela — a
            janela agora é redimensionável (com botão de maximizar) e as duas abas rolam dentro de
            uma <code>QScrollArea</code>: todo o conteúdo fica acessível em qualquer tamanho de
            tela.
          </p>
        </CardContent>
      </Card>

      {/* Novidades da v1.4.0 — saídas vetoriais, comparativo N voos e rótulo completo */}
      <Card className="border-emerald-600/30 bg-emerald-600/5">
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <Flame className="size-5 text-emerald-600" aria-hidden="true" />
            Novo na v{VERSAO_PLUGIN}: mapa de calor, comparação de voos e relatório de vegetação
          </CardTitle>
          <CardDescription>
            A aba Índices de Vegetação ganhou a seção "4. Mapas de Calor, Comparação de Voos e
            Relatórios", com três botões novos:
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          <p>
            • <Flame className="mr-1 inline size-4 text-emerald-600" aria-hidden="true" />
            <strong className="text-foreground">
              Gerar Mapa de Calor do Índice Selecionado:
            </strong>{' '}
            raster colorido (vermelho → amarelo → verde) do índice escolhido (VARI, ExG, GLI e/ou
            TGI) sobre o talhão, gravado em subpasta de execução própria e adicionado ao projeto.
          </p>
          <p>
            • <GitCompare className="mr-1 inline size-4 text-emerald-600" aria-hidden="true" />
            <strong className="text-foreground">Comparar Dois Voos (Série Temporal):</strong>{' '}
            relatório comparativo entre dois voos do histórico local (registrado a cada cálculo
            bem-sucedido, até 10 voos): dois mapas de calor lado a lado + tabela com os 4 índices
            nas duas datas e a variação (↑ melhora / ↓ piora). Os mapas ficam guardados na sessão —
            se o QGIS fechar entre voos, gere o mapa de cada voo novamente antes de comparar.
          </p>
          <p>
            • <FileText className="mr-1 inline size-4 text-emerald-600" aria-hidden="true" />
            <strong className="text-foreground">
              Exportar Relatório de Vegetação (PDF/PNG):
            </strong>{' '}
            PDF ou imagem (PNG/JPG) do "Mapa de Saúde da Vegetação" do índice escolhido, com tabela
            de estatísticas por índice (mínimo, máximo, média, desvio-padrão e mediana), legenda com
            % da área e hectares por faixa de vigor, resumo interpretativo ciente da cultura e
            estágio (ex.: ExG/TGI negativos no início do ciclo = solo exposto entre linhas), barra
            de escala e carimbo de dados.
          </p>
        </CardContent>
      </Card>

      {/* Novidades da v1.1.8 — camada de drenagem válida e desenhada */}
      <Card className="border-amber-500/30 bg-amber-500/5">
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <ShieldCheck className="size-5 text-amber-600" aria-hidden="true" />
            Novo na v{VERSAO_PLUGIN}: canais de drenagem agora aparecem desenhados
          </CardTitle>
          <CardDescription>
            Correções de robustez e de compatibilidade reportadas por usuários no QGIS 4.2
            (Windows):
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          <p>
            • <strong className="text-foreground">Corrigido na v1.1.8:</strong> a camada "Rede de
            drenagem (Strahler)" nascia <strong className="text-foreground">inválida</strong>{' '}
            (triângulo de alerta no painel de Camadas) e os canais não apareciam — nem no mapa do
            QGIS nem no relatório exportado (que mostrava só o MDE em cinza). A URI da camada
            vetorial em memória usava o tipo curto <code>Line</code>, que o QGIS 4.x não reconhece
            ao ler a fonte (só aceita nomes WKB exatos, como <code>LineString</code>). Agora a
            camada é criada com <code>LineString</code> e validada antes de entrar no projeto: as
            linhas azuis dos canais aparecem sobre o relevo, no canvas e no relatório, com a
            estilização por ordem Strahler (0.26/0.48/0.70 mm) — no QGIS 3.x e no 4.x. A limpeza de
            execuções antigas também passou a proteger explicitamente a pasta da geração em
            andamento.
          </p>
          <p>
            • <strong className="text-foreground">Corrigido na v1.1.7:</strong> a rede de drenagem
            (D8 + Strahler) aparecia com{' '}
            <strong className="text-foreground">"0,00 km em 1 trecho(s)"</strong> mesmo em terreno
            com relevo — o cálculo da ordem dos canais lia a ordem dos trechos a montante antes de
            tê-la calculado, rebaixava os canais à ordem 0 e os removia da rede. Agora as ordens são
            calculadas da nascente para a foz e o resumo traz a extensão real em km. Quando a rede
            sai muito curta ou vazia, o resumo sugere explicitamente reduzir a área mínima de
            contribuição (ex.: teste 0,10 ha, 0,05 ha…).
          </p>
          <p>
            • <strong className="text-foreground">Corrigido na v1.1.6:</strong> gerar os mapas de
            terreno uma <strong className="text-foreground">segunda vez</strong> não falha mais com
            "Deleting ... declividade_embrapa.tif failed: Permission denied" no Windows — a camada
            antiga carregada no projeto travava o TIFF da geração anterior. Agora cada execução
            grava em uma <strong className="text-foreground">subpasta própria com data/hora</strong>{' '}
            (ex.: <code>execucao_20261126_111430</code>): nada é apagado para gerar de novo, as
            gerações não se misturam, o resumo e o rodapé da aba apontam para a pasta da geração
            atual, e a limpeza de arquivos antigos nunca falha a análise (no máximo, aparece um
            aviso no resumo).
          </p>
          <p>
            • <strong className="text-foreground">Corrigido na exportação (v1.1.5):</strong> clicar
            em "Exportar Relatórios Agora" não falha mais no QGIS 4.2 com "'QgsLayoutItemShape'
            object has no attribute 'setFillColor'" — a coloração das faixas e do carimbo do
            relatório agora usa o helper compatível com Qt6 (qt_compat.py) e segue funcionando no
            QGIS 3.x.
          </p>
          <p>
            • <strong className="text-foreground">Corrigido na v1.1.4:</strong> a geração de mapas
            de terreno não falha mais com "QgsRasterShader(): argument 1 has unexpected type" — a
            estilização dos rasters de declividade usa a API compatível com Qt6 e segue funcionando
            no QGIS 3.x.
          </p>
          <p>
            • <strong className="text-foreground">Sincronização com retry (v1.1.4):</strong> o envio
            ao Painel Web tenta 2 vezes, usa timeout de 30 s e respeita o proxy do sistema. Falhas
            de rede ganham mensagem explicativa (firewall/proxy corporativo) com orientação, em vez
            do erro SSL cru.
          </p>
          <p>
            •{' '}
            <strong className="text-foreground">Camada validada antes de calcular (v1.1.3):</strong>{' '}
            se o raster selecionado tiver menos de 3 bandas (ex.: um MDE/DEM de 1 banda cinza), o
            plugin <strong className="text-foreground">recusa o cálculo</strong> e pede o
            ortomosaico RGB do drone (3 bandas: R, G, B).
          </p>
          <p>
            • <strong className="text-foreground">Ortomosaicos primeiro na lista:</strong> no
            ComboBox de camadas, os rasters RGB aparecem no topo e os demais ficam marcados como
            "não usar p/ índices RGB" — sem deixar de aparecer, porque a aba Análise de Terreno
            precisa do MDE.
          </p>
          <p>
            • <strong className="text-foreground">"0 pixels válidos" é falha:</strong> se nenhum
            pixel válido for analisado, o plugin mostra um aviso de erro com orientação, em vez de
            um diálogo de sucesso enganoso.
          </p>
        </CardContent>
      </Card>

      {/* Recurso — Análise de Terreno */}
      <Card className="border-emerald-600/30 bg-emerald-600/5">
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <Mountain className="size-5 text-emerald-600" aria-hidden="true" />
            Análise de Terreno (MDE)
          </CardTitle>
          <CardDescription>
            A partir de um MDE (modelo digital de elevação) do talhão, o plugin gera três mapas em
            formato de relatório, prontos para impressão ou apresentação:
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-3">
          <div className="space-y-1">
            <p className="font-semibold text-foreground">Declividade (classes Embrapa)</p>
            <p className="text-xs text-muted-foreground">
              Plano, suave ondulado, ondulado, forte ondulado e montanhoso — com percentual de área
              por classe e curvas de nível.
            </p>
          </div>
          <div className="space-y-1">
            <p className="font-semibold text-foreground">Rede de drenagem (D8 / Strahler)</p>
            <p className="text-xs text-muted-foreground">
              Direção e acumulação de fluxo com hierarquia Strahler: cor e espessura por ordem de
              canal, incluindo nascentes.
            </p>
          </div>
          <div className="space-y-1">
            <p className="font-semibold text-foreground">Comportamento dos terraços</p>
            <p className="text-xs text-muted-foreground">
              Classifica cada terraço como água retida ou transbordada, com percentuais no relatório
              final.
            </p>
          </div>
        </CardContent>
        <CardContent className="pt-0">
          <p className="text-xs text-muted-foreground">
            Cada relatório sai em A4 paisagem com cabeçalho (título e talhão), legenda com
            percentuais, rosa dos ventos, barra de escala, carimbo de dados e rodapé — exportável em{' '}
            <strong>PNG</strong> ou <strong>JPG</strong>. Veja o passo a passo na página{' '}
            <Link
              to="/documentacao"
              className="font-medium text-primary underline underline-offset-2"
            >
              Documentação
            </Link>
            .
          </p>
        </CardContent>
      </Card>

      {/* Conteúdo do Pacote ZIP */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">
            <h2>Arquivos Incluídos no Pacote .zip</h2>
          </CardTitle>
          <CardDescription>
            Estrutura padronizada de complementos Python para QGIS 3.x
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="divide-y rounded-md border">
            {arquivosNoPacote.map((arq) => (
              <div key={arq.nome} className="flex items-center justify-between p-3.5 text-sm">
                <div className="flex items-center gap-3">
                  <FileCode className="size-4 text-primary shrink-0" aria-hidden="true" />
                  <code className="font-semibold text-foreground text-xs sm:text-sm">
                    {arq.nome}
                  </code>
                </div>
                <span className="text-xs text-muted-foreground text-right">{arq.desc}</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Prévia dos Próximos Passos */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Cpu className="size-5 text-primary" aria-hidden="true" />
              Como Instalar no QGIS?
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs text-muted-foreground">
            <ol className="list-decimal list-inside space-y-2">
              <li>Abra o QGIS 3.x em seu computador.</li>
              <li>
                Acesse o menu <strong>Complementos</strong> &gt;{' '}
                <strong>Gerenciar e Instalar Complementos...</strong>
              </li>
              <li>
                Clique na aba <strong>Instalar a partir do ZIP</strong>.
              </li>
              <li>
                Selecione o arquivo baixado <code>agricultura_precisao_qgis.zip</code> e confirme.
              </li>
            </ol>
            <Button asChild variant="outline" size="sm" className="w-full mt-2">
              <Link to="/documentacao">
                Ver Guia de Instalação Completo
                <ArrowRight className="ml-1 size-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <ShieldCheck className="size-5 text-emerald-600" aria-hidden="true" />
              Requisitos de Sistema
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-muted-foreground leading-relaxed">
            <p>
              • <strong>Autor:</strong> Jhonata Mendes Alves.
            </p>
            <p>
              • <strong>Versão do QGIS:</strong> 3.10 ou superior, incluindo o QGIS 4.x (testado e
              homologado nas LTRs 3.22, 3.28 e 3.34).
            </p>
            <p>
              • <strong>Dependências Python:</strong> NumPy (já incluso por padrão na instalação
              oficial do QGIS).
            </p>
            <p>
              • <strong>Imagens Compatíveis:</strong> Ortomosaicos GeoTIFF, ECW, PNG ou JPG gerados
              por softwares como WebODM, Agisoft Metashape, Pix4D ou DJI Terra.
            </p>
            <p>
              • <strong>Conexão:</strong> Acesso à internet para envio dos resultados ao endpoint do
              Skip Cloud.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
