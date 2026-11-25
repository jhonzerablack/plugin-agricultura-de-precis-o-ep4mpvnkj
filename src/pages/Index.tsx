import React, { useEffect, useState } from 'react'
import CardAlertasAtivos from '@/components/CardAlertasAtivos'
import { Link } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'
import {
  listTalhas,
  listAnalises,
  listPluginResultados,
  type TalhaRecord,
  type AnaliseRecord,
  type PluginResultadoRecord,
} from '@/services/api'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  Sprout,
  MapPin,
  UploadCloud,
  Download,
  BookOpen,
  ArrowRight,
  TrendingUp,
  Cpu,
  Layers,
  Calendar,
  AlertCircle,
  RefreshCw,
} from 'lucide-react'

export default function Index() {
  const { isAuthenticated, user } = useAuth()
  const [talhas, setTalhas] = useState<TalhaRecord[]>([])
  const [analises, setAnalises] = useState<AnaliseRecord[]>([])
  const [pluginResultados, setPluginResultados] = useState<PluginResultadoRecord[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    document.title = 'Painel de Agricultura de Precisão | AgroRGB QGIS'
    loadDashboardData()
  }, [isAuthenticated])

  const loadDashboardData = async () => {
    setLoading(true)
    try {
      if (isAuthenticated) {
        const [t, a, p] = await Promise.all([listTalhas(), listAnalises(), listPluginResultados()])
        setTalhas(t)
        setAnalises(a)
        setPluginResultados(p)
      } else {
        setTalhas([])
        setAnalises([])
        setPluginResultados([])
      }
    } catch (err) {
      console.error('Erro ao carregar dados do painel:', err)
    } finally {
      setLoading(false)
    }
  }

  // Estatísticas agregadas
  const totalArea = talhas.reduce((acc, curr) => acc + (Number(curr.area) || 0), 0)
  const mediaVari =
    analises.length > 0
      ? (analises.reduce((acc, c) => acc + (Number(c.vari) || 0), 0) / analises.length).toFixed(3)
      : '0.00'

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
      {/* Banner / Hero Principal */}
      <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-primary/95 via-primary to-emerald-900 p-6 text-primary-foreground shadow-xl sm:p-8">
        <div className="relative z-10 max-w-3xl space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold backdrop-blur">
            <Cpu className="size-3.5" aria-hidden="true" />
            <span>Plugin QGIS 3.x Integrado + Drones RGB</span>
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-4xl">
            Monitoramento de Vegetação com Drones RGB
          </h1>
          <p className="text-sm text-primary-foreground/90 sm:text-base leading-relaxed">
            Cadastre suas talhas agrícolas, processe ortomosaicos RGB com os índices{' '}
            <strong>VARI</strong>, <strong>ExG</strong>, <strong>GLI</strong> e <strong>TGI</strong>
            , e receba automaticamente os cálculos enviados direto do QGIS.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Button asChild variant="secondary" className="font-semibold shadow">
              <Link to="/analises/nova">
                <UploadCloud className="mr-2 size-4" aria-hidden="true" />
                Nova Análise Web
              </Link>
            </Button>
            <Button
              asChild
              variant="outline"
              className="bg-white/10 border-white/20 text-white hover:bg-white/20"
            >
              <Link to="/download-plugin">
                <Download className="mr-2 size-4" aria-hidden="true" />
                Baixar Plugin QGIS (.zip)
              </Link>
            </Button>
            <Button asChild variant="ghost" className="text-white hover:bg-white/10">
              <Link to="/documentacao">
                <BookOpen className="mr-2 size-4" aria-hidden="true" />
                Ver Documentação
              </Link>
            </Button>
          </div>
        </div>
      </section>

      {!isAuthenticated && (
        <Card className="border-amber-500/30 bg-amber-500/5">
          <CardContent className="flex flex-col sm:flex-row items-center justify-between gap-4 p-6">
            <div className="flex items-center gap-3">
              <AlertCircle className="size-6 text-amber-600 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold text-foreground">Você ainda não está conectado</p>
                <p className="text-xs text-muted-foreground">
                  Entre ou crie uma conta para salvar talhas, análises e receber resultados
                  sincronizados do QGIS.
                </p>
              </div>
            </div>
            <Button asChild size="sm">
              <Link to="/login">Entrar / Criar Conta</Link>
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Cards de Métricas e Resumo */}
      <section
        aria-label="Métricas Principais"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Talhas Monitoradas
            </CardTitle>
            <MapPin className="size-4 text-primary" aria-hidden="true" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{talhas.length}</div>
            <p className="text-xs text-muted-foreground mt-1">
              Área total: <strong>{totalArea.toFixed(1)} ha</strong>
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Análises Realizadas
            </CardTitle>
            <UploadCloud className="size-4 text-emerald-600" aria-hidden="true" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{analises.length}</div>
            <p className="text-xs text-muted-foreground mt-1">Fotos RGB analisadas na web</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Resultados do QGIS
            </CardTitle>
            <Cpu className="size-4 text-sky-600" aria-hidden="true" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{pluginResultados.length}</div>
            <p className="text-xs text-muted-foreground mt-1">Transmitidos via HTTP pelo plugin</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2 space-y-0">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Média Geral VARI
            </CardTitle>
            <TrendingUp className="size-4 text-primary" aria-hidden="true" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-primary">{mediaVari}</div>
            <p className="text-xs text-muted-foreground mt-1">Índice de cobertura fotossintética</p>
          </CardContent>
        </Card>
      </section>

      {/* Alertas de Saúde da Lavoura */}
      {!isAuthenticated ? null : <CardAlertasAtivos />}

      {/* Grid: Talhas Cadastradas e Últimos Resultados do Plugin */}
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
        {/* Talhas Cadastradas */}
        <Card className="flex flex-col">
          <CardHeader className="flex flex-row items-center justify-between pb-4">
            <div>
              <CardTitle className="text-lg">
                <h2>Talhas Cadastradas</h2>
              </CardTitle>
              <CardDescription>Áreas em monitoramento de vigor vegetativo</CardDescription>
            </div>
            <Button asChild size="sm" variant="outline">
              <Link to="/talhas">
                Gerenciar
                <ArrowRight className="ml-1 size-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent className="flex-1">
            {loading ? (
              <div className="py-8 text-center text-sm text-muted-foreground">
                Carregando talhas...
              </div>
            ) : talhas.length === 0 ? (
              <div className="rounded-lg border border-dashed p-6 text-center">
                <Sprout className="mx-auto size-8 text-muted-foreground/60 mb-2" />
                <p className="text-sm font-medium">Nenhuma talha cadastrada ainda.</p>
                <p className="text-xs text-muted-foreground mt-1 mb-4">
                  Cadastre seus talhões de cultivo para iniciar o acompanhamento.
                </p>
                <Button asChild size="sm">
                  <Link to="/talhas">Cadastrar Primeira Talha</Link>
                </Button>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead scope="col">Nome</TableHead>
                      <TableHead scope="col">Cultura</TableHead>
                      <TableHead scope="col">Área (ha)</TableHead>
                      <TableHead scope="col" className="text-right">
                        Ação
                      </TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {talhas.slice(0, 5).map((t) => (
                      <TableRow key={t.id}>
                        <TableCell className="font-semibold text-foreground">{t.nome}</TableCell>
                        <TableCell>
                          <Badge variant="outline">{t.cultura}</Badge>
                        </TableCell>
                        <TableCell>{Number(t.area).toFixed(1)} ha</TableCell>
                        <TableCell className="text-right">
                          <Button asChild variant="ghost" size="sm">
                            <Link
                              to={`/talhas?edit=${t.id}`}
                              aria-label={`Ver detalhes da talha ${t.nome}`}
                            >
                              Ver
                            </Link>
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Últimos Resultados Recebidos do Plugin QGIS */}
        <Card className="flex flex-col">
          <CardHeader className="flex flex-row items-center justify-between pb-4">
            <div>
              <CardTitle className="text-lg">
                <h2>Últimos Resultados do QGIS</h2>
              </CardTitle>
              <CardDescription>Sincronizações automáticas via API HTTP</CardDescription>
            </div>
            <Button
              variant="ghost"
              size="icon"
              onClick={loadDashboardData}
              aria-label="Atualizar resultados do plugin"
              className="text-muted-foreground"
            >
              <RefreshCw className="size-4" />
            </Button>
          </CardHeader>
          <CardContent className="flex-1">
            {loading ? (
              <div className="py-8 text-center text-sm text-muted-foreground">
                Carregando sincronizações...
              </div>
            ) : pluginResultados.length === 0 ? (
              <div className="rounded-lg border border-dashed p-6 text-center">
                <Cpu className="mx-auto size-8 text-muted-foreground/60 mb-2" />
                <p className="text-sm font-medium">Nenhum resultado recebido do QGIS ainda.</p>
                <p className="text-xs text-muted-foreground mt-1 mb-4">
                  Instale o plugin no QGIS 3.x e envie os cálculos de ortomosaicos RGB para esta
                  tela.
                </p>
                <Button asChild size="sm" variant="outline">
                  <Link to="/download-plugin">Ver Como Instalar</Link>
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                {pluginResultados.slice(0, 4).map((res) => {
                  const dataFormatada = res.data_voo
                    ? new Date(res.data_voo).toLocaleDateString('pt-BR')
                    : 'Data não informada'
                  return (
                    <div
                      key={res.id}
                      className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border bg-card p-3.5 transition-all hover:border-primary/40 shadow-sm"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-sm">
                            {res.talha_nome || res.expand?.talha?.nome || 'Talha não identificada'}
                          </span>
                          <Badge
                            variant="secondary"
                            className="text-[10px] bg-sky-500/10 text-sky-700 dark:text-sky-400"
                          >
                            QGIS v{res.versao_plugin || '1.0'}
                          </Badge>
                        </div>
                        <div className="flex items-center gap-2 text-xs text-muted-foreground">
                          <Calendar className="size-3" aria-hidden="true" />
                          <span>Voo: {dataFormatada}</span>
                          {res.raster_nome && (
                            <span className="truncate max-w-[180px]">• {res.raster_nome}</span>
                          )}
                        </div>
                      </div>

                      <div className="grid grid-cols-4 gap-2 text-center text-xs">
                        <div className="rounded bg-muted/60 p-1">
                          <div className="text-[10px] text-muted-foreground font-semibold">
                            VARI
                          </div>
                          <div className="font-bold text-primary">
                            {Number(res.vari).toFixed(3)}
                          </div>
                        </div>
                        <div className="rounded bg-muted/60 p-1">
                          <div className="text-[10px] text-muted-foreground font-semibold">ExG</div>
                          <div className="font-bold">{Number(res.exg).toFixed(1)}</div>
                        </div>
                        <div className="rounded bg-muted/60 p-1">
                          <div className="text-[10px] text-muted-foreground font-semibold">GLI</div>
                          <div className="font-bold">{Number(res.gli).toFixed(3)}</div>
                        </div>
                        <div className="rounded bg-muted/60 p-1">
                          <div className="text-[10px] text-muted-foreground font-semibold">TGI</div>
                          <div className="font-bold">{Number(res.tgi).toFixed(1)}</div>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Seção de Análises Recentes Realizadas na Web ou no Plugin */}
      <section aria-label="Análises Recentes" className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold tracking-tight">Histórico de Análises Recentes</h2>
            <p className="text-xs text-muted-foreground">
              Acompanhamento detalhado das análises realizadas na web e integradas ao histórico
            </p>
          </div>
          <Button asChild size="sm">
            <Link to="/analises/nova">
              <UploadCloud className="mr-2 size-4" aria-hidden="true" />
              Nova Análise
            </Link>
          </Button>
        </div>

        {analises.length === 0 ? (
          <Card>
            <CardContent className="py-10 text-center">
              <Layers
                className="mx-auto size-10 text-muted-foreground/60 mb-3"
                aria-hidden="true"
              />
              <p className="text-base font-semibold">Nenhuma análise registrada ainda</p>
              <p className="text-xs text-muted-foreground max-w-sm mx-auto mt-1 mb-4">
                Envie uma foto de drone RGB para calcular os índices VARI, ExG, GLI e TGI
                instantaneamente.
              </p>
              <Button asChild>
                <Link to="/analises/nova">Criar Análise Agora</Link>
              </Button>
            </CardContent>
          </Card>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {analises.slice(0, 6).map((item) => {
              const dt = item.data ? new Date(item.data).toLocaleDateString('pt-BR') : ''
              return (
                <Card
                  key={item.id}
                  className="overflow-hidden hover:border-primary/50 transition-all flex flex-col"
                >
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between">
                      <Badge
                        variant={item.origem === 'plugin_qgis' ? 'secondary' : 'default'}
                        className="text-[11px]"
                      >
                        {item.origem === 'plugin_qgis' ? 'Via Plugin QGIS' : 'Análise Web'}
                      </Badge>
                      <span className="text-xs text-muted-foreground">{dt}</span>
                    </div>
                    <CardTitle className="text-base mt-2">
                      <Link
                        to={`/analises/${item.id}`}
                        className="hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
                      >
                        {item.expand?.talha?.nome || 'Talha monitorada'}
                      </Link>
                    </CardTitle>
                    <CardDescription className="line-clamp-1 text-xs">
                      {item.observacoes || 'Sem observações adicionais'}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="mt-auto pt-2">
                    <div className="grid grid-cols-4 gap-1 rounded-md bg-muted/50 p-2 text-center text-xs">
                      <div>
                        <span className="text-[10px] text-muted-foreground block">VARI</span>
                        <strong className="text-primary">{Number(item.vari).toFixed(3)}</strong>
                      </div>
                      <div>
                        <span className="text-[10px] text-muted-foreground block">ExG</span>
                        <strong>{Number(item.exg).toFixed(1)}</strong>
                      </div>
                      <div>
                        <span className="text-[10px] text-muted-foreground block">GLI</span>
                        <strong>{Number(item.gli).toFixed(3)}</strong>
                      </div>
                      <div>
                        <span className="text-[10px] text-muted-foreground block">TGI</span>
                        <strong>{Number(item.tgi).toFixed(1)}</strong>
                      </div>
                    </div>
                    <Button asChild variant="outline" size="sm" className="w-full mt-3">
                      <Link to={`/analises/${item.id}`}>Ver Detalhes e Índices</Link>
                    </Button>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        )}
      </section>
    </div>
  )
}
