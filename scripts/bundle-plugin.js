import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// Tabela e cálculo de CRC32 padrão
const CRC_TABLE = new Uint32Array(256)
for (let i = 0; i < 256; i++) {
  let c = i
  for (let k = 0; k < 8; k++) {
    c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
  }
  CRC_TABLE[i] = c >>> 0
}

function crc32(buf) {
  let crc = 0xffffffff
  for (let i = 0; i < buf.length; i++) {
    const byte = buf[i]
    crc = (crc >>> 8) ^ CRC_TABLE[(crc ^ byte) & 0xff]
  }
  return (crc ^ 0xffffffff) >>> 0
}

// Utilitário para criar um arquivo ZIP padrão ZIP32/Store sem dependências externas.
// Funciona em Node (Buffer) e pode ser reutilizado por plugins do Vite no build.
export function createZipArchive(files) {
  const localFileHeaders = []
  const centralDirHeaders = []
  let offset = 0

  for (const file of files) {
    const rawContent = Buffer.isBuffer(file.content)
      ? file.content
      : Buffer.from(file.content, 'utf-8')
    const fileNameBuffer = Buffer.from(file.pathInZip.replace(/\\/g, '/'), 'utf-8')
    const crc = crc32(rawContent)

    const compressionMethod = 0 // Store
    const compressedData = rawContent
    const compressedSize = compressedData.length
    const uncompressedSize = rawContent.length

    // DOS Time & Date: 2025-01-01 12:00:00
    const dosTime = 0x6000
    const dosDate = 0x5a21

    // Local file header (30 bytes + name)
    const localHeader = Buffer.alloc(30 + fileNameBuffer.length)
    localHeader.writeUInt32LE(0x04034b50, 0) // Signature
    localHeader.writeUInt16LE(20, 4) // Version needed (2.0)
    localHeader.writeUInt16LE(0, 6) // General purpose bit flag
    localHeader.writeUInt16LE(compressionMethod, 8) // Compression method
    localHeader.writeUInt16LE(dosTime, 10)
    localHeader.writeUInt16LE(dosDate, 12)
    localHeader.writeUInt32LE(crc, 14) // CRC-32
    localHeader.writeUInt32LE(compressedSize, 18) // Compressed size
    localHeader.writeUInt32LE(uncompressedSize, 22) // Uncompressed size
    localHeader.writeUInt16LE(fileNameBuffer.length, 26) // File name length
    localHeader.writeUInt16LE(0, 28) // Extra field length
    fileNameBuffer.copy(localHeader, 30)

    localFileHeaders.push(localHeader)
    localFileHeaders.push(compressedData)

    // Central directory header (46 bytes + name)
    const centralHeader = Buffer.alloc(46 + fileNameBuffer.length)
    centralHeader.writeUInt32LE(0x02014b50, 0) // Signature
    centralHeader.writeUInt16LE(20, 4) // Version made by
    centralHeader.writeUInt16LE(20, 6) // Version needed
    centralHeader.writeUInt16LE(0, 8) // Bit flag
    centralHeader.writeUInt16LE(compressionMethod, 10)
    centralHeader.writeUInt16LE(dosTime, 12)
    centralHeader.writeUInt16LE(dosDate, 14)
    centralHeader.writeUInt32LE(crc, 16)
    centralHeader.writeUInt32LE(compressedSize, 20)
    centralHeader.writeUInt32LE(uncompressedSize, 24)
    centralHeader.writeUInt16LE(fileNameBuffer.length, 28)
    centralHeader.writeUInt16LE(0, 30) // Extra field length
    centralHeader.writeUInt16LE(0, 32) // File comment length
    centralHeader.writeUInt16LE(0, 34) // Disk number start
    centralHeader.writeUInt16LE(0, 36) // Internal file attributes
    centralHeader.writeUInt32LE(0, 38) // External file attributes
    centralHeader.writeUInt32LE(offset, 42) // Relative offset of local header
    fileNameBuffer.copy(centralHeader, 46)

    centralDirHeaders.push(centralHeader)

    offset += localHeader.length + compressedData.length
  }

  const centralDirOffset = offset
  const centralDirBuffer = Buffer.concat(centralDirHeaders)
  const centralDirSize = centralDirBuffer.length

  // End of central directory record (22 bytes)
  const eocd = Buffer.alloc(22)
  eocd.writeUInt32LE(0x06054b50, 0) // Signature
  eocd.writeUInt16LE(0, 4) // Number of this disk
  eocd.writeUInt16LE(0, 6) // Disk where central directory starts
  eocd.writeUInt16LE(files.length, 8) // Number of central directory records on this disk
  eocd.writeUInt16LE(files.length, 10) // Total number of central directory records
  eocd.writeUInt32LE(centralDirSize, 12) // Size of central directory
  eocd.writeUInt32LE(centralDirOffset, 16) // Offset of start of central directory
  eocd.writeUInt16LE(0, 20) // Comment length

  return Buffer.concat([...localFileHeaders, centralDirBuffer, eocd])
}

const pluginFiles = [
  'public/plugin_qgis/agricultura_precisao/metadata.txt',
  'public/plugin_qgis/agricultura_precisao/__init__.py',
  'public/plugin_qgis/agricultura_precisao/plugin.py',
  'public/plugin_qgis/agricultura_precisao/dialog.py',
  'public/plugin_qgis/agricultura_precisao/indices.py',
  'public/plugin_qgis/agricultura_precisao/terreno.py',
  'public/plugin_qgis/agricultura_precisao/camadas_resultado.py',
  'public/plugin_qgis/agricultura_precisao/relatorio_mapa.py',
  'public/plugin_qgis/agricultura_precisao/terreno_dialog.py',
  'public/plugin_qgis/agricultura_precisao/vegetacao_dialog.py',
  'public/plugin_qgis/agricultura_precisao/mapa_calor.py',
  'public/plugin_qgis/agricultura_precisao/historico.py',
  'public/plugin_qgis/agricultura_precisao/relatorio_vegetacao.py',
  'public/plugin_qgis/agricultura_precisao/relatorio_tabela.py',
  'public/plugin_qgis/agricultura_precisao/estatisticas_vegetacao.py',
  'public/plugin_qgis/agricultura_precisao/qt_compat.py',
  'public/plugin_qgis/agricultura_precisao/rede.py',
  'public/plugin_qgis/agricultura_precisao/README.md',
  'public/plugin_qgis/agricultura_precisao/icon.svg',
]

// Executa o empacotamento standalone APENAS quando chamado direto pela CLI
// (`node scripts/bundle-plugin.js`); quando importado por outro módulo, apenas
// exporta createZipArchive.
function isExecutadoDireto() {
  try {
    if (!process.argv[1]) return false
    return fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)
  } catch {
    return false
  }
}

if (isExecutadoDireto()) {
  const filesToZip = []
  for (const relPath of pluginFiles) {
    if (fs.existsSync(relPath)) {
      const content = fs.readFileSync(relPath)
      const baseName = path.basename(relPath)
      filesToZip.push({
        pathInZip: `agricultura_precisao/${baseName}`,
        content,
      })
    }
  }

  const zipBuffer = createZipArchive(filesToZip)
  fs.writeFileSync('public/agricultura_precisao_qgis.zip', zipBuffer)
  console.log(
    `ZIP criado com sucesso em public/agricultura_precisao_qgis.zip (${zipBuffer.length} bytes, ${filesToZip.length} arquivos)`,
  )
}
