import { useEffect, useState } from 'react'
import { useAuth } from '@/context/AuthContext'
import {
  getLimiares,
  getLimiaresTalha,
  saveLimiares,
  saveLimiaresTalha,
  INDICES_DISPONIVEIS,
  ROTULO_INDICE,
  LIMIARES_PADRAO,
  type LimiarIndice,
} from '@/services/alertas'
import { listTalhas, type TalhaRecord } from '@/services/api'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Loader2, Settings2, Sprout, RotateCcw, Save } from 'lucide-react'
import { toast } from 'sonner'

type FormLimiares = Record<LimiarIndice, { atencao: string; critico: string }>

const LIMIARES_PADRAO_STR: FormLimiares = Object.fromEntries(
  Object.entries(LIMIARES_PADRAO).map(([k, v]) => [
    k,
    { atencao: String(v.atencao), critico: String(v.critico) },
  ]),
) as FormLimiares

function paraForm(regs: Record<LimiarIndice, { atencao: number; critico: number }>): FormLimiares {
  return Object.fromEntries(
    Object.entries(regs).map(([k, v]) => [
      k,
      { atencao: String(v.atencao), critico: String(v.critico) },
    ]),
  ) as FormLimiares
}

/** Página de configuração de limiares de índices de vegetação (global e por talhão). */
export default function Configuracoes() {
  const { isAuthenticated } = useAuth()
  const [talhas, setTalhas] = useState<TalhaRecord[]>([])
  const [talhaSelecionada, setTalhaSelecionada] = useState<string>('__global__')
  const [form, setForm] = useState<FormLimiares>(LIMIARES_PADRAO_STR)
  const [loading, setLoading] = useState(true)
  const [salvando, setSalvando] = useState(false)

  useEffect(() => {
    document.title = 'Configurações de Limiares | AgroRGB QGIS'
  }, [])

  useEffect(() => {
    if (!isAuthenticated) return
    listTalhas()
      .then(setTalhas)
      .catch(() => setTalhas([]))
  }, [isAuthenticated])

  // Carrega limiares (globais ou da talha) quando a seleção muda
  useEffect(() => {
    if (!isAuthenticated) return
    let cancelled = false
    setLoading(true)
    const carregar =
      talhaSelecionada === '__global__' ? getLimiares() : getLimiaresTalha(talhaSelecionada)
    carregar
      .then((r) => {
        if (!cancelled) setForm(paraForm(r))
      })
      .catch(() => {
        if (!cancelled) {
          setForm(LIMIARES_PADRAO_STR)
          toast.error('Erro ao carregar limiares. Usando os valores padrão.')
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [talhaSelecionada, isAuthenticated])

  const salvar = async () => {
    setSalvando(true)
    try {
      const limiares = Object.fromEntries(
        Object.entries(form).map(([k, v]) => [
          k,
          {
            atencao: Number(v.atencao.replace(',', '.')),
            critico: Number(v.critico.replace(',', '.')),
          },
        ]),
      ) as Record<LimiarIndice, { atencao: number; critico: number }>

      // Validação: crítico <= atenção
      for (const [indice, v] of Object.entries(limiares)) {
        if (Number.isNaN(v.atencao) || Number.isNaN(v.critico)) {
          toast.error(`Valor inválido para ${ROTULO_INDICE[indice as LimiarIndice]}.`)
          return
        }
        if (v.critico > v.atencao) {
          toast.error(
            `Em ${ROTULO_INDICE[indice as LimiarIndice]}, o limiar crítico não pode ser maior que o de atenção.`,
          )
          return
        }
      }

      if (talhaSelecionada === '__global__') {
        await saveLimiares(limiares)
      } else {
        await saveLimiaresTalha(talhaSelecionada, limiares)
      }
      toast.success(
        talhaSelecionada === '__global__'
          ? 'Limiares globais salvos com sucesso.'
          : 'Limiares da talha salvos com sucesso.',
      )
    } catch (err) {
      console.error(err)
      toast.error('Não foi possível salvar os limiares.')
    } finally {
      setSalvando(false)
    }
  }

  const restaurarPadrao = () => {
    setForm(LIMIARES_PADRAO_STR)
    toast.info('Valores padrão restaurados no formulário (salve para aplicar).')
  }

  const ehGlobal = talhaSelecionada === '__global__'

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl flex items-center gap-2">
          <Settings2 className="size-7 text-primary" aria-hidden="true" />
          Configurações de Limiares dos Índices
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Defina quando uma análise é considerada em atenção ou estado crítico. Esses limites
          controlam a geração automática de alertas de saúde da lavoura.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Escopo da configuração</CardTitle>
          <CardDescription>
            Configure globalmente (vale para todas as talhas) ou sobrescreva para uma talha
            específica.
          </CardDescription>
        </CardHeader>
        <CardContent className="max-w-md">
          <Label htmlFor="escopo-talha">Escopo</Label>
          <Select value={talhaSelecionada} onValueChange={setTalhaSelecionada}>
            <SelectTrigger id="escopo-talha" className="mt-1.5">
              <SelectValue placeholder="Selecione o escopo" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__global__">Global (todas as talhas)</SelectItem>
              {talhas.map((t) => (
                <SelectItem key={t.id} value={t.id}>
                  Talha: {t.nome}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            {ehGlobal ? (
              <Settings2 className="size-5 text-primary" aria-hidden="true" />
            ) : (
              <Sprout className="size-5 text-primary" aria-hidden="true" />
            )}
            {ehGlobal ? 'Limiares globais' : `Limiares da talha`}
          </CardTitle>
          <CardDescription>
            Índices normalizados de -1 a 1. Abaixo do limiar de atenção gera alerta de atenção;
            abaixo do limiar crítico gera alerta crítico. Se nenhum valor for configurado, os
            padrões sugeridos são usados automaticamente.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex items-center justify-center py-10 text-sm text-muted-foreground">
              <Loader2 className="mr-2 size-5 animate-spin text-primary" />
              Carregando limiares...
            </div>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault()
                salvar()
              }}
              className="space-y-6"
            >
              <div className="grid gap-4">
                {INDICES_DISPONIVEIS.map((indice) => (
                  <div key={indice} className="rounded-lg border p-4">
                    <p className="text-sm font-semibold mb-3">{ROTULO_INDICE[indice]}</p>
                    <div className="grid grid-cols-2 gap-4">
                      <div className="space-y-1.5">
                        <Label htmlFor={`${indice}-atencao`}>Limiar de atenção (≤)</Label>
                        <Input
                          id={`${indice}-atencao`}
                          inputMode="decimal"
                          type="text"
                          placeholder="0,30"
                          value={form[indice].atencao}
                          onChange={(e) =>
                            setForm((f) => ({
                              ...f,
                              [indice]: { ...f[indice], atencao: e.target.value },
                            }))
                          }
                        />
                      </div>
                      <div className="space-y-1.5">
                        <Label htmlFor={`${indice}-critico`}>Limiar crítico (≤)</Label>
                        <Input
                          id={`${indice}-critico`}
                          inputMode="decimal"
                          type="text"
                          placeholder="0,15"
                          value={form[indice].critico}
                          onChange={(e) =>
                            setForm((f) => ({
                              ...f,
                              [indice]: { ...f[indice], critico: e.target.value },
                            }))
                          }
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap gap-3">
                <Button type="submit" disabled={salvando}>
                  {salvando ? (
                    <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <Save className="mr-2 size-4" aria-hidden="true" />
                  )}
                  {salvando ? 'Salvando...' : 'Salvar limiares'}
                </Button>
                <Button type="button" variant="outline" onClick={restaurarPadrao}>
                  <RotateCcw className="mr-2 size-4" aria-hidden="true" />
                  Restaurar padrão
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
