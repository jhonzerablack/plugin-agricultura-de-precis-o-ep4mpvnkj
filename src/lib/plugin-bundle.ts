// Pacote do plugin QGIS para download no navegador.
//
// Única fonte de verdade: os arquivos reais em
// public/plugin_qgis/agricultura_precisao/ — o mesmo conteúdo que o script
// scripts/bundle-plugin.js empacota no build do zip estático. Nada é duplicado
// aqui: ao corrigir um módulo .py, o zip baixado reflete a correção.
//
// O download busca os arquivos pela URL de mesma origem (/plugin_qgis/…),
// monta o ZIP (Store) 100% client-side e devolve um Blob.

export const VERSAO_PLUGIN = '1.4.0'

export interface ArquivoPlugin {
  pathInZip: string
  url: string
}

/** Arquivos do plugin incluídos no pacote zip (nomes finais dentro da pasta). */
export const ARQUIVOS_PLUGIN: ArquivoPlugin[] = [
  {
    pathInZip: 'agricultura_precisao/metadata.txt',
    url: '/plugin_qgis/agricultura_precisao/metadata.txt',
  },
  {
    pathInZip: 'agricultura_precisao/__init__.py',
    url: '/plugin_qgis/agricultura_precisao/__init__.py',
  },
  {
    pathInZip: 'agricultura_precisao/plugin.py',
    url: '/plugin_qgis/agricultura_precisao/plugin.py',
  },
  {
    pathInZip: 'agricultura_precisao/dialog.py',
    url: '/plugin_qgis/agricultura_precisao/dialog.py',
  },
  {
    pathInZip: 'agricultura_precisao/terreno_dialog.py',
    url: '/plugin_qgis/agricultura_precisao/terreno_dialog.py',
  },
  {
    pathInZip: 'agricultura_precisao/vegetacao_dialog.py',
    url: '/plugin_qgis/agricultura_precisao/vegetacao_dialog.py',
  },
  {
    pathInZip: 'agricultura_precisao/mapa_calor.py',
    url: '/plugin_qgis/agricultura_precisao/mapa_calor.py',
  },
  {
    pathInZip: 'agricultura_precisao/historico.py',
    url: '/plugin_qgis/agricultura_precisao/historico.py',
  },
  {
    pathInZip: 'agricultura_precisao/relatorio_vegetacao.py',
    url: '/plugin_qgis/agricultura_precisao/relatorio_vegetacao.py',
  },
  {
    pathInZip: 'agricultura_precisao/relatorio_tabela.py',
    url: '/plugin_qgis/agricultura_precisao/relatorio_tabela.py',
  },
  {
    pathInZip: 'agricultura_precisao/estatisticas_vegetacao.py',
    url: '/plugin_qgis/agricultura_precisao/estatisticas_vegetacao.py',
  },
  {
    pathInZip: 'agricultura_precisao/indices.py',
    url: '/plugin_qgis/agricultura_precisao/indices.py',
  },
  {
    pathInZip: 'agricultura_precisao/terreno.py',
    url: '/plugin_qgis/agricultura_precisao/terreno.py',
  },
  {
    pathInZip: 'agricultura_precisao/camadas_resultado.py',
    url: '/plugin_qgis/agricultura_precisao/camadas_resultado.py',
  },
  {
    pathInZip: 'agricultura_precisao/relatorio_mapa.py',
    url: '/plugin_qgis/agricultura_precisao/relatorio_mapa.py',
  },
  {
    pathInZip: 'agricultura_precisao/README.md',
    url: '/plugin_qgis/agricultura_precisao/README.md',
  },
  { pathInZip: 'agricultura_precisao/icon.svg', url: '/plugin_qgis/agricultura_precisao/icon.svg' },
  {
    pathInZip: 'agricultura_precisao/qt_compat.py',
    url: '/plugin_qgis/agricultura_precisao/qt_compat.py',
  },
  {
    pathInZip: 'agricultura_precisao/rede.py',
    url: '/plugin_qgis/agricultura_precisao/rede.py',
  },
  {
    pathInZip: 'agricultura_precisao/camadas_vivas.py',
    url: '/plugin_qgis/agricultura_precisao/camadas_vivas.py',
  },
  {
    pathInZip: 'agricultura_precisao/poligonizacao.py',
    url: '/plugin_qgis/agricultura_precisao/poligonizacao.py',
  },
  {
    pathInZip: 'agricultura_precisao/linhas_operacionais.py',
    url: '/plugin_qgis/agricultura_precisao/linhas_operacionais.py',
  },
  {
    pathInZip: 'agricultura_precisao/plantas_daninhas.py',
    url: '/plugin_qgis/agricultura_precisao/plantas_daninhas.py',
  },
]

// ---------------------------------------------------------------------------
// CRC32 + ZIP (Store)
// ---------------------------------------------------------------------------
const TABELA_CRC = (() => {
  const t = new Uint32Array(256)
  for (let i = 0; i < 256; i++) {
    let c = i
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    }
    t[i] = c >>> 0
  }
  return t
})()

function crc32(buf: Uint8Array): number {
  let crc = 0xffffffff
  for (let i = 0; i < buf.length; i++) {
    crc = (crc >>> 8) ^ TABELA_CRC[(crc ^ buf[i]) & 0xff]
  }
  return (crc ^ 0xffffffff) >>> 0
}

