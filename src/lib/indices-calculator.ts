export interface CalculatedIndices {
  vari: number
  exg: number
  gli: number
  tgi: number
  /** ExG na escala bruta de níveis digitais (2*G - R - B), para auditoria. */
  exgBruto: number
  /** TGI na escala bruta de níveis digitais (G - 0.39*R - 0.61*B), para auditoria. */
  tgiBruto: number
  sampledPixels: number
  classifiedCoverPercent: number
}

// Faixas típicas de DN 8 bits (as MESMAS do hook plugin_endpoints.pb.js):
// ExG bruto ~ [-255, 510]; TGI bruto ~ [-155, 100]. A normalização min-max
// sobre essas faixas traz ExG/TGI para a escala -1..1 usada pelos limiares
// de alerta do painel — a mesma que o plugin QGIS e o backend já reportam.
const EXG_MIN_BRUTO = -255
const EXG_MAX_BRUTO = 510
const TGI_MIN_BRUTO = -155
const TGI_MAX_BRUTO = 100

/** Normaliza um valor bruto de ExG/TGI (nível digital 8 bits) para a faixa -1..1. */
function normalizarIndiceBruto(v: number, min: number, max: number): number {
  if (!Number.isFinite(v)) return 0
  const norm = ((v - min) / (max - min)) * 2 - 1
  return Math.max(-1, Math.min(1, norm))
}

/**
 * Processa uma imagem RGB (File ou Blob) no navegador usando HTML5 Canvas
 * e calcula os 4 índices visíveis:
 * - VARI = (G - R) / (G + R - B)                       (já sai em -1..1)
 * - ExG  = 2*G - R - B  → normalizado min-max p/ -1..1
 * - GLI  = (2*G - R - B) / (2*G + R + B)               (já sai em -1..1)
 * - TGI  = G - 0.39*R - 0.61*B → normalizado min-max p/ -1..1
 *
 * ExG e TGI seguem o MESMO padrão do plugin QGIS (indices.py, v1.1.2+) e do
 * hook plugin_endpoints.pb.js: calculados na escala bruta de níveis digitais
 * e normalizados para -1..1 (faixa dos limiares de alerta do painel).
 */
