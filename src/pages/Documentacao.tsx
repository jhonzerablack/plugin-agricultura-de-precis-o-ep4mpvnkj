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
  const [testExg, setTestExg] = useState('52.3')
  const [testGli, setTestGli] = useState('0.370')
  const [testTgi, setTestTgi] = useState('23.5')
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
      exg: parseFloat(testExg) || 50.0,
      gli: parseFloat(testGli) || 0.35,
      tgi: parseFloat(testTgi) || 22.0,
      versao_plugin: '1.0.0',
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
        <TabsList className="grid w-full grid-cols-2 md:grid-cols-4">
          <TabsTrigger value="instalacao">1. Instalação no QGIS</TabsTrigger>
          <TabsTrigger value="uso">2. Como Usar o Plugin</TabsTrigger>
          <TabsTrigger value="indices">3. Teoria dos Índices</TabsTrigger>
          <TabsTrigger value="integracao">4. Integração HTTP (API)</TabsTrigger>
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
                    <Send className="size-4 text-sky-600" aria-hidden="true" />
                    4. Sincronize com o Painel Web
                  </h3>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    Na seção 3 da janela do plugin, digite o seu e-mail cadastrado neste painel, o
                    nome da talha correspondente e a data em que o voo foi executado. Clique em{' '}
                    <strong>"Sincronizar com o Painel Web"</strong>.
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* 3. TEORIA DOS ÍNDICES */}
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

        {/* 4. INTEGRAÇÃO HTTP (API) E SIMULADOR */}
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
  "exg": 51.2,
  "gli": 0.35,
  "tgi": 22.8,
  "versao_plugin": "1.0.0",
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
                            exg: 51.2,
                            gli: 0.35,
                            tgi: 22.8,
                            versao_plugin: '1.0.0',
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
