import React, { useEffect, useState, useRef } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import {
  getAnalise,
  listAnalises,
  deleteAnalise,
  getImageUrl,
  type AnaliseRecord,
} from '@/services/api'
import { generateVegetationMaskUrl } from '@/lib/indices-calculator'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import {
  ArrowLeft,
  Calendar,
  MapPin,
  Trash2,
  TrendingUp,
  Layers,
  Sparkles,
  Info,
  ExternalLink,
  Loader2,
} from 'lucide-react'
import { toast } from 'sonner'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'

export default function DetalheAnalise() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const [analise, setAnalise] = useState<AnaliseRecord | null>(null)
  const [historicoTalha, setHistoricoTalha] = useState<AnaliseRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [deleting, setDeleting] = useState(false)
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false)

  // Mapa falso ou máscara colorida de vegetação
  const [vegetationMapUrl, setVegetationMapUrl] = useState<string>('')
  const [selectedMapIndex, setSelectedMapIndex] = useState<'vari' | 'exg' | 'gli' | 'tgi'>('vari')
  const originalImgRef = useRef<HTMLImageElement>(null)

  useEffect(() => {
    if (id) {
      loadData(id)
    }
  }, [id])

  const loadData = async (analiseId: string) => {
    setLoading(true)
    try {
      const data = await getAnalise(analiseId)
      setAnalise(data)
      document.title = `Análise ${data.expand?.talha?.nome || ''} | AgroRGB`

      if (data.talha) {
        const hist = await listAnalises(data.talha)
        setHistoricoTalha(hist)
      }
    } catch (err) {
      console.error('Erro ao carregar análise:', err)
      toast.error('Não foi possível carregar os detalhes da análise.')
    } finally {
      setLoading(false)
    }
  }

  const handleDelete = async () => {
    if (!analise) return
    setDeleting(true)
    try {
      await deleteAnalise(analise.id)
      toast.success('Análise excluída com sucesso.')
      navigate('/')
    } catch (err) {
      toast.error('Erro ao excluir análise.')
    } finally {
      setDeleting(false)
      setDeleteDialogOpen(false)
    }
  }

  const handleImageLoaded = () => {
    if (originalImgRef.current) {
      try {
        const mask = generateVegetationMaskUrl(originalImgRef.current, selectedMapIndex)
        setVegetationMapUrl(mask)
      } catch (e) {
        console.warn('Não foi possível gerar mapa temático:', e)
      }
    }
  }

  const handleIndexMapChange = (type: 'vari' | 'exg' | 'gli' | 'tgi') => {
    setSelectedMapIndex(type)
    if (originalImgRef.current) {
      const mask = generateVegetationMaskUrl(originalImgRef.current, type)
      setVegetationMapUrl(mask)
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Loader2 className="size-6 animate-spin text-primary" aria-hidden="true" />
        <span className="ml-2 text-sm text-muted-foreground">
          Carregando detalhes da análise...
        </span>
      </div>
    )
  }

  if (!analise) {
    return (
      <div className="mx-auto max-w-xl py-12 text-center">
        <h1 className="text-xl font-bold">Análise não encontrada</h1>
        <p className="text-sm text-muted-foreground mt-2">
          O registro solicitado não existe ou foi removido.
        </p>
        <Button asChild className="mt-4">
          <Link to="/">Voltar ao Painel</Link>
        </Button>
      </div>
    )
  }

  const imageUrl = analise.imagem ? getImageUrl(analise) : ''
  const dataFormatada = analise.data ? new Date(analise.data).toLocaleDateString('pt-BR') : ''

  // Formata histórico para o gráfico de evolução temporal
  const chartData = historicoTalha
    .slice()
    .reverse()
    .map((item) => ({
      data: item.data ? new Date(item.data).toLocaleDateString('pt-BR') : '',
      vari: Number(item.vari),
      exg: Number(item.exg),
      gli: Number(item.gli),
      tgi: Number(item.tgi),
    }))

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      {/* Botão Voltar & Ações de Topo */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          <Button asChild variant="ghost" size="icon" aria-label="Voltar para a página anterior">
            <Link to="/">
              <ArrowLeft className="size-5" />
            </Link>
          </Button>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold tracking-tight sm:text-2xl">
                {analise.expand?.talha?.nome || 'Detalhes da Análise'}
              </h1>
              <Badge
                variant={analise.origem === 'plugin_qgis' ? 'secondary' : 'default'}
                className="text-xs"
              >
                {analise.origem === 'plugin_qgis' ? 'QGIS Plugin 3.x' : 'Web RGB'}
              </Badge>
            </div>
            <div className="flex items-center gap-3 text-xs text-muted-foreground mt-0.5">
              <span className="flex items-center gap-1">
                <Calendar className="size-3.5" aria-hidden="true" />
                Data do voo: {dataFormatada}
              </span>
              <span>•</span>
              <span className="flex items-center gap-1">
                <MapPin className="size-3.5" aria-hidden="true" />
                Cultura: {analise.expand?.talha?.cultura || 'Agrícola'}
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setDeleteDialogOpen(true)}
            className="text-destructive hover:bg-destructive/10"
          >
            <Trash2 className="mr-1.5 size-4" aria-hidden="true" />
            Excluir Análise
          </Button>
        </div>
      </div>

      {/* Grid de Índices Calculados */}
      <section aria-label="Valores dos Índices" className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Card className="border-primary/40 bg-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Índice VARI
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-extrabold text-primary">
              {Number(analise.vari).toFixed(3)}
            </div>
            <p className="text-[11px] text-muted-foreground mt-1">
              Fórmula: <code>(G - R) / (G + R - B)</code>
            </p>
            <p className="text-[10px] text-muted-foreground/80 mt-0.5">
              Sensível à fração de cobertura do dossel verde.
            </p>
          </CardContent>
        </Card>

        <Card className="border-emerald-500/30 bg-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Índice ExG (Excess Green)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-extrabold text-emerald-600">
              {Number(analise.exg).toFixed(2)}
            </div>
            <p className="text-[11px] text-muted-foreground mt-1">
              Fórmula: <code>2*G - R - B</code> <span className="text-[10px]">(normalizado)</span>
            </p>
            <p className="text-[10px] text-muted-foreground/80 mt-0.5">
              Destaca plantas verdes contra o solo e resíduos.
            </p>
          </CardContent>
        </Card>

        <Card className="border-teal-500/30 bg-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Índice GLI (Green Leaf)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-extrabold text-teal-600">
              {Number(analise.gli).toFixed(3)}
            </div>
            <p className="text-[11px] text-muted-foreground mt-1">
              Fórmula: <code>(2G - R - B) / (2G + R + B)</code>
            </p>
            <p className="text-[10px] text-muted-foreground/80 mt-0.5">
              Excelente correlação com folhas sadias e viçosas.
            </p>
          </CardContent>
        </Card>

        <Card className="border-green-600/30 bg-card">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Índice TGI (Triangular)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-extrabold text-green-700">
              {Number(analise.tgi).toFixed(2)}
            </div>
            <p className="text-[11px] text-muted-foreground mt-1">
              Fórmula: <code>G - 0.39*R - 0.61*B</code>{' '}
              <span className="text-[10px]">(normalizado)</span>
            </p>
            <p className="text-[10px] text-muted-foreground/80 mt-0.5">
              Estimativa do teor foliar de clorofila sem infravermelho.
            </p>
          </CardContent>
        </Card>
      </section>

      {/* Grid: Visualizador de Imagem / Mapa e Observações */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Painel de Visualização da Imagem */}
        <Card className="flex flex-col">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-base">
                <h2>Imagem de Drone e Mapa de Vegetação</h2>
              </CardTitle>
              {imageUrl && (
                <div className="flex gap-1">
                  {(['vari', 'exg', 'gli', 'tgi'] as const).map((idx) => (
                    <Button
                      key={idx}
                      type="button"
                      variant={selectedMapIndex === idx ? 'default' : 'outline'}
                      size="sm"
                      className="h-7 px-2 text-[11px] uppercase font-bold"
                      onClick={() => handleIndexMapChange(idx)}
                    >
                      {idx}
                    </Button>
                  ))}
                </div>
              )}
            </div>
            <CardDescription>
              Alternância entre ortofoto RGB original e mapa de vigor classificado
            </CardDescription>
          </CardHeader>
          <CardContent className="flex-1">
            {imageUrl ? (
              <div className="space-y-4">
                <Tabs defaultValue="original" className="w-full">
                  <TabsList className="grid w-full grid-cols-2">
                    <TabsTrigger value="original">RGB Original</TabsTrigger>
                    <TabsTrigger value="mapa">
                      Mapa de Vigor ({selectedMapIndex.toUpperCase()})
                    </TabsTrigger>
                  </TabsList>
                  <TabsContent value="original" className="mt-3">
                    <div className="overflow-hidden rounded-lg border bg-muted/20">
                      <img
                        ref={originalImgRef}
                        crossOrigin="anonymous"
                        src={imageUrl}
                        alt={`Imagem de drone do talhão ${analise.expand?.talha?.nome || ''}`}
                        onLoad={handleImageLoaded}
                        className="max-h-[380px] w-full object-contain"
                        width={600}
                        height={380}
                      />
                    </div>
                  </TabsContent>
                  <TabsContent value="mapa" className="mt-3">
                    <div className="overflow-hidden rounded-lg border bg-black/5 flex flex-col items-center justify-center min-h-[280px]">
                      {vegetationMapUrl ? (
                        <div className="space-y-2 w-full">
                          <img
                            src={vegetationMapUrl}
                            alt={`Mapa de vegetação ${selectedMapIndex.toUpperCase()}`}
                            className="max-h-[380px] w-full object-contain"
                            width={600}
                            height={380}
                          />
                          <div className="flex items-center justify-between px-2 text-[10px] text-muted-foreground">
                            <span>Baixo Vigor (Vermelho)</span>
                            <span>Médio (Amarelo)</span>
                            <span>Alto Vigor (Verde Escuro)</span>
                          </div>
                        </div>
                      ) : (
                        <div className="text-center p-6 text-sm text-muted-foreground">
                          Gerando mapa temático...
                        </div>
                      )}
                    </div>
                  </TabsContent>
                </Tabs>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center rounded-lg border border-dashed p-10 text-center text-muted-foreground">
                <Layers className="size-10 mb-2 opacity-50" aria-hidden="true" />
                <p className="text-sm font-semibold">Sem arquivo de imagem anexo</p>
                <p className="text-xs max-w-xs mt-1">
                  Esta análise foi calculada ou sincronizada sem upload direto da imagem binária no
                  painel.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Informações Agronômicas e Observações */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                <h2>Informações da Talha e Voo</h2>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Talhão Associado:</span>
                <span className="font-semibold text-foreground">
                  {analise.expand?.talha?.nome || 'Não vinculado'}
                </span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Cultura Agrícola:</span>
                <Badge variant="outline">{analise.expand?.talha?.cultura || '—'}</Badge>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Área Total da Talha:</span>
                <span>{analise.expand?.talha?.area ? `${analise.expand.talha.area} ha` : '—'}</span>
              </div>
              <div className="flex justify-between border-b pb-2">
                <span className="text-muted-foreground">Origem do Registro:</span>
                <span>
                  {analise.origem === 'plugin_qgis' ? 'Plugin QGIS 3.x (API)' : 'Upload Web'}
                </span>
              </div>
              <div className="pt-1">
                <span className="text-muted-foreground block text-xs font-semibold mb-1">
                  Observações e Laudo de Campo:
                </span>
                <p className="rounded-lg bg-muted/40 p-3 text-xs leading-relaxed text-foreground">
                  {analise.observacoes || 'Nenhuma observação informada no cadastro deste voo.'}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">
                <h2>Significado dos Índices RGB</h2>
              </CardTitle>
              <CardDescription>
                Critérios de interpretação para drones sem sensor multiespectral
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-xs text-muted-foreground leading-relaxed">
              <p>
                <strong>VARI (&gt; 0.3):</strong> Indicativo de bom fechamento de dossel e alta
                densidade de biomassa verde.
              </p>
              <p>
                <strong>ExG (&gt; 0.30):</strong> Forte contraste contra solo descoberto e palhada,
                facilitando detecção de falhas de plantio.
              </p>
              <p>
                <strong>GLI (0.2 a 0.5):</strong> Normalizado para folhas sadias, muito estável em
                diferentes horários de voo.
              </p>
              <p>
                <strong>TGI (&gt; 0.30):</strong> Altamente correlacionado ao teor de nitrogênio
                foliar e clorofila ativa.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Gráfico de Evolução Temporal da Talha */}
      {chartData.length > 1 && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-base">
                  <h2>Evolução Temporal dos Índices da Talha</h2>
                </CardTitle>
                <CardDescription>
                  Histórico comparativo dos voos realizados em {analise.expand?.talha?.nome}
                </CardDescription>
              </div>
              <TrendingUp className="size-5 text-primary" aria-hidden="true" />
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
                  <XAxis dataKey="data" className="text-xs" />
                  <YAxis className="text-xs" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'hsl(var(--card))',
                      borderColor: 'hsl(var(--border))',
                      borderRadius: '8px',
                    }}
                  />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="vari"
                    name="VARI"
                    stroke="#16a34a"
                    strokeWidth={2}
                    activeDot={{ r: 6 }}
                  />
                  <Line type="monotone" dataKey="gli" name="GLI" stroke="#0284c7" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Confirmação de Exclusão */}
      <AlertDialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Excluir registro desta análise?</AlertDialogTitle>
            <AlertDialogDescription>
              Esta ação removerá permanentemente os valores dos índices calculados e o registro de
              voo da talha.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleting}>Cancelar</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDelete}
              disabled={deleting}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deleting ? 'Excluindo...' : 'Sim, Excluir'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
