import React, { useEffect, useState, useRef } from 'react'
import { useNavigate, useSearchParams, Link } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'
import { listTalhas, createAnalise, type TalhaRecord } from '@/services/api'
import { calculateRGBIndicesFromImage, type CalculatedIndices } from '@/lib/indices-calculator'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Progress } from '@/components/ui/progress'
import {
  UploadCloud,
  FileImage,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Sparkles,
  Info,
} from 'lucide-react'
import { toast } from 'sonner'

export default function NovaAnalise() {
  const { isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const preselectedTalhaId = searchParams.get('talha') || ''

  const [talhas, setTalhas] = useState<TalhaRecord[]>([])
  const [selectedTalha, setSelectedTalha] = useState<string>(preselectedTalhaId)
  const [dataAnalise, setDataAnalise] = useState<string>(new Date().toISOString().substring(0, 10))
  const [observacoes, setObservacoes] = useState('')

  // Arquivo e pré-visualização
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string>('')
  const [calculating, setCalculating] = useState(false)
  const [calculatedIndices, setCalculatedIndices] = useState<CalculatedIndices | null>(null)
  const [saving, setSaving] = useState(false)

  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    document.title = 'Nova Análise de Drone RGB | AgroRGB QGIS'
    loadTalhas()
  }, [])

  const loadTalhas = async () => {
    try {
      const data = await listTalhas()
      setTalhas(data)
      if (!selectedTalha && data.length > 0) {
        setSelectedTalha(data[0].id)
      }
    } catch (err) {
      console.error('Erro ao carregar talhas:', err)
    }
  }

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    setSelectedFile(file)
    const url = URL.createObjectURL(file)
    setPreviewUrl(url)
    setCalculatedIndices(null)

    // Inicia cálculo automático dos índices no navegador
    setCalculating(true)
    try {
      toast.info('Processando imagem e calculando índices VARI, ExG, GLI e TGI...')
      const indices = await calculateRGBIndicesFromImage(file)
      setCalculatedIndices(indices)
      toast.success('Cálculo dos índices de vegetação concluído com sucesso!')
    } catch (err) {
      console.error('Erro no cálculo:', err)
      toast.error('Não foi possível processar os índices desta imagem.')
    } finally {
      setCalculating(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!selectedTalha) {
      toast.error('Selecione uma talha para associar à análise.')
      return
    }

    if (!selectedFile || !calculatedIndices) {
      toast.error('Selecione uma imagem de drone RGB para cálculo dos índices.')
      return
    }

    setSaving(true)
    try {
      const formData = new FormData()
      formData.append('talha', selectedTalha)
      formData.append('data', `${dataAnalise} 12:00:00.000Z`)
      formData.append('vari', calculatedIndices.vari.toString())
      formData.append('exg', calculatedIndices.exg.toString())
      formData.append('gli', calculatedIndices.gli.toString())
      formData.append('tgi', calculatedIndices.tgi.toString())
      formData.append('imagem', selectedFile)
      formData.append('origem', 'web')
      if (observacoes.trim()) {
        formData.append('observacoes', observacoes.trim())
      }

      const record = await createAnalise(formData)
      toast.success('Análise registrada com sucesso!')
      navigate(`/analises/${record.id}`)
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Falha ao registrar análise.'
      toast.error(msg)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Nova Análise de Drone RGB</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Envie uma foto aérea ou ortomosaico de drone RGB comum para calcular os índices de
          vegetação na web.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          {/* Seção 1: Seleção de Talha e Metadados */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                <h2>1. Dados do Voo e Talha</h2>
              </CardTitle>
              <CardDescription>Indique a talha monitorada e a data de captura</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="talha-select">
                  Talha de Cultivo{' '}
                  <span aria-hidden="true" className="text-destructive">
                    *
                  </span>
                </Label>
                {talhas.length === 0 ? (
                  <div className="rounded border border-dashed p-3 text-xs text-muted-foreground">
                    Nenhuma talha cadastrada.{' '}
                    <Link to="/talhas" className="font-semibold text-primary underline">
                      Cadastre uma talha primeiro
                    </Link>
                  </div>
                ) : (
                  <Select value={selectedTalha} onValueChange={setSelectedTalha}>
                    <SelectTrigger id="talha-select">
                      <SelectValue placeholder="Selecione o talhão" />
                    </SelectTrigger>
                    <SelectContent>
                      {talhas.map((t) => (
                        <SelectItem key={t.id} value={t.id}>
                          {t.nome} ({t.cultura} - {t.area} ha)
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="data-analise">
                  Data do Voo{' '}
                  <span aria-hidden="true" className="text-destructive">
                    *
                  </span>
                </Label>
                <Input
                  id="data-analise"
                  type="date"
                  required
                  value={dataAnalise}
                  onChange={(e) => setDataAnalise(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="obs-analise">Observações do Voo</Label>
                <Textarea
                  id="obs-analise"
                  rows={4}
                  placeholder="Modelo do drone, altitude do voo (ex: 80m), condições de luminosidade ou observações agronômicas..."
                  value={observacoes}
                  onChange={(e) => setObservacoes(e.target.value)}
                />
              </div>
            </CardContent>
          </Card>

          {/* Seção 2: Upload da Imagem RGB */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                <h2>2. Imagem de Drone RGB</h2>
              </CardTitle>
              <CardDescription>
                Suporta formatos JPG, PNG e WebP com bandas visíveis
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <input
                type="file"
                ref={fileInputRef}
                accept="image/jpeg,image/png,image/webp"
                onChange={handleFileChange}
                className="sr-only"
                id="drone-image-input"
              />

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="group relative flex w-full flex-col items-center justify-center rounded-xl border-2 border-dashed border-muted-foreground/30 p-6 text-center transition-colors hover:border-primary/60 hover:bg-muted/30 cursor-pointer min-h-[190px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                aria-label="Selecionar imagem de drone RGB"
              >
                {previewUrl ? (
                  <div className="space-y-2 w-full">
                    <img
                      src={previewUrl}
                      alt="Pré-visualização do ortomosaico de drone"
                      className="mx-auto max-h-36 rounded object-cover shadow"
                      width={300}
                      height={144}
                    />
                    <span className="text-xs text-muted-foreground block">
                      Clique para trocar a imagem selecionada
                    </span>
                  </div>
                ) : (
                  <>
                    <div className="mb-2 flex size-12 items-center justify-center rounded-full bg-primary/10 text-primary group-hover:scale-105 transition-transform">
                      <UploadCloud className="size-6" aria-hidden="true" />
                    </div>
                    <span className="text-sm font-semibold text-foreground block">
                      Clique para selecionar a imagem
                    </span>
                    <span className="text-xs text-muted-foreground mt-1 block">
                      Foto aérea RGB de drone (DJI, Autel, etc.)
                    </span>
                  </>
                )}
              </button>

              {calculating && (
                <div className="space-y-2 rounded-lg bg-muted/60 p-3">
                  <div className="flex items-center gap-2 text-xs font-semibold text-primary">
                    <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                    <span>Calculando índices na imagem do drone...</span>
                  </div>
                  <Progress value={75} className="h-1.5" />
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Seção 3: Resultados Calculados (VARI, ExG, GLI, TGI) */}
        {calculatedIndices && (
          <Card className="border-primary/30 bg-primary/5">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="size-5 text-primary" aria-hidden="true" />
                  <CardTitle className="text-base font-bold">
                    <h2>Índices Visíveis Calculados</h2>
                  </CardTitle>
                </div>
                <span className="text-xs text-muted-foreground">
                  Amostragem: {calculatedIndices.sampledPixels.toLocaleString('pt-BR')} pixels
                </span>
              </div>
              <CardDescription>
                Cálculo instantâneo realizado no navegador com base nas bandas R, G e B
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-lg bg-card p-3 shadow-sm border text-center space-y-1">
                  <span className="text-xs font-semibold text-muted-foreground block">VARI</span>
                  <span className="text-2xl font-extrabold text-primary">
                    {calculatedIndices.vari}
                  </span>
                  <span className="text-[10px] text-muted-foreground block">
                    (G - R) / (G + R - B)
                  </span>
                </div>

                <div className="rounded-lg bg-card p-3 shadow-sm border text-center space-y-1">
                  <span className="text-xs font-semibold text-muted-foreground block">ExG</span>
                  <span className="text-2xl font-extrabold text-emerald-600">
                    {calculatedIndices.exg}
                  </span>
                  <span className="text-[10px] text-muted-foreground block">2*G - R - B</span>
                </div>

                <div className="rounded-lg bg-card p-3 shadow-sm border text-center space-y-1">
                  <span className="text-xs font-semibold text-muted-foreground block">GLI</span>
                  <span className="text-2xl font-extrabold text-teal-600">
                    {calculatedIndices.gli}
                  </span>
                  <span className="text-[10px] text-muted-foreground block">
                    (2G - R - B)/(2G + R + B)
                  </span>
                </div>

                <div className="rounded-lg bg-card p-3 shadow-sm border text-center space-y-1">
                  <span className="text-xs font-semibold text-muted-foreground block">TGI</span>
                  <span className="text-2xl font-extrabold text-green-700">
                    {calculatedIndices.tgi}
                  </span>
                  <span className="text-[10px] text-muted-foreground block">
                    G - 0.39*R - 0.61*B
                  </span>
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground border-t pt-3">
                <div className="flex items-center gap-1.5">
                  <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />
                  <span>
                    Cobertura de biomassa verde estimada:{' '}
                    <strong>{calculatedIndices.classifiedCoverPercent}%</strong>
                  </span>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        <div className="flex items-center justify-end gap-3 pt-2">
          <Button type="button" variant="outline" onClick={() => navigate('/')} disabled={saving}>
            Cancelar
          </Button>
          <Button
            type="submit"
            disabled={saving || calculating || !selectedFile || !calculatedIndices}
            className="font-semibold shadow"
          >
            {saving && <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />}
            {saving ? 'Registrando Análise...' : 'Salvar e Ver Detalhes'}
          </Button>
        </div>
      </form>
    </div>
  )
}
