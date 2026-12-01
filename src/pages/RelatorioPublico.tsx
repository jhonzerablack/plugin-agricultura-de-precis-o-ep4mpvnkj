import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { Download, FileText, Loader2, AlertTriangle, ArrowLeft } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { getErrorMessage } from '@/lib/pocketbase/errors'

interface Compartilhamento {
  id: string
  talhao: string
  data: string
  versao: string
  pdf: string
  criado: string
}

/**
 * Página pública de visualização de um relatório PDF compartilhado pelo plugin QGIS.
 * Não exige login: o PDF chega em base64 pela rota GET /backend/v1/plugin-compartilhamentos/:id.
 */
export default function RelatorioPublico() {
  const { id } = useParams<{ id: string }>()
  const [compartilhamento, setCompartilhamento] = useState<Compartilhamento | null>(null)
  const [pdfUrl, setPdfUrl] = useState<string | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [carregando, setCarregando] = useState(true)

  useEffect(() => {
    if (!id) return
    let url: string | null = null
    let cancelado = false

    const carregar = async () => {
      setCarregando(true)
      setErro(null)
      try {
        const baseUrl = import.meta.env.VITE_POCKETBASE_URL
        const resposta = await fetch(`${baseUrl}/backend/v1/plugin-compartilhamentos/${id}`)
        if (!resposta.ok) {
          if (resposta.status === 404) {
            throw new Error(
              'Relatório não encontrado — o link pode ter sido revogado ou digitado errado.',
            )
          }
          throw new Error(`Erro ao buscar o relatório (HTTP ${resposta.status}).`)
        }
        const dados = (await resposta.json()) as Compartilhamento
        if (cancelado) return
        setCompartilhamento(dados)
        const bytes = Uint8Array.from(atob(dados.pdf), (c) => c.charCodeAt(0))
        const blob = new Blob([bytes], { type: 'application/pdf' })
        url = URL.createObjectURL(blob)
        setPdfUrl(url)
      } catch (e: unknown) {
        if (!cancelado) setErro(getErrorMessage(e))
      } finally {
        if (!cancelado) setCarregando(false)
      }
    }

    carregar()
    return () => {
      cancelado = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [id])

  const baixarPdf = () => {
    if (!pdfUrl || !compartilhamento) return
    const a = document.createElement('a')
    a.href = pdfUrl
    const nome = `relatorio-${(compartilhamento.talhao || 'talhao').replace(/[^\w-]+/g, '_')}.pdf`
    a.download = nome
    document.body.appendChild(a)
    a.click()
    a.remove()
  }

  const dataFormatada = compartilhamento?.data
    ? new Date(compartilhamento.data + 'T00:00:00').toLocaleDateString('pt-BR', {
        day: '2-digit',
        month: 'long',
        year: 'numeric',
      })
    : ''

  return (
    <div className="min-h-dvh bg-muted/40 flex flex-col">
      <header className="border-b bg-background">
        <div className="mx-auto max-w-5xl px-4 py-3 flex items-center gap-3">
          <FileText className="h-5 w-5 text-primary shrink-0" aria-hidden />
          <div className="min-w-0 flex-1">
            <h1 className="text-sm font-semibold truncate">
              Relatório de Vegetação
              {compartilhamento?.talhao ? ` — Talhão ${compartilhamento.talhao}` : ''}
            </h1>
            <p className="text-xs text-muted-foreground truncate">
              Compartilhado via plugin QGIS Agricultura de Precisão
              {compartilhamento?.data ? ` · ${dataFormatada}` : ''}
              {compartilhamento?.versao ? ` · plugin v${compartilhamento.versao}` : ''}
            </p>
          </div>
          {pdfUrl && (
            <Button size="sm" onClick={baixarPdf}>
              <Download className="h-4 w-4 mr-1" aria-hidden />
              Baixar PDF
            </Button>
          )}
          <Button asChild variant="ghost" size="sm">
            <Link to="/">
              <ArrowLeft className="h-4 w-4 mr-1" aria-hidden />
              Painel
            </Link>
          </Button>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-5xl px-4 py-6">
        {carregando && (
          <Card>
            <CardContent className="flex flex-col items-center gap-3 py-16">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" aria-hidden />
              <p className="text-sm text-muted-foreground">Carregando relatório…</p>
            </CardContent>
          </Card>
        )}

        {!carregando && erro && (
          <Card>
            <CardContent className="flex flex-col items-center gap-3 py-16 text-center">
              <AlertTriangle className="h-8 w-8 text-destructive" aria-hidden />
              <p className="text-sm font-medium">{erro}</p>
              <Button asChild variant="outline" size="sm">
                <Link to="/">
                  <ArrowLeft className="h-4 w-4 mr-1" aria-hidden />
                  Voltar ao Painel
                </Link>
              </Button>
            </CardContent>
          </Card>
        )}

        {!carregando && !erro && pdfUrl && (
          <div className="rounded-lg border bg-background overflow-hidden">
            <iframe
              src={pdfUrl}
              title="Relatório PDF de vegetação"
              className="w-full h-[calc(100dvh-8rem)] min-h-[24rem]"
            />
          </div>
        )}
      </main>
    </div>
  )
}