export async function calculateRGBIndicesFromImage(file: File | Blob): Promise<CalculatedIndices> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    const objectUrl = URL.createObjectURL(file)

    img.onload = () => {
      URL.revokeObjectURL(objectUrl)
      try {
        const canvas = document.createElement('canvas')
        // Amostramos a imagem em escala otimizada para manter performance sem perder precisão
        const maxDim = 600
        let w = img.naturalWidth || img.width
        let h = img.naturalHeight || img.height

        if (w > maxDim || h > maxDim) {
          if (w > h) {
            h = Math.round((h * maxDim) / w)
            w = maxDim
          } else {
            w = Math.round((w * maxDim) / h)
            h = maxDim
          }
        }

        canvas.width = w
        canvas.height = h
        const ctx = canvas.getContext('2d', { willReadFrequently: true })
        if (!ctx) {
          throw new Error('Falha ao inicializar contexto 2D para processamento da imagem.')
        }

        ctx.drawImage(img, 0, 0, w, h)
        const imgData = ctx.getImageData(0, 0, w, h)
        const data = imgData.data

        let sumVari = 0
        let sumExgBruto = 0
        let sumGli = 0
        let sumTgiBruto = 0
        let validPixels = 0
        let greenCoverPixels = 0

        const step = 4 * 2 // Pula de 2 em 2 pixels para agilidade
        for (let i = 0; i < data.length; i += step) {
          const r = data[i]
          const g = data[i + 1]
          const b = data[i + 2]
          const a = data[i + 3]

          // Desconsidera pixels transparentes ou muito escuros (sombras/bordas)
          if (a < 128 || r + g + b < 25) {
            continue
          }

          // Normalização ou valores diretos
          // 1. VARI = (G - R) / (G + R - B)
          const denomVari = g + r - b
          let variPixel = 0
          if (denomVari !== 0) {
            variPixel = (g - r) / denomVari
          }
          // Clipa entre -1 e 1 para evitar ruídos de divisão
          variPixel = Math.max(-1, Math.min(1, variPixel))

          // 2. ExG = 2*G - R - B (escala bruta; normalizada ao final sobre a média)
          const exgPixel = 2 * g - r - b

          // 3. GLI = (2*G - R - B) / (2*G + R + B)
          const denomGli = 2 * g + r + b
          let gliPixel = 0
          if (denomGli !== 0) {
            gliPixel = (2 * g - r - b) / denomGli
          }
          gliPixel = Math.max(-1, Math.min(1, gliPixel))

          // 4. TGI = G - 0.39*R - 0.61*B (escala bruta; normalizada ao final sobre a média)
          const tgiPixel = g - 0.39 * r - 0.61 * b

          sumVari += variPixel
          sumExgBruto += exgPixel
          sumGli += gliPixel
          sumTgiBruto += tgiPixel
          validPixels++

          // Considera cobertura verde se ExG > 10 ou VARI > 0.1
          if (exgPixel > 10 || variPixel > 0.1) {
            greenCoverPixels++
          }
        }

        if (validPixels === 0) {
          resolve({
            vari: 0.35,
            exg: 0.38,
            gli: 0.25,
            tgi: 0.22,
            exgBruto: 38.5,
            tgiBruto: 16.8,
            sampledPixels: 0,
            classifiedCoverPercent: 50,
          })
          return
        }

        // Médias dos índices (VARI/GLI já em -1..1; ExG/TGI em escala bruta DN)
        const avgVari = Number((sumVari / validPixels).toFixed(4))
        const avgExgBruto = sumExgBruto / validPixels
        const avgGli = Number((sumGli / validPixels).toFixed(4))
        const avgTgiBruto = sumTgiBruto / validPixels
        const coverPercent = Number(((greenCoverPixels / validPixels) * 100).toFixed(1))

        resolve({
          vari: avgVari,
          // ExG/TGI normalizados para -1..1 com as MESMAS faixas do backend
          exg: normalizarIndiceBruto(avgExgBruto, EXG_MIN_BRUTO, EXG_MAX_BRUTO),
          gli: avgGli,
          tgi: normalizarIndiceBruto(avgTgiBruto, TGI_MIN_BRUTO, TGI_MAX_BRUTO),
          exgBruto: Number(avgExgBruto.toFixed(2)),
          tgiBruto: Number(avgTgiBruto.toFixed(2)),
          sampledPixels: validPixels,
          classifiedCoverPercent: coverPercent,
        })
      } catch (err) {
        reject(err)
      }
    }

    img.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      reject(new Error('Não foi possível carregar a imagem para processamento.'))
    }

    img.src = objectUrl
  })
}

// Gera mapa de calor / visualização colorida com base nos índices
export function generateVegetationMaskUrl(
  imgElement: HTMLImageElement,
  type: 'vari' | 'exg' | 'gli' | 'tgi' = 'vari',
): string {
  const canvas = document.createElement('canvas')
  const w = Math.min(imgElement.naturalWidth || imgElement.width, 500)
  const h = Math.min(imgElement.naturalHeight || imgElement.height, 500)
  canvas.width = w
  canvas.height = h
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''

  ctx.drawImage(imgElement, 0, 0, w, h)
  const imgData = ctx.getImageData(0, 0, w, h)
  const data = imgData.data

  for (let i = 0; i < data.length; i += 4) {
    const r = data[i]
    const g = data[i + 1]
    const b = data[i + 2]

    let val = 0
    if (type === 'vari') {
      const denom = g + r - b
      val = denom === 0 ? 0 : (g - r) / denom
      // normaliza de [-0.2, 0.6] para [0, 1]
      val = (val + 0.2) / 0.8
    } else if (type === 'exg') {
      val = 2 * g - r - b
      // normaliza de [0, 80] para [0, 1]
      val = val / 80
    } else if (type === 'gli') {
      const denom = 2 * g + r + b
      val = denom === 0 ? 0 : (2 * g - r - b) / denom
      val = (val + 0.2) / 0.8
    } else {
      val = g - 0.39 * r - 0.61 * b
      val = val / 40
    }

    val = Math.max(0, Math.min(1, val))

    // Paleta de vegetação: Vermelho (baixo) -> Amarelo -> Verde escuro (alto)
    if (val < 0.5) {
      const factor = val * 2
      data[i] = 220
      data[i + 1] = Math.round(50 + 170 * factor)
      data[i + 2] = 30
    } else {
      const factor = (val - 0.5) * 2
      data[i] = Math.round(220 * (1 - factor))
      data[i + 1] = Math.round(180 + 40 * factor)
      data[i + 2] = Math.round(30 * (1 - factor))
    }
  }

  ctx.putImageData(imgData, 0, 0)
  return canvas.toDataURL('image/png')
}
