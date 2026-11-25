import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listAlertas, type AlertaRecord } from '@/services/alertas'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { AlertTriangle, BellRing, CheckCircle2, Loader2 } from 'lucide-react'
import { useRealtime } from '@/hooks/use-realtime'

/**
 * Cartão de alertas ativos de saúde da lavoura para o Dashboard.
 * Mostra contagem por severidade (vermelho = crítico, âmbar = atenção)
 * e os 5 alertas mais recentes, com link para a análise de origem.
 */
export default function CardAlertasAtivos() {
  const [alertas, setAlertas] = useState<AlertaRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [erro, setErro] = useState(false)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    listAlertas({ status: 'todos' })
      .then((a) => {
        if (!cancelled) setAlertas(a)
      })
      .catch(() => {
        if (!cancelled) setErro(true)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  // Atualização em tempo real quando novos alertas chegam (ex.: resultado do plugin)
  useRealtime<AlertaRecord>('alertas', () => {
    listAlertas({ status: 'todos' })
      .then(setAlertas)
      .catch(() => {})
  })

  const ativos = alertas.filter((a) => a.status === 'ativo')
  const criticos = ativos.filter((a) => a.severidade === 'critico')
  const atencoes = ativos.filter((a) => a.severidade === 'atencao')

  return (
    <Card className="border-primary/30">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BellRing className="size-5 text-primary" aria-hidden="true" />
            <CardTitle className="text-lg">Alertas de Saúde da Lavoura</CardTitle>
          </div>
          <Button asChild variant="outline" size="sm">
            <Link to="/alertas">Ver todos</Link>
          </Button>
        </div>
        <CardDescription>
          Gerados automaticamente quando os índices de vegetação ficam abaixo dos limiares
          configurados.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="flex items-center justify-center py-8 text-sm text-muted-foreground">
            <Loader2 className="mr-2 size-5 animate-spin text-primary" />
            Carregando alertas...
          </div>
        ) : erro ? (
          <div className="rounded-lg border border-dashed p-6 text-center text-sm text-muted-foreground">
            Não foi possível carregar os alertas. Entre na sua conta para visualizá-los.
          </div>
        ) : ativos.length === 0 ? (
          <div className="rounded-lg border border-dashed p-6 text-center">
            <CheckCircle2 className="mx-auto size-8 text-emerald-500/70 mb-2" aria-hidden="true" />
            <p className="text-sm font-semibold">Nenhum alerta ativo no momento</p>
            <p className="text-xs text-muted-foreground mt-1">
              Todas as talhas estão com índices de vegetação dentro dos limites configurados.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-destructive/10 px-3 py-1 text-xs font-semibold text-destructive">
                <AlertTriangle className="size-3.5" aria-hidden="true" />
                {criticos.length} {criticos.length === 1 ? 'crítico' : 'críticos'}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/10 px-3 py-1 text-xs font-semibold text-amber-600">
                <AlertTriangle className="size-3.5" aria-hidden="true" />
                {atencoes.length} {atencoes.length === 1 ? 'atenção' : 'atenções'}
              </span>
            </div>
            <ul className="space-y-2">
              {ativos.slice(0, 5).map((a) => {
                const critico = a.severidade === 'critico'
                return (
                  <li key={a.id}>
                    <Link
                      to={`/analises/${a.analise}`}
                      className={
                        'flex items-start gap-3 rounded-lg border p-3 transition-colors hover:bg-muted/40 ' +
                        (critico
                          ? 'border-destructive/40 bg-destructive/5'
                          : 'border-amber-500/40 bg-amber-500/5')
                      }
                    >
                      <div
                        className={
                          'mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full ' +
                          (critico
                            ? 'bg-destructive/15 text-destructive'
                            : 'bg-amber-500/15 text-amber-600')
                        }
                      >
                        <AlertTriangle className="size-4" aria-hidden="true" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-foreground leading-snug">
                          {a.expand?.talha?.nome ?? 'Talha'}: {a.mensagem}
                        </p>
                        <p className="text-xs text-muted-foreground mt-0.5">
                          {new Date(a.created).toLocaleDateString('pt-BR')} ·{' '}
                          {critico ? 'Severidade: crítica' : 'Severidade: atenção'}
                        </p>
                      </div>
                    </Link>
                  </li>
                )
              })}
            </ul>
            {ativos.length > 5 && (
              <p className="text-xs text-muted-foreground text-center">
                Exibindo 5 de {ativos.length} alertas ativos.{' '}
                <Link to="/alertas" className="font-semibold text-primary underline">
                  Ver todos
                </Link>
              </p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