/** Monta um Blob ZIP válido (método Store, sem compressão) a partir dos arquivos. */
export function montarZip(arquivos: { pathInZip: string; bytes: Uint8Array }[]): Blob {
  const encoder = new TextEncoder()
  const localFileParts: Uint8Array[] = []
  const centralDirParts: Uint8Array[] = []
  let offset = 0

  for (const f of arquivos) {
    const raw = f.bytes
    const nameBytes = encoder.encode(f.pathInZip)
    const crc = crc32(raw)
    const dosTime = 0x6000
    const dosDate = 0x5a21

    const localHeader = new Uint8Array(30 + nameBytes.length)
    const dvL = new DataView(localHeader.buffer)
    dvL.setUint32(0, 0x04034b50, true)
    dvL.setUint16(4, 20, true)
    dvL.setUint16(6, 0, true)
    dvL.setUint16(8, 0, true) // Store (sem compressão)
    dvL.setUint16(10, dosTime, true)
    dvL.setUint16(12, dosDate, true)
    dvL.setUint32(14, crc, true)
    dvL.setUint32(18, raw.length, true)
    dvL.setUint32(22, raw.length, true)
    dvL.setUint16(26, nameBytes.length, true)
    dvL.setUint16(28, 0, true)
    localHeader.set(nameBytes, 30)

    localFileParts.push(localHeader)
    localFileParts.push(raw)

    const centralHeader = new Uint8Array(46 + nameBytes.length)
    const dvC = new DataView(centralHeader.buffer)
    dvC.setUint32(0, 0x02014b50, true)
    dvC.setUint16(4, 20, true)
    dvC.setUint16(6, 20, true)
    dvC.setUint16(8, 0, true)
    dvC.setUint16(10, 0, true)
    dvC.setUint16(12, dosTime, true)
    dvC.setUint16(14, dosDate, true)
    dvC.setUint32(16, crc, true)
    dvC.setUint32(20, raw.length, true)
    dvC.setUint32(24, raw.length, true)
    dvC.setUint16(28, nameBytes.length, true)
    dvC.setUint16(30, 0, true)
    dvC.setUint16(32, 0, true)
    dvC.setUint16(34, 0, true)
    dvC.setUint16(36, 0, true)
    dvC.setUint32(38, 0, true)
    dvC.setUint32(42, offset, true)
    centralHeader.set(nameBytes, 46)

    centralDirParts.push(centralHeader)
    offset += localHeader.length + raw.length
  }

  let centralDirSize = 0
  for (const p of centralDirParts) centralDirSize += p.length

  const eocd = new Uint8Array(22)
  const dvE = new DataView(eocd.buffer)
  dvE.setUint32(0, 0x06054b50, true)
  dvE.setUint16(4, 0, true)
  dvE.setUint16(6, 0, true)
  dvE.setUint16(8, arquivos.length, true)
  dvE.setUint16(10, arquivos.length, true)
  dvE.setUint32(12, centralDirSize, true)
  dvE.setUint32(16, offset, true)
  dvE.setUint16(20, 0, true)

  const partes: BlobPart[] = [
    ...localFileParts.map(
      (p) => p.buffer.slice(p.byteOffset, p.byteOffset + p.byteLength) as ArrayBuffer,
    ),
    ...centralDirParts.map(
      (p) => p.buffer.slice(p.byteOffset, p.byteOffset + p.byteLength) as ArrayBuffer,
    ),
    eocd.buffer as ArrayBuffer,
  ]
  return new Blob(partes, { type: 'application/zip' })
}

/**
 * Busca todos os arquivos reais do plugin e devolve o zip pronto.
 * Garante que os módulos Python dos recursos Análise de Terreno e Vegetação
 * (v1.3.1) estejam presentes e não vazios antes de montar o pacote.
 */
export async function generateClientSidePluginZip(): Promise<Blob> {
  const obrigatorios = [
    'agricultura_precisao/terreno.py',
    'agricultura_precisao/camadas_resultado.py',
    'agricultura_precisao/relatorio_mapa.py',
    'agricultura_precisao/terreno_dialog.py',
    'agricultura_precisao/vegetacao_dialog.py',
    'agricultura_precisao/mapa_calor.py',
    'agricultura_precisao/historico.py',
    'agricultura_precisao/relatorio_vegetacao.py',
    'agricultura_precisao/relatorio_tabela.py',
    'agricultura_precisao/estatisticas_vegetacao.py',
    'agricultura_precisao/camadas_vivas.py',
    'agricultura_precisao/poligonizacao.py',
    'agricultura_precisao/linhas_operacionais.py',
    'agricultura_precisao/plantas_daninhas.py',
    'agricultura_precisao/metadata.txt',
  ]

  const arquivos: { pathInZip: string; bytes: Uint8Array }[] = []
  for (const arq of ARQUIVOS_PLUGIN) {
    const resp = await fetch(arq.url)
    if (!resp.ok) {
      throw new Error(`Arquivo do plugin indisponível: ${arq.url} (HTTP ${resp.status})`)
    }
    const bytes = new Uint8Array(await resp.arrayBuffer())
    if (bytes.length === 0) {
      throw new Error(`Arquivo do plugin vazio: ${arq.url}`)
    }
    arquivos.push({ pathInZip: arq.pathInZip, bytes })
  }

  const nomes = new Set(arquivos.map((a) => a.pathInZip))
  for (const obrigatorio of obrigatorios) {
    if (!nomes.has(obrigatorio)) {
      throw new Error(`Pacote incompleto: faltou ${obrigatorio}`)
    }
  }

  return montarZip(arquivos)
}

/** Formata um tamanho em bytes como texto em KB (ex.: "43,7 KB"). */
export function formatarTamanhoKB(bytes: number): string {
  return `${(bytes / 1024).toFixed(1).replace('.', ',')} KB`
}
