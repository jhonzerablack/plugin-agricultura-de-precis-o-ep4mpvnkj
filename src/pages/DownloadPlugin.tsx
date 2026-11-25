import React, { useState } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { generateClientSidePluginZip } from '@/lib/plugin-bundle'
import {
  Download,
  FolderArchive,
  CheckCircle2,
  FileCode,
  ShieldCheck,
  Cpu,
  ArrowRight,
  ExternalLink,
} from 'lucide-react'
import { toast } from 'sonner'
import { Link } from 'react-router-dom'

export default function DownloadPlugin() {
  React.useEffect(() => {
    document.title = 'Download do Plugin QGIS 3.x | AgroRGB'
  }, [])

  const [downloading, setDownloading] = useState(false)

  const handleDownloadZip = async () => {
    setDownloading(true)
    try {
      // Tenta primeiro baixar o zip estático servido pela pasta pública
      const response = await fetch('/agricultura_precisao_qgis.zip')
      let blob: Blob
      if (response.ok && response.headers.get('content-type') !== 'text/html') {
        blob = await response.blob()
      } else {
        // Fallback robusto usando o gerador de ZIP cliente
        blob = generateClientSidePluginZip()
      }

      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'agricultura_precisao_qgis.zip'
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)

      toast.success('Download do pacote do plugin iniciado com sucesso!')
    } catch (err) {
      console.error('Falha ao baixar plugin:', err)
      // Garante o fallback
      try {
        const fallbackBlob = generateClientSidePluginZip()
        const url = URL.createObjectURL(fallbackBlob)
        const a = document.createElement('a')
        a.href = url
        a.download = 'agricultura_precisao_qgis.zip'
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        URL.revokeObjectURL(url)
        toast.success('Download do plugin concluído com sucesso!')
      } catch (e2) {
        toast.error('Erro ao gerar o arquivo de download do plugin.')
      }
    } finally {
      setDownloading(false)
    }
  }

  const arquivosNoPacote = [
    { nome: 'metadata.txt', desc: 'Metadados oficiais do plugin e compatibilidade com QGIS 3.x' },
    {
      nome: '__init__.py',
      desc: 'Ponto de entrada e registro da fábrica de classes (classFactory)',
    },
    { nome: 'plugin.py', desc: 'Integração com barra de ferramentas e menus do QGIS' },
    {
      nome: 'dialog.py',
      desc: 'Interface gráfica em PyQt com opções de cálculo e sincronização HTTP',
    },
    { nome: 'indices.py', desc: 'Algoritmos NumPy de cálculo dos índices VARI, ExG, GLI e TGI' },
    { nome: 'README.md', desc: 'Guia de instalação rápida e documentação em português' },
    { nome: 'icon.svg', desc: 'Ícone oficial do plugin para a barra do QGIS' },
  ]

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
      {/* Cabeçalho */}
      <div>
        <div className="flex items-center gap-2 mb-2">
          <Badge variant="outline" className="border-primary text-primary text-xs">
            Versão Estável 1.0.0
          </Badge>
          <Badge variant="secondary" className="text-xs">
            Compatível com QGIS 3.22 a 3.36+
          </Badge>
        </div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          Download do Plugin para QGIS 3.x
        </h1>
        <p className="text-sm text-muted-foreground mt-1 max-w-3xl">
          Baixe o pacote oficial instalável manualmente no QGIS. O plugin processa ortomosaicos RGB
          de drones e envia os índices calculados diretamente para o seu Painel Web.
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
                Índices VARI, ExG, GLI e TGI
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                Sincronização HTTP Automática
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
            <span className="text-[11px] text-center text-muted-foreground">
              Tamanho do pacote: ~25 KB
            </span>
          </div>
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
              • <strong>Versão do QGIS:</strong> 3.0 ou superior (testado e homologado nas LTRs
              3.22, 3.28 e 3.34).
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
