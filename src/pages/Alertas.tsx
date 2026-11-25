import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  listAlertas,
  resolverAlerta,
  ROTULO_INDICE,
  type AlertaRecord,
  type Severidade,
  type StatusAlerta,
} from '@/services/alertas'
import { useAuth } from '@/context/AuthContext'
import { listTalhas, type TalhaRecord } from '@/services/api'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { AlertTriangle, CheckCircle2, Loader2, BellRing, ExternalLink, Leaf } from 'lucide-react'
import { toast } from 'sonner'
import { useRealtime } from '@/hooks/use-realtime'

export default function Alertas() {
  const { user, isAuthenticated } = useAuth()
  const [alertas, setAlertas] = useState<AlertaRecord[]>([])
  const [talhas, setTalhas] = useState<TalhaRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [resolvendoId, setResolvendoId] = useState<string | null>(null)

  const [filtroStatus, setFiltroStatus] = useState<StatusAlerta | 'todos'>('ativo')
  const [filtroSeveridade, setFiltroSeveridade] = useState<Severidade | 'todas'>('todas')
  const [filtroTalha, setFiltroTalha] = useState<string>('todos')

  useEffect(() => {
    document.title = 'Alertas de Saúde da Lavoura | AgroRGB QGIS'
  }, [])

  const carregar = async () => {
    if (!isAuthenticated) {
      setAlertas([])
      setTalhas([])
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const [a, t] = await Promise.all([
        listAlertas({ status: 'todos', severidade: 'todas' }),
        listTalhas(),
      ])
      setAlertas(a)
      setTalhas(t)
    } catch (err) {
      console.error(err)
      toast.error('Erro ao carregar alertas.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    carregar()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated])

  // Atualização em tempo real quando novos alertas chegam (ex.: resultado do plugin)
  useRealtime<AlertaRecord>(
    'alertas',
    () => {
      carregar()
    },
    isAuthenticated,
  )

  const marcarResolvido = async (alerta: AlertaRecord) => {
    if (!user?.id) return
    setResolvendoId(alerta.id)
    try {
      await resolverAlerta(alerta.id, user.id)
      toast.success('Alerta marcado como resolvido.')
      carregar()
    } catch (err) {
      console.error(err)
      toast.error('Não foi possível resolver o alerta.')
    } finally {
      setResolvendoId(null)
    }
  }

  const filtrados = useMemo(() => {
    return alertas.filter(
      (a) =>
        (filtroStatus === 'todos' || a.status === filtroStatus) &&
        (filtroSeveridade === 'todas' || a.severidade === filtroSeveridade) &&
        (filtroTalha === 'todos' || a.talha === filtroTalha),
    )
  }, [alertas, filtroStatus, filtroSeveridade, filtroTalha])

  const contagemAtivos = useMemo(() => {
    const ativos = alertas.filter((a) => a.status === 'ativo')
    return {
      total: ativos.length,
      criticos: ativos.filter((a) => a.severidade === 'critico').length,
      atencoes: ativos.filter((a) => a.severidade === 'atencao').length,
    }
  }, [alertas])

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl flex items-center gap-2">
            <BellRing className="size-7 text-primary" aria-hidden="true" />
            Alertas de Saúde da Lavoura
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Gerados automaticamente quando os índices de vegetação de uma análise ficam abaixo dos
            limiares configurados.
          </p>
        </div>
        <Button asChild variant="outline">
          <Link to="/configuracoes">Configurar limiares</Link>
        </Button>
      </div>

      {/* Resumo */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="border-destructive/40 bg-destructive/5">
          <CardContent className="pt-6">
            <div className="flex items-center gap-3">
              <div className="flex size-11 items-center justify-center rounded-full bg-destructive/15">
                <AlertTriangle className="size-6 text-destructive" aria-hidden="true" />
              </div>
              <div>
                <p className="text-3xl font-extrabold text-destructive">
                  {contagemAtivos.criticos}
                </p>
                <p className="text-xs font-semibold text-muted-foreground">Críticos ativos</p>
              </div>
            </div>
          </CardContent>
        </Card>
        <Card className="border-amber-500/40 bg-amber-500/5">
          <CardContent className="pt-6">
            <div className="flex items-center gap-3">
              <div className="flex size-11 items-center justify-center rounded-full bg-amber-500/15">
                <AlertTriangle className="size-6 text-amber-600" aria-hidden="true" />
              </div>
              <div>
                <p className="text-3xl font-extrabold text-amber-600">{contagemAtivos.atencoes}</p>
                <p className="text-xs font-semibold text-muted-foreground">Atenções ativas</p>
              </div>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center gap-3">
              <div className="flex size-11 items-center justify-center rounded-full bg-primary/10">
                <Leaf className="size-6 text-primary" aria-hidden="true" />
              </div>
              <div>
                <p className="text-3xl font-extrabold text-primary">{contagemAtivos.total}</p>
                <p className="text-xs font-semibold text-muted-foreground">
                  Alertas ativos no total
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Filtros */}
      <div className="flex flex-col sm:flex-row gap-3">
        <Select
          value={filtroStatus}
          onValueChange={(v) => setFiltroStatus(v as StatusAlerta | 'todos')}
        >
          <SelectTrigger className="sm:w-[180px]" aria-label="Filtrar por status">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="todos">Todos os status</SelectItem>
            <SelectItem value="ativo">Ativos</SelectItem>
            <SelectItem value="resolvido">Resolvidos</SelectItem>
          </SelectContent>
        </Select>
        <Select
          value={filtroSeveridade}
          onValueChange={(v) => setFiltroSeveridade(v as Severidade | 'todas')}
        >
          <SelectTrigger className="sm:w-[200px]" aria-label="Filtrar por severidade">
            <SelectValue placeholder="Severidade" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="todas">Todas as severidades</SelectItem>
            <SelectItem value="critico">Crítico</SelectItem>
            <SelectItem value="atencao">Atenção</SelectItem>
          </SelectContent>
        </Select>
        <Select value={filtroTalha} onValueChange={setFiltroTalha}>
          <SelectTrigger className="sm:w-[260px]" aria-label="Filtrar por talha">
            <SelectValue placeholder="Talha" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="todos">Todas as talhas</SelectItem>
            {talhas.map((t) => (
              <SelectItem key={t.id} value={t.id}>
                {t.nome}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Lista */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Alertas ({filtrados.length})</CardTitle>
          <CardDescription>
            Clique em "Resolver" para marcar um alerta como tratado — o registro guarda quem e
            quando.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex items-center justify-center py-12 text-sm text-muted-foreground">
              <Loader2 className="mr-2 size-5 animate-spin text-primary" />
              Carregando alertas...
            </div>
          ) : filtrados.length === 0 ? (
            <div className="rounded-lg border border-dashed p-10 text-center">
              <CheckCircle2
                className="mx-auto size-10 text-emerald-500/70 mb-3"
                aria-hidden="true"
              />
              <p className="text-base font-semibold">Nenhum alerta encontrado</p>
              <p className="text-xs text-muted-foreground max-w-md mx-auto mt-1">
                Nenhum alerta corresponde aos filtros atuais. Novos alertas aparecem aqui
                automaticamente quando uma análise ou resultado do plugin apresentar índices baixos.
              </p>
            </div>
          ) : (
            <ul className="space-y-3">
              {filtrados.map((a) => {
                const talhaNome = a.expand?.talha?.nome ?? 'Talha'
                const critico = a.severidade === 'critico'
                const resolvido = a.status === 'resolvido'
                return (
                  <li
                    key={a.id}
                    className={
                      'rounded-xl border p-4 shadow-sm transition-colors ' +
                      (resolvido
                        ? 'border-border bg-muted/30 opacity-75'
                        : critico
                          ? 'border-destructive/40 bg-destructive/5'
                          : 'border-amber-500/40 bg-amber-500/5')
                    }
                  >
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                      <div className="flex items-start gap-3 min-w-0">
                        <div
                          className={
                            'mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-full ' +
                            (resolvido
                              ? 'bg-muted text-muted-foreground'
                              : critico
                                ? 'bg-destructive/15 text-destructive'
                                : 'bg-amber-500/15 text-amber-600')
                          }
                        >
                          {resolvido ? (
                            <CheckCircle2 className="size-5" aria-hidden="true" />
                          ) : (
                            <AlertTriangle className="size-5" aria-hidden="true" />
                          )}
                        </div>
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge
                              className={
                                critico && !resolvido
                                  ? 'bg-destructive text-white hover:bg-destructive'
                                  : 'bg-amber-500 text-white hover:bg-amber-500'
                              }
                            >
                              {critico ? 'Crítico' : 'Atenção'}
                            </Badge>
                            {resolvido && (
                              <Badge variant="secondary" className="gap-1">
                                <CheckCircle2 className="size-3" aria-hidden="true" />
                                Resolvido
                              </Badge>
                            )}
                            <Badge variant="outline">{ROTULO_INDICE[a.indice]}</Badge>
                            <span className="text-xs font-semibold text-foreground/80">
                              {talhaNome}
                            </span>
                          </div>
                          <p className="text-sm font-medium text-foreground">{a.mensagem}</p>
                          <p className="text-xs text-muted-foreground">
                            Valor medido: {a.valor_medido.toFixed(2).replace('.', ',')} · limiar{' '}
                            {a.limiar.toFixed(2).replace('.', ',')} ·{' '}
                            {a.data_analise
                              ? new Date(a.data_analise).toLocaleDateString('pt-BR')
                              : new Date(a.created).toLocaleDateString('pt-BR')}
                            {a.origem === 'plugin' ? ' · origem: plugin QGIS' : ' · origem: web'}
                          </p>
                          {resolvido && a.resolvido_em && (
                            <p className="text-xs text-muted-foreground">
                              Resolvido em {new Date(a.resolvido_em).toLocaleString('pt-BR')}
                              {a.expand?.resolvido_por?.name
                                ? ` por ${a.expand.resolvido_por.name}`
                                : ''}
                            </p>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <Button asChild variant="outline" size="sm">
                          <Link to={`/analises/${a.analise}`}>
                            <ExternalLink className="mr-1.5 size-3.5" aria-hidden="true" />
                            Ver análise
                          </Link>
                        </Button>
                        {!resolvido && (
                          <Button
                            size="sm"
                            onClick={() => marcarResolvido(a)}
                            disabled={resolvendoId === a.id}
                          >
                            {resolvendoId === a.id && (
                              <Loader2
                                className="mr-1.5 size-3.5 animate-spin"
                                aria-hidden="true"
                              />
                            )}
                            Resolver
                          </Button>
                        )}
                      </div>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
