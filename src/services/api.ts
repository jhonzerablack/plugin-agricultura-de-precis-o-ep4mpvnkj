import pb from '@/lib/pocketbase/client'
import type { RecordModel } from 'pocketbase'

export interface TalhaRecord extends RecordModel {
  user: string
  nome: string
  cultura: string
  area: number
  observacoes?: string
  created: string
  updated: string
}

export interface AnaliseRecord extends RecordModel {
  user: string
  talha: string
  data: string
  vari: number
  exg: number
  gli: number
  tgi: number
  imagem?: string
  observacoes?: string
  origem?: string
  created: string
  updated: string
  expand?: {
    talha?: TalhaRecord
  }
}

export interface PluginResultadoRecord extends RecordModel {
  user: string
  talha: string
  talha_nome?: string
  data_voo: string
  vari: number
  exg: number
  gli: number
  tgi: number
  versao_plugin?: string
  raster_nome?: string
  detalhes_json?: string
  created: string
  updated: string
  expand?: {
    talha?: TalhaRecord
  }
}

// ---------------- Talhas ----------------
export async function listTalhas(): Promise<TalhaRecord[]> {
  return pb.collection('talhas').getFullList<TalhaRecord>({
    sort: '-created',
  })
}

export async function getTalha(id: string): Promise<TalhaRecord> {
  return pb.collection('talhas').getOne<TalhaRecord>(id)
}

export async function createTalha(data: {
  nome: string
  cultura: string
  area: number
  observacoes?: string
}): Promise<TalhaRecord> {
  const user = pb.authStore.record?.id
  return pb.collection('talhas').create<TalhaRecord>({
    ...data,
    user,
  })
}

export async function updateTalha(
  id: string,
  data: Partial<{
    nome: string
    cultura: string
    area: number
    observacoes: string
  }>,
): Promise<TalhaRecord> {
  return pb.collection('talhas').update<TalhaRecord>(id, data)
}

export async function deleteTalha(id: string): Promise<boolean> {
  return pb.collection('talhas').delete(id)
}

// ---------------- Análises ----------------
export async function listAnalises(talhaId?: string): Promise<AnaliseRecord[]> {
  const filter = talhaId ? `talha = "${talhaId}"` : undefined
  return pb.collection('analises').getFullList<AnaliseRecord>({
    filter,
    sort: '-data',
    expand: 'talha',
  })
}

export async function getAnalise(id: string): Promise<AnaliseRecord> {
  return pb.collection('analises').getOne<AnaliseRecord>(id, {
    expand: 'talha',
  })
}

export async function createAnalise(formData: FormData): Promise<AnaliseRecord> {
  if (!formData.has('user') && pb.authStore.record?.id) {
    formData.append('user', pb.authStore.record.id)
  }
  return pb.collection('analises').create<AnaliseRecord>(formData, {
    expand: 'talha',
  })
}

export async function deleteAnalise(id: string): Promise<boolean> {
  return pb.collection('analises').delete(id)
}

// ---------------- Resultados do Plugin QGIS ----------------
export async function listPluginResultados(talhaId?: string): Promise<PluginResultadoRecord[]> {
  const filter = talhaId ? `talha = "${talhaId}"` : undefined
  return pb.collection('plugin_resultados').getFullList<PluginResultadoRecord>({
    filter,
    sort: '-data_voo',
    expand: 'talha',
  })
}

// Helper para obter URL de arquivo de imagem do PocketBase
export function getImageUrl(record: AnaliseRecord, filename?: string): string {
  if (!filename && record.imagem) {
    filename = record.imagem
  }
  if (!filename) return ''
  return pb.files.getURL(record, filename)
}
